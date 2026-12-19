"""Small local web UI: the outfit planner chat and the shop-or-skip photo check.

Uses only the standard library and listens on 127.0.0.1. Each agent runs in a
background thread so it can pause, show the person what it wants (a deletion
to approve, a question to answer), and wait for their click before going on.
"""

import argparse
import base64
import binascii
import json
import os
import queue
import re
import tempfile
import threading
import webbrowser
from collections.abc import Callable
from datetime import UTC, datetime
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from agent_project.agent import MAX_STEPS, run_agent
from agent_project.llm import ModelClient, OpenRouterClient
from agent_project.tools import DATA_DIR, list_saved_outfits, search_wardrobe
from agent_project.vision_agent import SafeExecutor, run_visual_agent

PAGE = Path(__file__).resolve().parent / "static" / "index.html"
TRACES_DIR = Path(__file__).resolve().parents[2] / "traces"
# The photo agent's writes go to this practice copy, never to data/.
SANDBOX_DIR = DATA_DIR.parent / "sandbox"
SAMPLES_FILE = DATA_DIR / "eval" / "product_photos.json"
IMAGES_DIR = DATA_DIR / "images"
DEFAULT_PHOTO_GOAL = "I'm in a shop. Should I buy this?"
MAX_BODY_BYTES = 12_000_000  # a resized photo is far smaller; this stops abuse
MAX_IMAGE_BYTES = 10_000_000
# How long a pause waits for the person before counting as "no" / no answer.
PAUSE_TIMEOUT_S = 600

Confirm = Callable[[str, dict[str, Any]], bool]
Ask = Callable[[str], str]

# Magic bytes, so a renamed or malformed file never reaches the model.
_IMAGE_TYPES = {
    "image/jpeg": (".jpg", lambda b: b.startswith(b"\xff\xd8\xff")),
    "image/png": (".png", lambda b: b.startswith(b"\x89PNG\r\n\x1a\n")),
    "image/webp": (".webp", lambda b: b[:4] == b"RIFF" and b[8:12] == b"WEBP"),
}


def _error(message: str) -> dict[str, Any]:
    return {"type": "error", "message": message}


def _stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")


class _Session:
    """Runs one agent call at a time in a thread that can pause for the person.

    Events are dicts sent to the page: a final result, an error, a "confirm"
    (approve a deletion) or a "question" (the agent asks something).
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            # Release a run still waiting for the person; it gets "no" / no answer.
            if getattr(self, "_waiting", None):
                self._answers.put(None)
            self._events: queue.Queue[dict[str, Any]] = queue.Queue()
            self._answers: queue.Queue[Any] = queue.Queue()
            self._busy = False
            self._waiting: str | None = None
            self._on_reset()

    def _on_reset(self) -> None:
        pass

    def respond(self, kind: str, value: Any) -> dict[str, Any]:
        with self._lock:
            if self._waiting != kind:
                return _error("Nothing is waiting for that answer.")
            self._waiting = None
            events = self._events
            self._answers.put(value)
        return events.get()

    def _start(self, work: Callable[[Confirm, Ask], dict[str, Any]]) -> dict[str, Any]:
        with self._lock:
            if self._busy:
                return _error("Still working on the last one.")
            self._busy = True
            # This run keeps its own queues, so a reset can't mix two runs up.
            events, answers = self._events, self._answers

        def pause(event: dict[str, Any]) -> Any:
            with self._lock:
                if events is not self._events:
                    return None  # reset while running: nobody is there to answer
                self._waiting = event["type"]
            events.put(event)
            try:
                return answers.get(timeout=PAUSE_TIMEOUT_S)
            except queue.Empty:
                with self._lock:
                    if events is self._events:
                        self._waiting = None
                return None

        def confirm(name: str, preview: dict[str, Any]) -> bool:
            return pause({"type": "confirm", "name": name, "preview": preview}) is True

        def ask(question: str) -> str:
            answer = pause({"type": "question", "question": question})
            return answer if isinstance(answer, str) else ""

        def run() -> None:
            try:
                event = work(confirm, ask)
            except Exception as exc:  # shown in the page instead of a silent hang
                event = _error(f"{type(exc).__name__}: {exc}")
            with self._lock:
                if events is self._events:
                    self._busy = False
            events.put(event)

        threading.Thread(target=run, daemon=True).start()
        return events.get()


class Conversation(_Session):
    """The outfit planner chat. Follow-up messages see the whole conversation."""

    def __init__(self, client: ModelClient, max_steps: int = MAX_STEPS) -> None:
        self.client = client
        self.max_steps = max_steps
        super().__init__()

    def _on_reset(self) -> None:
        self.history: list[dict[str, Any]] = []
        self.trace_path = TRACES_DIR / f"ui-{_stamp()}.jsonl"

    def send(self, text: str) -> dict[str, Any]:
        text = text.strip()
        if not text:
            return _error("Type a message first.")
        history, trace_path = self.history, self.trace_path

        def work(confirm: Confirm, ask: Ask) -> dict[str, Any]:
            del ask  # the planner asks in its reply; the person answers next turn
            result = run_agent(
                self.client,
                text,
                trace_path=trace_path,
                max_steps=self.max_steps,
                confirm=confirm,
                history=history,
            )
            return {"type": "reply", **result}

        return self._start(work)

    def answer(self, approved: bool) -> dict[str, Any]:
        return self.respond("confirm", approved)


class PhotoCheck(_Session):
    """Shop or skip: one photo, one verdict. Writes go to the sandbox only."""

    def __init__(self, client: ModelClient) -> None:
        self.client = client
        super().__init__()

    def check(
        self,
        goal: str,
        image: bytes | None = None,
        suffix: str = ".jpg",
        sample: Path | None = None,
    ) -> dict[str, Any]:
        goal = goal.strip() or DEFAULT_PHOTO_GOAL

        def work(confirm: Confirm, ask: Ask) -> dict[str, Any]:
            temp: Path | None = None
            try:
                path = sample
                if image is not None:
                    fd, name = tempfile.mkstemp(prefix="outfit-photo-", suffix=suffix)
                    with os.fdopen(fd, "wb") as handle:
                        handle.write(image)
                    path = temp = Path(name)
                executor = SafeExecutor(SANDBOX_DIR, goal, confirm=confirm)
                result = run_visual_agent(
                    self.client,
                    goal,
                    path,
                    executor,
                    TRACES_DIR / f"ui-vision-{_stamp()}.jsonl",
                    ask=ask,
                )
            finally:
                if temp is not None:
                    temp.unlink(missing_ok=True)  # uploads are never kept
            return _verdict_event(result)

        return self._start(work)


def _verdict_event(result: dict[str, Any]) -> dict[str, Any]:
    names = {item["id"]: item["name"] for item in search_wardrobe()["items"]}
    keys = ("status", "decision", "garment", "summary", "question", "reason")
    return {
        "type": "verdict",
        **{key: result[key] for key in keys if key in result},
        "pairs_with": [names.get(i, i) for i in result.get("pairs_with") or []],
        "steps": result.get("steps"),
        "cost": result.get("cost"),
        "wall_seconds": result.get("wall_seconds"),
    }


def decode_image(data_url: str) -> tuple[bytes, str] | str:
    """Return (bytes, file suffix) for a JPEG/PNG/WebP data URL, or an error."""
    match = re.fullmatch(r"data:(image/[a-z]+);base64,(.+)", data_url, re.DOTALL)
    if not match or match.group(1) not in _IMAGE_TYPES:
        return "Send a JPEG, PNG or WebP photo."
    try:
        data = base64.b64decode(match.group(2), validate=True)
    except (binascii.Error, ValueError):
        return "The photo could not be read."
    suffix, looks_right = _IMAGE_TYPES[match.group(1)]
    if not looks_right(data):
        return "That file isn't a valid photo."
    if len(data) > MAX_IMAGE_BYTES:
        return "The photo is too large (10 MB at most)."
    return data, suffix


@lru_cache(maxsize=1)
def samples() -> dict[str, dict[str, Any]]:
    """The labelled catalogue photos, by file name."""
    entries = json.loads(SAMPLES_FILE.read_text(encoding="utf-8"))
    return {
        Path(entry["image"]).name: {
            "file": Path(entry["image"]).name,
            "label": entry["label"]["productDisplayName"],
            "path": IMAGES_DIR / entry["image"],
        }
        for entry in entries
    }


def load_sandbox_wishlist() -> list[dict[str, Any]]:
    path = SANDBOX_DIR / "wishlist.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def make_handler(
    conversation: Conversation, photo: PhotoCheck
) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/":
                self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/api/saved":
                self._json({"outfits": list_saved_outfits()})
            elif self.path == "/api/wishlist":
                self._json({"items": load_sandbox_wishlist()})
            elif self.path == "/api/samples":
                listed = [
                    {"file": s["file"], "label": s["label"]} for s in samples().values()
                ]
                self._json({"samples": listed})
            elif self.path.startswith("/samples/"):
                sample = samples().get(self.path.removeprefix("/samples/"))
                if sample is None:
                    self._json({"error": "Not found"}, status=404)
                else:
                    self._send(200, sample["path"].read_bytes(), "image/jpeg")
            else:
                self._json({"error": "Not found"}, status=404)

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY_BYTES:
                self._json(_error("The photo is too large."), status=413)
                return
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except (ValueError, json.JSONDecodeError):
                self._json(_error("Body must be JSON."), status=400)
                return
            if not isinstance(body, dict):
                self._json(_error("Body must be a JSON object."), status=400)
                return

            if self.path == "/api/message":
                self._json(conversation.send(str(body.get("text", ""))))
            elif self.path == "/api/confirm":
                self._json(conversation.answer(body.get("approved") is True))
            elif self.path == "/api/photo":
                self._json(self._check_photo(body))
            elif self.path == "/api/photo/confirm":
                self._json(photo.respond("confirm", body.get("approved") is True))
            elif self.path == "/api/photo/answer":
                self._json(photo.respond("question", str(body.get("answer", ""))))
            elif self.path == "/api/photo/reset":
                photo.reset()
                self._json({"type": "reset"})
            elif self.path == "/api/reset":
                conversation.reset()
                photo.reset()
                self._json({"type": "reset"})
            else:
                self._json({"error": "Not found"}, status=404)

        def _check_photo(self, body: dict[str, Any]) -> dict[str, Any]:
            goal = str(body.get("goal", ""))
            if body.get("sample"):
                sample = samples().get(str(body["sample"]))
                if sample is None:
                    return _error("Unknown sample photo.")
                return photo.check(goal, sample=sample["path"])
            if body.get("image"):
                decoded = decode_image(str(body["image"]))
                if isinstance(decoded, str):
                    return _error(decoded)
                data, suffix = decoded
                return photo.check(goal, image=data, suffix=suffix)
            return photo.check(goal)  # no photo: the agent asks for one

        def _json(self, data: dict[str, Any], status: int = 200) -> None:
            self._send(status, json.dumps(data).encode(), "application/json")

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:
            pass  # keep the terminal quiet; traces hold the details

    return Handler


def serve(
    conversation: Conversation,
    photo: PhotoCheck,
    host: str = "127.0.0.1",
    port: int = 8000,
) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), make_handler(conversation, photo))


def main() -> None:
    parser = argparse.ArgumentParser(description="Outfit planner web UI")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--max-steps", type=int, default=MAX_STEPS)
    parser.add_argument(
        "--no-browser", action="store_true", help="Don't open the page automatically."
    )
    args = parser.parse_args()

    client = OpenRouterClient()
    server = serve(
        Conversation(client, args.max_steps), PhotoCheck(client), port=args.port
    )
    url = f"http://127.0.0.1:{server.server_address[1]}"
    print(f"Outfit planner running at {url}  (Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
