"""Interactive entry point: should I buy the garment in this photo?"""

import argparse
from datetime import UTC, datetime
from pathlib import Path

from agent_project.cli import TRACES_DIR, ask_user
from agent_project.llm import OpenRouterClient
from agent_project.tools import DATA_DIR, search_wardrobe
from agent_project.vision_agent import SafeExecutor, run_visual_agent

SANDBOX_DIR = DATA_DIR.parent / "sandbox"


def main() -> None:
    parser = argparse.ArgumentParser(description="Shop-or-skip from a garment photo")
    parser.add_argument("goal", help="e.g. 'Should I buy this?'")
    parser.add_argument("--image", type=Path, help="Photo of the garment.")
    args = parser.parse_args()

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    trace_path = TRACES_DIR / f"vision-{stamp}.jsonl"
    executor = SafeExecutor(SANDBOX_DIR, args.goal, confirm=ask_user)
    result = run_visual_agent(
        OpenRouterClient(),
        args.goal,
        args.image,
        executor,
        trace_path,
        ask=lambda question: input(f"\n{question}\n> ").strip(),
    )

    if result["status"] == "success":
        print(f"\n{result['decision'].upper()}: {result['garment']['name']}")
        print(result["summary"])
        if result["pairs_with"]:
            names = {i["id"]: i["name"] for i in search_wardrobe()["items"]}
            pairs = [names.get(i, i) for i in result["pairs_with"]]
            print("Wear it with: " + ", ".join(pairs))
    else:
        reason = result.get("reason") or result.get("question") or ""
        print(f"\nNo verdict: {result['status']} {reason}".rstrip())
    print(
        f"\n{result['steps']} steps, USD {result['cost']:.5f}, "
        f"{result['wall_seconds']} s. Trace: {trace_path}"
    )
    print(f"Wishlist and saved outfits live in the sandbox: {SANDBOX_DIR}")


if __name__ == "__main__":
    main()
