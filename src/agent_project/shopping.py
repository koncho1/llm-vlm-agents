"""Shop-or-skip tools: compare a garment seen in a shop with the user's wardrobe.

Read-only: find_similar_items, count_outfits.
Reversible write: add_to_wishlist (only adds; the wishlist file is the sandbox's).
"""

import itertools
import json
import os
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_project.tools import DATA_DIR

Color = Literal[
    "black", "white", "grey", "charcoal", "navy", "blue", "beige", "khaki", "tan",
    "brown", "olive", "green", "red", "burgundy", "yellow", "orange", "pink",
    "purple", "multicolor",
]  # fmt: skip
NEUTRALS = {
    "black", "white", "grey", "charcoal", "navy", "blue", "beige", "khaki", "tan",
    "brown",
}  # fmt: skip
RANK = {"casual": 0, "smart_casual": 1, "formal": 2}
MIN_OUTFITS_TO_BUY = 3
CANDIDATE_ID = "new"

# The model only names the type it sees. Category, formality, and weather come
# from this table, on the same scale as data/wardrobe.json, so the same photo
# always gets the same attributes. (Before this, the model rated a navy blazer
# "formal" and suited only to "cold", and it paired with nothing.)
GARMENT_TYPES: dict[str, tuple[str, str, list[str]]] = {
    "t-shirt": ("top", "casual", ["mild", "hot", "sun"]),
    "casual shirt": ("top", "casual", ["mild", "sun"]),
    "dress shirt": ("top", "smart_casual", ["mild", "sun"]),
    "sweater": ("top", "casual", ["cold", "mild"]),
    "hoodie": ("top", "casual", ["mild", "cold"]),
    "jeans": ("bottom", "casual", ["mild", "cold", "rain"]),
    "chinos": ("bottom", "smart_casual", ["mild", "sun"]),
    "shorts": ("bottom", "casual", ["hot", "sun"]),
    "joggers": ("bottom", "casual", ["cold", "mild"]),
    "suit trousers": ("bottom", "formal", ["mild"]),
    "sneakers": ("shoes", "casual", ["mild", "hot", "sun"]),
    "boots": ("shoes", "casual", ["cold", "rain", "mild"]),
    "loafers": ("shoes", "smart_casual", ["mild", "sun"]),
    "dress shoes": ("shoes", "formal", ["mild"]),
    "blazer": ("outerwear", "smart_casual", ["mild", "cold"]),
    "suit jacket": ("outerwear", "formal", ["mild"]),
    "puffer jacket": ("outerwear", "casual", ["cold", "snow", "wind", "mild"]),
    "raincoat": ("outerwear", "casual", ["rain", "wind", "mild"]),
    "trench coat": ("outerwear", "smart_casual", ["rain", "mild", "cold"]),
    "wool coat": ("outerwear", "smart_casual", ["cold", "wind"]),
    "denim jacket": ("outerwear", "casual", ["mild"]),
}
GarmentType = Literal[tuple(GARMENT_TYPES)]  # type: ignore[valid-type]


class Garment(BaseModel):
    """What the model read from the photo: a name, a type, and a colour."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=3, max_length=60, description="e.g. 'Navy blazer'.")
    garment_type: GarmentType = Field(description="Closest type in the list.")
    color: Color = Field(description="Main colour.")

    def key(self) -> tuple[str, str]:
        return (self.garment_type, self.color)

    def attributes(self) -> dict[str, Any]:
        category, formality, weather = GARMENT_TYPES[self.garment_type]
        return {
            **self.model_dump(),
            "category": category,
            "formality": formality,
            "weather_tags": weather,
        }


class SimilarArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    garment_type: GarmentType
    color: Color


class CountOutfitsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    garment: Garment


class WishlistArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    garment: Garment
    reason: str = Field(min_length=3, description="Why it is worth buying.")


def _wardrobe() -> list[dict[str, Any]]:
    return json.loads((DATA_DIR / "wardrobe.json").read_text(encoding="utf-8"))


def find_similar_items(garment_type: str, color: str) -> dict[str, Any]:
    """Owned items the garment would duplicate: the same type in the same colour.

    Category, colour, and formality alone were too coarse: on real product
    photos they made a black casual shirt a "duplicate" of a black sweater.
    """
    args = SimilarArgs(garment_type=garment_type, color=color)
    category = GARMENT_TYPES[args.garment_type][0]
    wardrobe = _wardrobe()
    same = [
        item
        for item in wardrobe
        if (item["garment_type"], item["color"]) == (args.garment_type, args.color)
    ]
    return {
        "compared_as": f"{args.color} {args.garment_type}",
        "duplicates": [{"id": i["id"], "name": i["name"]} for i in same],
        "owned_in_category": [
            f"{i['id']} {i['name']}" for i in wardrobe if i["category"] == category
        ],
    }


def _compatible(items: list[dict[str, Any]]) -> bool:
    ranks = [RANK[i["formality"]] for i in items]
    bold = [i for i in items if i["color"] not in NEUTRALS]
    common_weather = set.intersection(*(set(i["weather_tags"]) for i in items))
    return max(ranks) - min(ranks) <= 1 and len(bold) <= 1 and bool(common_weather)


def outfits_with(garment: Garment) -> list[list[dict[str, Any]]]:
    """Every top + bottom + shoes outfit (plus the garment if it is outerwear)."""
    candidate = {"id": CANDIDATE_ID, **garment.attributes()}
    category = candidate["category"]
    owned = _wardrobe()
    slots = {
        c: [candidate] if category == c else [i for i in owned if i["category"] == c]
        for c in ("top", "bottom", "shoes")
    }
    outfits = []
    for combo in itertools.product(slots["top"], slots["bottom"], slots["shoes"]):
        outfit = [*combo, candidate] if category == "outerwear" else list(combo)
        if _compatible(outfit):
            outfits.append(outfit)
    return outfits


def count_outfits(garment: dict[str, Any]) -> dict[str, Any]:
    """How many complete outfits the garment makes with what the user owns."""
    args = CountOutfitsArgs(garment=garment)
    outfits = outfits_with(args.garment)
    pairs = sorted(
        {(i["id"], i["name"]) for o in outfits for i in o if i["id"] != CANDIDATE_ID}
    )
    return {
        "garment": args.garment.attributes(),
        "outfit_count": len(outfits),
        "examples": [
            [f"{i['id']} {i['name']}" for i in o if i["id"] != CANDIDATE_ID]
            for o in outfits[:4]
        ],
        "pairs_with": [f"{i} {n}" for i, n in pairs],
        "rule": "Items in an outfit share a weather tag, differ by at most one "
        "formality level, and include at most one non-neutral colour.",
    }


def _wishlist_path() -> Path:
    return Path(os.getenv("WISHLIST_PATH") or DATA_DIR / "wishlist.json")


def load_wishlist() -> list[dict[str, Any]]:
    path = _wishlist_path()
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def add_to_wishlist(garment: dict[str, Any], reason: str) -> dict[str, Any]:
    args = WishlistArgs(garment=garment, reason=reason)
    wishlist = load_wishlist()
    if any(w["name"].casefold() == args.garment.name.casefold() for w in wishlist):
        return {"status": "already_exists", "name": args.garment.name}
    entry = {**args.garment.attributes(), "reason": args.reason}
    path = _wishlist_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([*wishlist, entry], indent=2), encoding="utf-8")
    return {"status": "added", "entry": entry, "wishlist_size": len(wishlist) + 1}


def _tool(name: str, description: str, args: type[BaseModel]) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": args.model_json_schema(),
        },
    }


SHOP_TOOLS = [
    _tool(
        "find_similar_items",
        "List owned items the garment would duplicate (same type and colour), "
        "plus everything owned in that category.",
        SimilarArgs,
    ),
    _tool(
        "count_outfits",
        "Count the complete outfits the garment would make with the user's "
        "wardrobe, with examples and the owned items it pairs with.",
        CountOutfitsArgs,
    ),
    _tool(
        "add_to_wishlist",
        "Add the garment to the user's wishlist. Only when the user asked for it.",
        WishlistArgs,
    ),
]
SHOP_FUNCTIONS = {
    "find_similar_items": find_similar_items,
    "count_outfits": count_outfits,
    "add_to_wishlist": add_to_wishlist,
}
SHOP_ARGS: dict[str, type[BaseModel]] = {
    "find_similar_items": SimilarArgs,
    "count_outfits": CountOutfitsArgs,
    "add_to_wishlist": WishlistArgs,
}
