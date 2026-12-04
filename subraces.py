"""Subraces: lineages that belong to another lineage.

A subrace is an ordinary lineage row with ``parent`` set to the display name of the lineage it belongs
to ("Hill Dwarf" -> "Dwarf"). The parent is matched by entry, not by exact name, so "Dwarf" also covers
"Dwarf (Legacy)" (legacy_content.legacy_pair_key). Only one level is allowed: a lineage that is itself a
subrace can't be a parent, and a subrace whose parent no longer exists is treated as a lineage of its own.

A character keeps the most specific choice in ``character.lineage`` ("Hill Dwarf" when a subrace is
picked, "Dwarf" when not), so characters made before subraces existed need no change. What the character
actually has is :func:`merged`: the subrace's traits added to the parent's, unless the subrace already
lists every trait (``replaces_parent_traits``, how the 2014 books printed subraces).

This module is headless (no Tk); lineage.LineageManager wraps it.
"""

import dataclasses
import re
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from legacy_content import legacy_pair_key, strip_legacy_suffix


class Family:
    """Who is whose subrace, for one list of lineages (built once per list; cheap lookups after)."""

    def __init__(self, lineages: Iterable):
        self.lineages = list(lineages)
        self._parents: Dict[str, list] = {}           # key -> top-level lineages with that key
        for lin in self.lineages:
            if not (lin.parent or "").strip():
                self._parents.setdefault(legacy_pair_key(lin.name), []).append(lin)
        self._children: Dict[str, list] = {}
        for lin in self.lineages:
            if self.parent_key(lin):
                self._children.setdefault(self.parent_key(lin), []).append(lin)

    def parent_key(self, lineage) -> str:
        """The entry key of the lineage this one belongs to, or "" when it is a lineage of its own."""
        parent = (getattr(lineage, "parent", "") or "").strip()
        if not parent:
            return ""
        key = legacy_pair_key(parent)
        if not key or key == legacy_pair_key(lineage.name) or key not in self._parents:
            return ""
        return key

    def is_subrace(self, lineage) -> bool:
        return bool(self.parent_key(lineage))

    def parent_of(self, lineage):
        """The parent lineage: the version named exactly like ``parent``, else the 2024 one, else any."""
        key = self.parent_key(lineage)
        if not key:
            return None
        candidates = self._parents[key]
        wanted = lineage.parent.strip().lower()
        exact = [c for c in candidates if c.name.lower() == wanted]
        current = [c for c in candidates if not getattr(c, "is_legacy", False)]
        return (exact or current or candidates)[0]

    def subraces(self, lineage) -> list:
        """The subraces of a top-level lineage (any of its versions); [] for a subrace."""
        if lineage is None or self.is_subrace(lineage):
            return []
        return list(self._children.get(legacy_pair_key(lineage.name), []))

    def has_subraces(self, lineage) -> bool:
        return bool(self.subraces(lineage))

    def top_level(self, lineages: Optional[Iterable] = None) -> list:
        """The lineages that are not subraces (of ``lineages``, or of every lineage)."""
        return [l for l in (self.lineages if lineages is None else lineages) if not self.is_subrace(l)]

    def split(self, name: str) -> Tuple[str, str]:
        """A character's lineage choice as (lineage, subrace) for the two drop-downs.

        "Hill Dwarf" -> ("Dwarf", "Hill Dwarf"); "Dwarf" -> ("Dwarf", ""); unknown names stay as they are.
        """
        name = (name or "").strip()
        lin = self.find(name)
        if lin is None or not self.is_subrace(lin):
            return name, ""
        return self.parent_of(lin).name, lin.name

    def find(self, name: str):
        wanted = (name or "").strip().lower()
        if not wanted:
            return None
        return next((l for l in self.lineages if l.name.lower() == wanted), None)

    def merged(self, lineage):
        """What a character with this lineage has: a subrace's traits joined to its parent's."""
        if lineage is None or lineage.replaces_parent_traits:
            return lineage
        parent = self.parent_of(lineage)
        if parent is None:
            return lineage
        return merge_traits(parent, lineage)


def merge_traits(parent, subrace):
    """``subrace`` with the parent's traits first; a subrace trait with the same name replaces the parent's."""
    own = {t.name.strip().lower(): t for t in subrace.traits}
    traits, used = [], set()
    for trait in parent.traits:
        k = trait.name.strip().lower()
        if k in own:
            traits.append(own[k])
            used.add(k)
        else:
            traits.append(trait)
    traits.extend(t for t in subrace.traits if t.name.strip().lower() not in used)
    return dataclasses.replace(subrace, traits=traits)


# ------------------------------------------------------------------------------------- migration

_PAREN = re.compile(r"^(?P<base>.+?)\s*\((?P<what>[^)]*)\)\s*$")


def guess_parent(name: str, top_level_names: Iterable[str]) -> str:
    """The lineage a stand-alone subrace entry looks like it belongs to, or "".

    Used once, to sort entries made before subraces existed: "Hill Dwarf", "Dwarf (Mark of Warding)",
    "Tiefling (Bloodline of Zariel)", "Variant Human" -> the plain-named lineage that exists. A version
    tag ("Orc (Legacy: VGM)") is not a subrace, and the last word must be the whole parent name.
    """
    known = {}
    for n in top_level_names:
        plain = strip_legacy_suffix(n)
        if plain:
            known.setdefault(plain.lower(), plain)
    base = strip_legacy_suffix(name or "")
    if not base:
        return ""
    match = _PAREN.match(base)
    if match and not match.group("what").lower().startswith("legacy"):
        parent = known.get(match.group("base").strip().lower())
        return parent if parent and parent.lower() != base.lower() else ""
    words = base.split()
    if len(words) >= 2:
        parent = known.get(words[-1].lower())
        if parent:
            return parent
    return ""
