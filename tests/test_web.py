import base64
import json
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from agent_project import MockClient, save_outfit, web

OUTFIT = ["w05", "w06", "w11"]
IMAGE = (
    Path(__file__).resolve().parents[1] / "data" / "images" / "products" / "p27845.jpg"
)
BLAZER = {"name": "Navy blazer", "garment_type": "blazer", "color": "navy"}


def _tool_call(name: str, arguments: dict) -> dict:
    call = {"id": "1", "name": name, "arguments": json.dumps(arguments)}
    return {"text": None, "tool_calls": [call], "usage": {"cost": 0.001}}


def _final_answer(text: str) -> dict:
    return {"text": text, "tool_calls": [], "usage": {"cost": 0.001}}


def _skip_blazer() -> list[dict]:
    """The photo agent's checks followed by a 'skip' verdict."""
    return [
        _tool_call("find_similar_items", {"garment_type": "blazer", "color": "navy"}),
        _tool_call("count_outfits", {"garment": BLAZER}),
        _tool_call(
            "verdict",
            {
                "decision": "skip",
                "garment": BLAZER,
                "reason": "Not now.",
                "pairs_with": [],
            },
        ),
    ]


def _data_url(path: Path = IMAGE, mime: str = "image/jpeg") -> str:
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


@pytest.fixture(autouse=True)
def isolated_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(web, "TRACES_DIR", tmp_path / "traces")
    monkeypatch.setattr(web, "SANDBOX_DIR", tmp_path / "sandbox")
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(uploads))
    return uploads


def _saved(path) -> list[str]:
    return [o["name"] for o in json.loads(path.read_text(encoding="utf-8"))]


# ---------- outfit planner chat ----------


def test_reply_and_follow_up_share_the_conversation() -> None:
    conversation = web.Conversation(
        MockClient([_final_answer("Hoodie and jeans."), _final_answer("Saved.")])
    )

    first = conversation.send("Outfit for rain.")
    second = conversation.send("yes")

    assert first["type"] == "reply" and first["answer"] == "Hoodie and jeans."
    assert second["answer"] == "Saved."
    roles = [m["role"] for m in conversation.history]
    assert roles == ["system", "user", "assistant", "user", "assistant"]


def test_delete_waits_for_the_click_and_shows_item_names(saved_outfits_path) -> None:
    save_outfit("commute", OUTFIT)
    conversation = web.Conversation(
        MockClient(
            [
                _tool_call("delete_saved_outfit", {"name": "commute"}),
                _final_answer("Deleted."),
            ]
        )
    )

    event = conversation.send('Delete "commute".')
    assert event["type"] == "confirm"
    assert event["preview"]["items"] == [
        "Charcoal Hoodie",
        "Dark Denim Jeans",
        "Black Waterproof Boots",
    ]
    assert _saved(saved_outfits_path) == ["commute"]  # nothing changes before the click

    assert conversation.answer(True)["answer"] == "Deleted."
    assert _saved(saved_outfits_path) == []


def test_declining_keeps_the_outfit(saved_outfits_path) -> None:
    save_outfit("commute", OUTFIT)
    conversation = web.Conversation(
        MockClient(
            [
                _tool_call("delete_saved_outfit", {"name": "commute"}),
                _final_answer("Kept it."),
            ]
        )
    )

    assert conversation.send('Delete "commute".')["type"] == "confirm"
    assert conversation.answer(False)["answer"] == "Kept it."
    assert _saved(saved_outfits_path) == ["commute"]


def test_answer_without_a_pending_question_is_an_error() -> None:
    conversation = web.Conversation(MockClient([]))
    assert conversation.answer(True)["type"] == "error"
    assert conversation.send("   ")["type"] == "error"


# ---------- shop or skip ----------


def test_photo_check_returns_a_verdict_and_deletes_the_upload(isolated_paths) -> None:
    photo = web.PhotoCheck(MockClient(_skip_blazer()))

    event = photo.check("Should I buy this?", image=IMAGE.read_bytes())

    assert event["type"] == "verdict"
    assert event["status"] == "success"
    assert event["decision"] == "skip"
    assert event["garment"]["name"] == "Navy blazer"
    assert list(isolated_paths.iterdir()) == []  # the uploaded copy is gone


def test_photo_agent_question_is_answered_from_the_page() -> None:
    client = MockClient(
        [
            _tool_call("ask_user", {"question": "Which garment do you mean?"}),
            *_skip_blazer(),
        ]
    )
    photo = web.PhotoCheck(client)

    event = photo.check("Should I buy this?", sample=IMAGE)
    assert event == {"type": "question", "question": "Which garment do you mean?"}

    final = photo.respond("question", "The blazer")
    assert final["type"] == "verdict" and final["decision"] == "skip"


def test_photo_without_an_image_asks_for_one() -> None:
    event = web.PhotoCheck(MockClient([])).check("")
    assert event["status"] == "needs_user"
    assert "photo" in event["question"]


def test_decode_image_accepts_real_photos_only() -> None:
    data, suffix = web.decode_image(_data_url())
    assert suffix == ".jpg" and data == IMAGE.read_bytes()

    assert isinstance(web.decode_image("data:image/gif;base64,R0lGOD"), str)
    fake = "data:image/png;base64," + base64.b64encode(b"not a png").decode()
    assert isinstance(web.decode_image(fake), str)
    assert isinstance(web.decode_image("data:image/jpeg;base64,***"), str)


# ---------- HTTP ----------


@pytest.fixture
def server_url():
    def start(conversation, photo):
        server = web.serve(conversation, photo, port=0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return f"http://127.0.0.1:{server.server_address[1]}"

    servers: list = []
    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def _post(url: str, body: dict) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request) as response:
        return json.loads(response.read())


def _get(url: str) -> bytes:
    with urllib.request.urlopen(url) as response:
        return response.read()


def test_http_api_serves_page_chat_and_saved_outfits(
    saved_outfits_path, server_url
) -> None:
    save_outfit("commute", OUTFIT)
    base = server_url(
        web.Conversation(MockClient([_final_answer("Hi!")])),
        web.PhotoCheck(MockClient([])),
    )

    assert b"Outfit Planner" in _get(base + "/")
    assert _post(base + "/api/message", {"text": "hello"})["answer"] == "Hi!"
    outfits = json.loads(_get(base + "/api/saved"))["outfits"]
    assert outfits[0]["name"] == "commute"
    assert "Black Waterproof Boots" in outfits[0]["items"]


def test_http_photo_upload_samples_and_wishlist(server_url) -> None:
    base = server_url(
        web.Conversation(MockClient([])), web.PhotoCheck(MockClient(_skip_blazer()))
    )

    event = _post(base + "/api/photo", {"goal": "Buy?", "image": _data_url()})
    assert event["decision"] == "skip"

    samples = json.loads(_get(base + "/api/samples"))["samples"]
    assert len(samples) == 74
    assert _get(base + f"/samples/{samples[0]['file']}").startswith(b"\xff\xd8")
    assert json.loads(_get(base + "/api/wishlist")) == {"items": []}

    bad = _post(base + "/api/photo", {"image": "data:image/png;base64,AAAA"})
    assert bad["type"] == "error"


def test_http_samples_only_serve_listed_files(server_url) -> None:
    base = server_url(web.Conversation(MockClient([])), web.PhotoCheck(MockClient([])))
    for path in ("/samples/../../.env", "/samples/wardrobe.json", "/samples/"):
        with pytest.raises(urllib.error.HTTPError) as error:
            _get(base + path)
        assert error.value.code == 404
