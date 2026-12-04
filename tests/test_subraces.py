"""Subraces belong to their lineage (subraces.py, lineage.LineageManager, database migration 33)."""

import os
import shutil
import sqlite3
import tempfile
from types import SimpleNamespace

import pytest

from lineage import Lineage, LineageTrait
from subraces import Family, guess_parent, merge_traits


def L(name, traits=(), parent="", replaces=False, legacy=False, speed=30, custom=False):
    return Lineage(name=name, traits=[LineageTrait(t, f"{t} text") for t in traits], parent=parent,
                   replaces_parent_traits=replaces, is_legacy=legacy, speed=speed, is_custom=custom,
                   is_official=not custom)


def test_guess_parent_patterns():
    known = ["Dwarf", "Elf", "Human", "Tiefling", "Half-Elf", "Orc (Legacy: VGM)", "Hill Dwarf"]
    assert guess_parent("Hill Dwarf", known) == "Dwarf"
    assert guess_parent("Dwarf (Mark of Warding)", known) == "Dwarf"
    assert guess_parent("Tiefling (Bloodline of Zariel)", known) == "Tiefling"
    assert guess_parent("Half-Elf (Mark of Storm)", known) == "Half-Elf"
    assert guess_parent("Variant Human", known) == "Human"
    assert guess_parent("Sea Elf (Legacy: MToF)", known) == "Elf"
    assert guess_parent("Orc (Legacy: VGM)", known) == ""            # a version, not a subrace
    assert guess_parent("Dwarf (Legacy)", known) == ""
    assert guess_parent("Goliath", known) == ""
    assert guess_parent("Half-Elf", known) == ""                       # not "<something> Elf"
    assert guess_parent("Ibis-Headed Aven", known) == ""


def test_family_parent_children_and_versions():
    dwarf, old = L("Dwarf", ["Darkvision"]), L("Dwarf (Legacy)", ["Darkvision"], legacy=True)
    hill = L("Hill Dwarf", ["Darkvision", "Toughness"], parent="Dwarf", replaces=True, legacy=True)
    deep = L("Deep Kin", ["Stone Sense"], parent="Dwarf", custom=True)
    orphan = L("Lost One", parent="Nobody", custom=True)
    fam = Family([dwarf, old, hill, deep, orphan])
    assert fam.parent_of(hill) is dwarf
    assert fam.is_subrace(deep) and not fam.is_subrace(orphan) and not fam.is_subrace(dwarf)
    assert {l.name for l in fam.subraces(dwarf)} == {"Hill Dwarf", "Deep Kin"}
    assert {l.name for l in fam.subraces(old)} == {"Hill Dwarf", "Deep Kin"}   # every version of the entry
    assert fam.subraces(hill) == []
    assert [l.name for l in fam.top_level()] == ["Dwarf", "Dwarf (Legacy)", "Lost One"]
    assert fam.split("Hill Dwarf") == ("Dwarf", "Hill Dwarf")
    assert fam.split("Dwarf") == ("Dwarf", "")
    assert fam.split("Unknown") == ("Unknown", "")


def test_merged_traits():
    dwarf = L("Dwarf", ["Darkvision", "Resilience"], speed=30)
    deep = L("Deep Kin", ["Darkvision", "Stone Sense"], parent="Dwarf", speed=25, custom=True)
    full = L("Hill Dwarf", ["Toughness"], parent="Dwarf", replaces=True)
    fam = Family([dwarf, deep, full])
    merged = fam.merged(deep)
    assert [t.name for t in merged.traits] == ["Darkvision", "Resilience", "Stone Sense"]
    assert merged.traits[0] is deep.traits[0]                 # the subrace's version of a shared trait
    assert merged.speed == 25 and merged.name == "Deep Kin"
    assert fam.merged(full) is full                           # lists every trait already
    assert merge_traits(dwarf, deep).traits[1].name == "Resilience"


def test_grouped_puts_subraces_under_parent():
    dwarf, elf = L("Dwarf"), L("Elf")
    hill, high = L("Hill Dwarf", parent="Dwarf"), L("High Elf", parent="Elf")
    fam = Family([dwarf, elf, hill, high])
    out = fam.grouped([dwarf, elf, high, hill], keep_parents=[dwarf, elf])
    assert [(l.name, d) for l, d in out] == [("Dwarf", 0), ("Hill Dwarf", 1), ("Elf", 0), ("High Elf", 1)]
    # a matching subrace brings its lineage along
    out = fam.grouped([high], keep_parents=[dwarf, elf])
    assert [(l.name, d) for l, d in out] == [("Elf", 0), ("High Elf", 1)]


def test_database_migration_and_manager(tmp_path):
    """An older database: bundled 2014 subraces and the user's own named-like-a-subrace entries get a
    parent; characters keep their traits; the manager resolves a custom subrace onto its lineage."""
    import database
    import lineage as lineage_mod

    path = str(tmp_path / "spellbook.db")
    shutil.copy(os.environ["SPELLBOOK_TEST_SEED_DB"], path)
    con = sqlite3.connect(path)
    con.execute("INSERT INTO lineages (name, description, traits_json, source, is_official, is_custom) "
                "VALUES ('Elf (Moon Touched)', '', '[]', 'My Book', 0, 1)")
    con.commit()
    con.close()

    db = database.SpellDatabase(path)
    db.initialize()
    rows = {r["name"]: r for r in db.get_all_lineages()}
    assert rows["Hill Dwarf"]["parent"] == "Dwarf" and rows["Hill Dwarf"]["replaces_parent_traits"]
    assert rows["Tiefling (Bloodline of Zariel)"]["parent"] == "Tiefling"
    assert rows["Elf (Moon Touched)"]["parent"] == "Elf" and rows["Elf (Moon Touched)"]["replaces_parent_traits"]
    assert rows["Orc (Legacy: VGM)"]["parent"] == ""
    assert rows["Dwarf"]["parent"] == ""

    manager = lineage_mod.LineageManager()
    manager._db = db
    before = [t.name for t in manager.get_lineage("Hill Dwarf").traits]
    assert [t.name for t in manager.resolve("Hill Dwarf").traits] == before   # unchanged for characters
    manager.add_lineage(Lineage(name="Cave Dwarf", traits=[LineageTrait("Echo Sense", "x")], parent="Dwarf",
                                source="Homebrew Book", is_official=False, is_custom=True))
    resolved = manager.resolve("Cave Dwarf")
    names = [t.name for t in resolved.traits]
    assert "Echo Sense" in names and "Dwarven Resilience" in names
    assert "Cave Dwarf" in [l.name for l in manager.subraces_of("Dwarf")]
    assert "Cave Dwarf" not in manager.get_top_level_names()
    assert manager.get_lineage("Cave Dwarf").source == "Homebrew Book"
    assert manager.split_choice("Cave Dwarf") == ("Dwarf", "Cave Dwarf")


def test_lineage_dict_round_trip():
    lin = L("Cave Dwarf", ["A"], parent="Dwarf", replaces=True, custom=True)
    again = Lineage.from_dict(lin.to_dict())
    assert again.parent == "Dwarf" and again.replaces_parent_traits
    assert Lineage.from_dict({"name": "Old"}).parent == ""


def test_transfer_takes_the_parent_along():
    import transfer
    refs = list(transfer._record_refs("lineages", {"name": "Cave Dwarf", "parent": "Stone Folk"}))
    assert ("lineages", "Stone Folk") in refs


def test_subrace_spell_grants_use_parent_table():
    """A subrace that adds to its lineage's traits also gets the lineage's species spells."""
    import spell_grants

    elf = L("Elf", ["Elven Lineage"])
    kin = L("Moon Elf", ["Moonlit"], parent="Elf", custom=True)
    fam = Family([elf, kin])
    manager = SimpleNamespace(resolve=lambda n: fam.merged(fam.find(n)), get_lineage=fam.find,
                              parent_of=fam.parent_of)
    character = SimpleNamespace(lineage="Moon Elf", classes=[SimpleNamespace(level=3)], grant_options={})
    report = spell_grants.Report()
    spell_grants._lineage_report(character, report, manager, lambda name: None)
    assert any(o.key == "lineage:Moon Elf" for o in report.options)
