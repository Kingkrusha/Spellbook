"""
Bastion special facilities (the Dungeon Master's Guide 2024 Bastion rules) and their manager.

A special facility is a room of a character's Bastion that does something: a Library, a Smithy, a War Room.
Each has the character level it needs, a prerequisite, the space it takes (Cramped, Roomy or Vast), how many
hirelings work in it and the one Bastion order it takes (Craft, Empower, Harvest, Recruit, Research or Trade).
The bundled ones are in ``bastions.json`` (seeded by schema migration 34); the rules that tie them together are
the "Bastions" rules page in ``rules.json``, which the Bastions page's "View Rules" button opens.

Headless (no Tk): the page is ``ui/bastions_view.py``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

from collection_manager import ItemManagerBase

# The Bastions rules page (rules.json), opened by the page's "View Rules" button.
RULES_PAGE = "Bastions"

# Facility levels, smallest first (a character gains special facilities at these levels).
LEVELS = (5, 9, 13, 17)

# Space, smallest first, with the most 5-foot squares each may cover.
SPACES = ("Cramped", "Roomy", "Vast")
SPACE_SQUARES = {"Cramped": 4, "Roomy": 16, "Vast": 36}

# The orders a special facility can be given (Maintain goes to the whole Bastion, never to one facility).
ORDERS = ("Craft", "Empower", "Harvest", "Recruit", "Research", "Trade")

DEFAULT_SPACE = "Roomy"
DEFAULT_ORDER = "Craft"
NO_PREREQUISITE = "None"

_LEADING_NUMBER = re.compile(r"\s*(\d+)")


def hireling_count(text) -> Optional[int]:
    """The number of hirelings in a facility's hirelings text ("1", "2+ (see below)"); None if there is none."""
    if isinstance(text, int):
        return text
    match = _LEADING_NUMBER.match(str(text or ""))
    return int(match.group(1)) if match else None


def space_rank(space: str) -> Optional[int]:
    """Cramped < Roomy < Vast, for sorting; None for a space that isn't one of the three."""
    try:
        return SPACES.index((space or "").strip().title())
    except ValueError:
        return None



_LEAD = re.compile(r"^\*\*(.+?)\.?\*\*")


def sections(name: str, description: str) -> List[Tuple[str, str]]:
    """``(title, text)`` for each part of a facility's text: the opening paragraphs under its own name, then each
    paragraph that starts with a bold lead-in ("**Craft: Book.**") together with the paragraphs after it. The Homebrew
    Studio compares a draft with the collection part by part."""
    out: List[Tuple[str, List[str]]] = [(name, [])]
    for para in (description or "").split("\n\n"):
        m = _LEAD.match(para.strip())
        if m:
            out.append((m.group(1).strip().rstrip("."), [para.strip()]))
        else:
            out[-1][1].append(para.strip())
    return [(t, "\n\n".join(p for p in paras if p)) for t, paras in out if any(paras)]

@dataclass
class Bastion:
    """One Bastion special facility."""
    name: str
    level: int = 5
    prerequisite: str = NO_PREREQUISITE
    space: str = DEFAULT_SPACE
    hirelings: str = "1"             # text, because a few say more than a number ("2+ (see below)")
    order: str = DEFAULT_ORDER
    source: str = ""
    description: str = ""
    is_official: bool = True
    is_custom: bool = False

    # ---- what the page shows and filters on

    @property
    def hireling_number(self) -> Optional[int]:
        return hireling_count(self.hirelings)

    @property
    def has_prerequisite(self) -> bool:
        return bool(self.prerequisite.strip()) and self.prerequisite.strip().lower() != "none"

    def plain_description(self) -> str:
        """The description with [[link]] markup replaced by its visible text (for searching)."""
        from object_link_sweep import strip_links
        return strip_links(self.description)

    def summary(self) -> str:
        """One line for the list: "Level 9 · Roomy · Craft"."""
        return f"Level {self.level} · {self.space} · {self.order}"

    # ---- storage

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "level": self.level,
            "prerequisite": self.prerequisite,
            "space": self.space,
            "hirelings": self.hirelings,
            "order": self.order,
            "source": self.source,
            "description": self.description,
            "is_official": self.is_official,
            "is_custom": self.is_custom,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Bastion":
        try:
            level = int(data.get("level", 5) or 5)
        except (TypeError, ValueError):
            level = 5
        hirelings = data.get("hirelings", "1")
        return cls(
            name=str(data.get("name", "Unknown")).strip() or "Unknown",
            level=level,
            prerequisite=str(data.get("prerequisite") or NO_PREREQUISITE).strip() or NO_PREREQUISITE,
            space=str(data.get("space") or DEFAULT_SPACE).strip() or DEFAULT_SPACE,
            hirelings=str(hirelings if hirelings not in (None, "") else "1").strip(),
            order=str(data.get("order") or DEFAULT_ORDER).strip() or DEFAULT_ORDER,
            source=str(data.get("source", "") or ""),
            description=str(data.get("description", "") or ""),
            is_official=bool(data.get("is_official", True)),
            is_custom=bool(data.get("is_custom", False)),
        )


class BastionManager(ItemManagerBase):
    """The Bastion special facilities stored in the database."""

    _instance: Optional["BastionManager"] = None

    LABEL_PLURAL = "bastion facilities"
    JSON_KEY = "bastions"
    MODEL = Bastion

    def _db_get_all(self): return self.db.get_all_bastions()
    def _db_get_by_name(self, name): return self.db.get_bastion_by_name(name)
    def _db_insert(self, data): return self.db.insert_bastion(data)
    def _db_update(self, row_id, data): return self.db.update_bastion(row_id, data)
    def _db_delete(self, row_id): return self.db.delete_bastion(row_id)

    def search_items(self, query: str, item_type: Optional[str] = None) -> list:
        """Facilities whose name, prerequisite or description holds ``query`` (``item_type``: an order)."""
        q = query.lower()
        return [b for b in self.items
                if (item_type is None or b.order == item_type)
                and (q in b.name.lower() or q in b.prerequisite.lower() or q in b.plain_description().lower())]

    def get_all_types(self) -> List[str]:
        """The orders in use (the built-in six first)."""
        extra = sorted({b.order for b in self.items if b.order and b.order not in ORDERS})
        return list(ORDERS) + extra

    def get_all_orders(self) -> List[str]:
        return self.get_all_types()

    def get_all_spaces(self) -> List[str]:
        extra = sorted({b.space for b in self.items if b.space and b.space not in SPACES})
        return list(SPACES) + extra

    def get_all_levels(self) -> List[int]:
        return sorted(set(LEVELS) | {b.level for b in self.items})

    def get_all_hireling_counts(self) -> List[int]:
        return sorted({n for n in (b.hireling_number for b in self.items) if n is not None})

    def get_all_tags(self) -> List[str]:
        return []                     # facilities have no tags (the bulk "Tags" action is not offered)


def get_bastion_manager() -> BastionManager:
    """The BastionManager singleton."""
    return BastionManager.get_instance()
