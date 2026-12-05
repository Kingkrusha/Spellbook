"""Bastion special facilities: the bundled data, the database, sorting, search, import/export and the rules page."""

import json
import os

import pytest

import bastion as B

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def bundled():
    with open(os.path.join(ROOT, "bastions.json"), encoding="utf-8") as f:
        return [B.Bastion.from_dict(d) for d in json.load(f)["bastions"]]


@pytest.fixture(scope="module")
def manager():
    return B.get_bastion_manager()


# --------------------------------------------------------------------------- the bundled data

def test_every_special_facility_is_bundled(bundled):
    assert len(bundled) == 64
    names = [b.name for b in bundled]
    assert len({n.lower() for n in names}) == 64
    for must in ("Arcane Study", "War Room", "Teleportation Circle", "Harper Hideout", "Construct Forge",
                 "Séance Parlor", "Planar Gateway"):
        assert must in names


def test_each_facility_has_its_level_space_hirelings_and_order(bundled):
    for b in bundled:
        assert b.level in B.LEVELS, b.name
        assert b.space in B.SPACES, b.name
        assert b.order in B.ORDERS, b.name
        assert b.hireling_number in (1, 2, 3, 4), b.name
        assert b.prerequisite and b.description.strip() and b.source, b.name
        assert b.is_official and not b.is_custom
    by = {b.name: b for b in bundled}
    assert (by["War Room"].level, by["War Room"].hirelings, by["War Room"].order) == (17, "2+", "Recruit")
    assert by["Meditation Chamber"].space == "Cramped"
    assert by["Arcane Study"].prerequisite.startswith("Ability to use an Arcane Focus")
    assert by["Library"].prerequisite == "None" and not by["Library"].has_prerequisite


def test_the_sources_are_the_books_they_come_from(bundled):
    from collections import Counter
    counts = Counter(b.source for b in bundled)
    assert counts == {"Dungeon Master's Guide": 29, "Forgotten Realms - Heroes of Faerun": 8,
                      "Eberron - Forge of the Artificer": 10, "Ravenloft - The Horrors Within": 8,
                      "Arcana Unleashed": 9}


def test_descriptions_keep_their_tables_and_lists(bundled):
    by = {b.name: b for b in bundled}
    assert "| Garden Type | Description | Harvest |" in by["Garden"].description
    assert "• Carpenter's Tools\n• Cobbler's Tools" in by["Workshop"].description
    assert "**Craft: Arcane Focus.**" in by["Arcane Study"].description


def test_hireling_count_and_space_rank():
    assert B.hireling_count("2+ (see below)") == 2
    assert B.hireling_count("") is None and B.hireling_count(3) == 3
    assert [B.space_rank(s) for s in ("Cramped", "roomy", "Vast", "Huge")] == [0, 1, 2, None]


def test_from_dict_fills_in_what_is_missing():
    b = B.Bastion.from_dict({"name": " Brewery ", "level": "nine"})
    assert (b.name, b.level, b.space, b.hirelings, b.order, b.prerequisite) == \
        ("Brewery", 5, "Roomy", "1", "Craft", "None")
    assert B.Bastion.from_dict(b.to_dict()) == b


# --------------------------------------------------------------------------- the database

def test_the_database_has_the_bundled_facilities(manager):
    names = [b.name for b in manager.items]
    assert len(names) == 64
    assert names == sorted(names, key=str.lower)
    war = manager.get_item("war room")
    assert war is not None and war.level == 17 and war.hirelings == "2+"
    assert manager.get_all_orders() == list(B.ORDERS)
    assert manager.get_all_spaces() == list(B.SPACES)
    assert manager.get_all_levels() == [5, 9, 13, 17]
    assert manager.get_all_hireling_counts() == [1, 2, 3, 4]


def test_an_upgraded_database_gets_the_facilities_and_the_rules_page(tmp_path):
    import shutil
    from database import SpellDatabase
    from rules import RulesManager
    path = tmp_path / "old.db"
    shutil.copy(os.environ["SPELLBOOK_TEST_SEED_DB"], path)
    db = SpellDatabase(str(path))
    db.initialize()
    m = B.BastionManager()
    m._db = db
    assert len(m.items) == 64
    r = RulesManager()
    r._db = db
    page = r.get_page("Bastions")
    assert page is not None and page.category == "Bastions"
    titles = [s.title for s in page.sections if s.level]
    for must in ("Bastion Turns", "Basic Facilities", "Orders", "Bastion Events", "Bastion Hauntings",
                 "Fall of a Bastion"):
        assert must in titles
    with db.get_connection() as conn:
        assert conn.execute("SELECT version FROM schema_version").fetchone()[0] == SpellDatabase.SCHEMA_VERSION


def test_homebrew_facilities_are_added_edited_and_deleted(manager):
    mine = B.Bastion("Test Brewery", level=9, space="Vast", hirelings="3", order="Trade", source="Homebrew",
                     description="Makes ale.", is_official=False, is_custom=True)
    try:
        assert manager.add_item(mine)
        got = manager.get_item("test brewery")
        assert got.is_custom and got.space == "Vast" and got.hireling_number == 3
        got.order = "Harvest"
        assert manager.update_item("Test Brewery", got)
        assert manager.get_item("Test Brewery").order == "Harvest"
        assert manager.get_unofficial_items() == [manager.get_item("Test Brewery")]
    finally:
        assert manager.delete_item("Test Brewery")
    assert manager.get_item("Test Brewery") is None
    assert not manager.delete_item("Library")            # official facilities stay


# --------------------------------------------------------------------------- sorting, search, export

def test_sorting_by_level_space_and_hirelings(manager):
    import collection_sort as cs
    fields = cs.sorts_for("bastions")
    labels = [f.label for f in fields]
    assert labels[:6] == ["Name", "Level", "Space", "Hirelings", "Order", "Source"]
    assert cs.default_for("bastions") == "Level"
    by_level = cs.sort_entries(manager.items, cs.find(fields, "Level"))
    assert [b.level for b in by_level] == sorted(b.level for b in manager.items)
    by_space = cs.sort_entries(manager.items, cs.find(fields, "Space"), descending=True)
    assert by_space[0].space == "Vast" and by_space[-1].space == "Cramped"
    by_hire = cs.sort_entries(manager.items, cs.find(fields, "Hirelings"), descending=True)
    assert by_hire[0].hireling_number == 4


def test_the_global_search_finds_facilities_by_their_text(manager):
    hits = manager.db.global_search("Legend Lore", limit=200)
    names = {h["name"] for h in hits if h["section"] == "Bastions"}
    assert {"Archive", "Museum", "Cult of the Dragon Archive"} <= names
    assert any(h["section"] == "Bastions" and h["name"] == "Smithy" for h in manager.db.global_search("smithy"))


def test_homebrew_facilities_travel_in_content_files(manager, tmp_path):
    import content_io
    mine = B.Bastion("Test Observatory Two", level=13, order="Empower", source="Homebrew",
                     is_official=False, is_custom=True)
    manager.add_item(mine)
    try:
        path = tmp_path / "out.json"
        data, counts = content_io.export_bundle(None, kinds=["bastions"])
        assert [r["name"] for r in data["bastions"]] == ["Test Observatory Two"]
        manager.delete_item("Test Observatory Two")
        path.write_text(json.dumps({"bastions": data["bastions"] + [{"name": "Library", "level": 5}]}),
                        encoding="utf-8")
        report = content_io.import_file(str(path), kinds=["bastions"], link_mentions=False)
        assert report.added["bastions"] == 1
        assert ("bastions", "Library", "official") in report.skipped
        assert manager.get_item("Test Observatory Two").is_custom
    finally:
        manager.delete_item("Test Observatory Two")


def test_a_facility_prints_as_a_pdf_block(manager):
    import pdf_export
    block = pdf_export.block_for(manager.get_item("Gaming Hall"))
    assert block.subtitle == "Level 9 Bastion Facility"
    assert ("Space", "Vast") in block.stats and ("Order", "Trade") in block.stats
    assert "| 1d100 | Winnings |" in block.body
