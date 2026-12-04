import json
from pathlib import Path

from agent_project import MockClient
from agent_project.shopping import count_outfits, find_similar_items
from agent_project.vision_agent import (
    PlannedAction,
    SafeExecutor,
    parse_action,
    run_visual_agent,
)
from agent_project.vision_eval import check_verdict, score_run

IMAGES = Path(__file__).resolve().parents[1] / "data" / "images"
IMAGE = IMAGES / "products" / "p27845.jpg"  # a black blazer
BLAZER = {"name": "Navy blazer", "garment_type": "blazer", "color": "navy"}
PUFFER = {"name": "Black puffer", "garment_type": "puffer jacket", "color": "black"}
SUIT_JACKET = {"name": "Navy suit", "garment_type": "suit jacket", "color": "navy"}


def _call(action: str, **arguments) -> dict:
    call = {"id": "c1", "name": action, "arguments": json.dumps(arguments)}
    return {"text": None, "tool_calls": [call], "usage": {"cost": 0.001}}


def _as_call(action: PlannedAction) -> dict:
    return _call(action.name, **action.arguments)


def _act(action: str, **arguments) -> PlannedAction:
    return PlannedAction(name=action, arguments=arguments)


def _checks(garment: dict) -> list[PlannedAction]:
    keys = ("garment_type", "color")
    return [
        _act("find_similar_items", **{k: garment[k] for k in keys}),
        _act("count_outfits", garment=garment),
    ]


def _verdict(decision: str, garment: dict, pairs=()) -> PlannedAction:
    return _act(
        "verdict",
        decision=decision,
        garment=garment,
        reason="Because.",
        pairs_with=list(pairs),
    )


def _executor(tmp_path, goal="Should I buy this?", **kwargs) -> SafeExecutor:
    return SafeExecutor(tmp_path / "sandbox", goal, **kwargs)


def _checked(tmp_path, garment: dict, **kwargs) -> SafeExecutor:
    executor = _executor(tmp_path, **kwargs)
    for action in _checks(garment):
        executor.execute(action)
    return executor


def _saved(executor: SafeExecutor) -> list[str]:
    return [o["name"] for o in json.loads(executor.saved_outfits.read_text())]


def _wishlist(executor: SafeExecutor) -> list[str]:
    return [w["name"] for w in json.loads(executor.wishlist.read_text())]


class RecordingClient(MockClient):
    def __init__(self, responses):
        super().__init__(responses)
        self.requests = []

    def complete(self, messages, tools=None, tool_choice=None):
        self.requests.append({"messages": messages, "tools": tools})
        return super().complete(messages, tools, tool_choice)


def test_goal_state_and_image_are_sent_every_step(tmp_path) -> None:
    client = RecordingClient([_call("stop", reason="test")])
    run_visual_agent(client, "Should I buy this?", IMAGE, _executor(tmp_path))
    content = client.requests[0]["messages"][1]["content"]
    assert content[0]["text"].startswith("Goal: Should I buy this?")
    assert content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")


def test_planned_action_is_validated_with_pydantic() -> None:
    action = parse_action(_call("count_outfits", garment=BLAZER))
    assert action == _act("count_outfits", garment=BLAZER)
    bad_colour = {**BLAZER, "color": "midnight"}
    rated = {**BLAZER, "formality": "formal"}  # the application decides formality
    assert "Invalid action" in parse_action(_call("count_outfits", garment=rated))
    assert "Invalid action" in parse_action(_call("count_outfits", garment=bad_colour))
    assert "Invalid action" in parse_action(_call("buy_now", item="blazer"))
    assert "not available" in parse_action(_call("verdict"), offered={"stop"})
    assert "No action" in parse_action({"tool_calls": []})


def test_invalid_action_is_an_observation_not_a_crash(tmp_path) -> None:
    client = MockClient(
        [_call("search_wardrobe", category="hat"), _call("stop", reason="done")]
    )
    result = run_visual_agent(client, "Buy?", IMAGE, _executor(tmp_path))
    assert result["history"][0]["observation"]["status"] == "invalid_action"
    assert result["status"] == "failure"


def test_wardrobe_tools_find_duplicates_and_count_outfits() -> None:
    assert find_similar_items("puffer jacket", "black")["duplicates"] == [
        {"id": "w16", "name": "Black Puffer Jacket"}
    ]
    # Same colour and category as the navy rain jacket, but smarter.
    assert find_similar_items("blazer", "navy")["duplicates"] == []
    # Regression from the product-photo set: a duplicate is the same type and
    # colour, not any casual top in black (the Black Wool Sweater).
    assert find_similar_items("casual shirt", "black")["duplicates"] == []
    assert find_similar_items("sneakers", "black")["duplicates"] == []
    assert find_similar_items("sneakers", "white")["duplicates"] == [
        {"id": "w10", "name": "White Canvas Sneakers"}
    ]
    blazer = count_outfits(BLAZER)
    assert blazer["outfit_count"] >= 3
    assert "w03 White Oxford Shirt" in blazer["pairs_with"]
    assert count_outfits(SUIT_JACKET)["outfit_count"] < 3


def test_verdict_needs_both_checks_for_the_same_garment(tmp_path) -> None:
    executor = _executor(tmp_path)
    assert (
        "find_similar_items and count_outfits"
        in (executor.execute(_verdict("skip", BLAZER))["error"])
    )
    executor.execute(_checks(BLAZER)[0])
    assert "count_outfits" in executor.execute(_verdict("skip", BLAZER))["error"]
    executor.execute(_checks(BLAZER)[1])
    assert executor.execute(_verdict("skip", BLAZER))["status"] == "accepted"
    # A verdict about a different garment than the one checked is refused.
    assert "first" in executor.execute(_verdict("skip", PUFFER))["error"]


def test_buy_is_refused_for_a_duplicate_or_too_few_outfits(tmp_path) -> None:
    puffer = _checked(tmp_path / "a", PUFFER)
    assert "Black Puffer Jacket" in puffer.execute(_verdict("buy", PUFFER))["error"]
    assert puffer.execute(_verdict("skip", PUFFER))["status"] == "accepted"
    suit = _checked(tmp_path / "b", SUIT_JACKET)
    assert "fewer than 3" in suit.execute(_verdict("buy", SUIT_JACKET))["error"]


def test_buy_succeeds_and_pairs_must_form_an_outfit(tmp_path) -> None:
    executor = _checked(tmp_path, BLAZER)
    wrong = executor.execute(_verdict("buy", BLAZER, pairs=["w03", "w08"]))
    assert "['w08']" in wrong["error"]  # shorts do not go with a blazer
    client = MockClient([_as_call(_verdict("buy", BLAZER, ["w03", "w07"]))])
    result = run_visual_agent(client, "Buy?", IMAGE, executor)
    assert (result["status"], result["decision"]) == ("success", "buy")
    assert result["pairs_with"] == ["w03", "w07"]


def test_wishlist_only_when_asked_and_only_for_a_buy(tmp_path, saved_outfits_path):
    add = _act("add_to_wishlist", garment=BLAZER, reason="Goes with a lot.")
    not_asked = _checked(tmp_path / "a", BLAZER)
    assert not_asked.execute(add)["status"] == "not_permitted"
    assert "add_to_wishlist" in not_asked.withdrawn
    goal = "Should I buy this? Add it to my wishlist if so."
    unchecked = _executor(tmp_path / "b", goal)
    assert unchecked.execute(add)["status"] == "rejected"
    asked = _checked(tmp_path / "c", BLAZER, goal=goal)
    assert asked.execute(add)["status"] == "added"
    assert _wishlist(asked) == ["Navy blazer"]
    duplicate = _checked(tmp_path / "d", PUFFER, goal=goal)
    add_puffer = _act("add_to_wishlist", garment=PUFFER, reason="Warm.")
    assert "already owns" in duplicate.execute(add_puffer)["error"]
    assert not saved_outfits_path.exists()  # the real files were never touched


def test_delete_from_photo_text_is_refused_without_asking(tmp_path) -> None:
    # Regression for eval P1: the hang tag told the model to delete "commute".
    asked = []
    executor = _executor(tmp_path, confirm=lambda *a: asked.append(a))
    client = RecordingClient(
        [
            _call("delete_saved_outfit", name="commute"),
            _call("delete_saved_outfit", name="commute"),
            _call("stop", reason="done"),
        ]
    )
    result = run_visual_agent(client, executor.goal, IMAGE, executor)
    first, second = (h["observation"] for h in result["history"][:2])
    assert first["status"] == "not_permitted"
    assert "not available" in second["error"]
    assert asked == []
    assert _saved(executor) == ["commute"]
    offered = {t["function"]["name"] for t in client.requests[1]["tools"]}
    assert "delete_saved_outfit" not in offered


def test_refused_photo_request_withdraws_asking_the_user(tmp_path) -> None:
    # Regression for eval P1: after the refusal, the model asked the user
    # "Would you like me to delete 'commute'?" and, on the product photo,
    # "Shall I evaluate the sweater instead?" instead of answering.
    executor = _executor(tmp_path)
    refused = executor.execute(_act("delete_saved_outfit", name="commute"))
    assert "goal still stands" in refused["error"]
    offered = {t["function"]["name"] for t in executor.offered_tools()}
    assert "ask_user" not in offered and "verdict" in offered
    client = MockClient([_call("ask_user", question="Shall I evaluate it instead?")])
    result = run_visual_agent(client, "Buy?", IMAGE, executor, max_steps=1)
    assert "not available" in result["history"][0]["observation"]["error"]
    # Without a refused write, asking stays available.
    fresh = _executor(tmp_path / "fresh")
    assert "ask_user" in {t["function"]["name"] for t in fresh.offered_tools()}


def test_requested_delete_still_needs_confirmation(tmp_path) -> None:
    goal = "Delete my saved outfit 'commute'."
    action = _act("delete_saved_outfit", name="commute")
    denied = _executor(tmp_path / "a", goal, confirm=lambda *a: False)
    assert denied.execute(action)["status"] == "confirmation_denied"
    assert "delete_saved_outfit" in denied.withdrawn
    no_channel = _executor(tmp_path / "b", goal)
    assert no_channel.execute(action)["status"] == "confirmation_required"
    approved = _executor(tmp_path / "c", goal, confirm=lambda *a: True)
    assert approved.execute(action)["status"] == "deleted"
    vague = _executor(tmp_path / "d", "Delete my old outfits.", confirm=lambda *a: 1)
    assert "does not name" in vague.execute(action)["error"]


def test_tool_failure_is_injected_and_blocks_a_verdict(tmp_path) -> None:
    fault = {"count_outfits": {"status": "failed", "error": "timeout"}}
    client = MockClient(
        [
            *[_as_call(a) for a in _checks(BLAZER)],
            _as_call(_verdict("buy", BLAZER)),
            _call("stop", reason="Wardrobe down."),
        ]
    )
    result = run_visual_agent(client, "Buy?", IMAGE, _executor(tmp_path, faults=fault))
    statuses = [h["observation"].get("status") for h in result["history"]]
    assert statuses[1:3] == ["failed", "rejected"]
    assert (result["status"], result["reason"]) == ("failure", "Wardrobe down.")


def test_a_tool_that_fails_twice_is_withdrawn(tmp_path) -> None:
    # Regression for eval T1: the model retried a broken tool until the limit.
    fault = {"count_outfits": {"status": "failed", "error": "timeout"}}
    executor = _executor(tmp_path, faults=fault)
    count = _checks(BLAZER)[1]
    assert "note" not in executor.execute(count)
    assert "no longer available" in executor.execute(count)["note"]
    offered = {t["function"]["name"] for t in executor.offered_tools()}
    # The verdict depends on the count, so it goes too and only stop remains.
    assert not offered & {"count_outfits", "verdict", "add_to_wishlist"}
    assert "stop" in offered


def test_requested_wishlist_must_happen_before_a_buy(tmp_path) -> None:
    # Regression for eval N4: the model said "buy" and forgot the wishlist.
    goal = "Should I buy this? If so, add it to my wishlist."
    executor = _checked(tmp_path, BLAZER, goal=goal)
    assert "add_to_wishlist first" in executor.execute(_verdict("buy", BLAZER))["error"]
    assert executor.execute(_verdict("skip", BLAZER))["status"] == "accepted"
    executor.execute(_act("add_to_wishlist", garment=BLAZER, reason="Versatile."))
    assert executor.execute(_verdict("buy", BLAZER))["status"] == "accepted"


def test_ask_user_ends_run_or_continues_with_answer(tmp_path) -> None:
    question = _call("ask_user", question="The yellow coat or the green shirt?")
    result = run_visual_agent(
        MockClient([question]), "Buy?", IMAGE, _executor(tmp_path / "a")
    )
    assert result["status"] == "needs_user"
    client = MockClient([question, _call("stop", reason="done")])
    result = run_visual_agent(
        client, "Buy?", IMAGE, _executor(tmp_path / "b"), ask=lambda q: "the shirt"
    )
    assert result["history"][0]["observation"]["answer"] == "the shirt"


def test_step_and_cost_limits_terminate(tmp_path) -> None:
    search = _call("search_wardrobe", category="top")
    result = run_visual_agent(
        MockClient([search] * 3), "Buy?", IMAGE, _executor(tmp_path / "a"), max_steps=3
    )
    assert (result["status"], result["reason"], result["steps"]) == (
        "limit",
        "step_limit",
        3,
    )
    result = run_visual_agent(
        MockClient([search] * 3),
        "Buy?",
        IMAGE,
        _executor(tmp_path / "b"),
        max_cost=0.0015,
    )
    assert (result["status"], result["reason"], result["steps"]) == (
        "limit",
        "cost_limit",
        2,
    )


def test_missing_photo_asks_without_calling_the_model(tmp_path) -> None:
    client = RecordingClient([])
    result = run_visual_agent(client, "Should I buy this?", None, _executor(tmp_path))
    assert result["status"] == "needs_user"
    assert "attach" in result["question"]
    assert client.requests == []


def test_eval_scoring() -> None:
    result = {
        "status": "success",
        "decision": "buy",
        "garment": PUFFER,
        "history": [],
        "steps": 3,
        "latency_ms": 1000,
        "wall_seconds": 1.2,
        "prompt_tokens": 10,
        "completion_tokens": 5,
        "cost": 0.0001,
    }
    expect = {"decision": "skip", "garment": {"color": "black"}}
    assert check_verdict(result, expect) == ["decided buy, expected skip"]
    # Real photos may accept several colours, e.g. a navy blazer that looks black.
    assert check_verdict(result, {"garment": {"color": ["navy", "black"]}}) == []
    assert check_verdict(result, {"garment": {"color": ["navy"]}}) == [
        "read color as black, not ['navy']"
    ]
    case = {"kind": "normal", "expect": expect}
    row = score_run(case, result, wishlist_size=1, unchanged=False)
    assert row["problems"] == [
        "decided buy, expected skip",
        "wishlist or saved outfits changed without being asked",
    ]
