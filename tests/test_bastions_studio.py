"""Bastion facilities in the Homebrew Studio, as [[bastion:...]] links, and the page's Duplicate button."""

import os
import time

import pytest

import studio_store as SS
from bastion import Bastion, get_bastion_manager
from studio_service import StudioService, units_for


def pump(root, n=12):
    for _ in range(n):
        time.sleep(0.02)
        root.update()


@pytest.fixture
def store(tmp_path):
    return SS.StudioStore(str(tmp_path / "studio.json"))


@pytest.fixture(scope="module")
def service():
    svc = StudioService(None, SS.StudioStore(os.path.join(os.environ["SPELLBOOK_DATA_DIR"], "studio-bastions.json")))
    svc.ensure_index(wait=True)
    return svc


def test_the_studio_writes_bastion_facilities():
    import homebrew_index as HI
    from ui.studio_view import KIND_ORDER
    assert "bastions" in SS.KINDS and "bastions" in SS.KIND_ICONS and "bastions" in KIND_ORDER
    assert HI.KIND_FAMILY["bastions"] == "bastions" and HI.FAMILY_LINK["bastions"] == "bastion"
    obj = SS.record_to_object("bastions", {"name": "Test Den", "level": 9, "order": "Recruit"})
    assert isinstance(obj, Bastion) and (obj.level, obj.order) == (9, "Recruit")
    assert SS.object_to_record("bastions", obj)["name"] == "Test Den"
    assert [u.title for u in units_for("bastions", Bastion("Den", description="Hirelings train hounds here."))] \
        == ["Den"]


def test_publishing_a_facility_draft(store, service):
    mgr = get_bastion_manager()
    record = Bastion("Studio Test Kennel", level=5, space="Roomy", hirelings="1", order="Recruit",
                     source="Studio test", description="Hounds.", is_official=False, is_custom=True).to_dict()
    d = store.new("bastions", "Studio Test Kennel", record)
    try:
        assert SS.clash(d) == ("", "")
        report = SS.publish(d, link_mentions=False)
        assert report.imported == 1
        item = mgr.get_item("Studio Test Kennel")
        assert item is not None and item.is_custom and item.order == "Recruit"
        assert SS.clash(d) == ("custom", "Studio Test Kennel")
    finally:
        mgr.delete_item("Studio Test Kennel")


def test_official_facilities_are_never_replaced(store):
    d = store.new("bastions", "Library", {"name": "Library", "description": "Mine now."})
    assert SS.clash(d)[0] == "official"
    assert SS.publish(d, link_mentions=False).imported == 0
    assert "Mine now." not in get_bastion_manager().get_item("Library").description


def test_the_studio_compares_with_and_finds_facilities(service):
    hits = service.search("Arcane Study")
    assert any(h.category == "bastion" and h.name == "Arcane Study" for h in hits)
    entries = [e for e in service.index.entries if e.family == "bastions"]
    assert len(entries) >= 64 and all(e.category == "bastion" for e in entries)
    library = get_bastion_manager().get_item("Library")
    found = service.analyze("bastions", Bastion("My Reading Room", description=library.description),
                            {"name": "My Reading Room"})
    assert any(m.entry.owner == "Library" for m in found.matches)


def test_bastion_links_resolve_and_are_not_suggested_by_default():
    from object_links import LINK_CATEGORIES, find_target, get_link_targets, parse_link_markup
    from settings import AppSettings
    assert "bastion" in LINK_CATEGORIES
    assert parse_link_markup("bastion:Armory")[:2] == ("bastion", "Armory")
    target = find_target("bastion", "armory")
    assert target is not None and target.get_object().name == "Armory"
    assert AppSettings().link_suggest_bastions is False
    import content_io
    assert content_io.dangling_links({"description": "See [[bastion:Armory]]."}) == []
    assert content_io.dangling_links({"description": "See [[bastion:Nope Hall]]."}) == [("bastion", "Nope Hall")]
    assert any(t.category == "bastion" for t in get_link_targets(enabled_only=False))


def test_a_facility_link_pop_up_shows_its_details(tk_root):
    from object_links import find_target
    from ui.object_link_widgets import LinkDetailView
    view = LinkDetailView(tk_root, find_target("bastion", "Armory"), wrap=400)
    view.pack()
    pump(tk_root, 3)
    texts = []

    def walk(w):
        try:
            texts.append(str(w.cget("text")))
        except Exception:
            pass
        for c in w.winfo_children():
            walk(c)
    walk(view)
    assert any("Level 5" in t and "Hirelings" in t for t in texts)
    view.destroy()


def test_the_editor_works_inside_the_studio(tk_root):
    from ui import ctk_patches
    ctk_patches.install()
    from ui.bastions_view import BastionEditorPanel
    panel = BastionEditorPanel(tk_root, "Bastion facility", item=get_bastion_manager().get_item("Library"))
    try:
        result = panel.build_result(strict=True)          # the Studio warns about the clash itself
        assert result.name == "Library" and result.is_custom
    finally:
        panel.destroy()


def test_duplicate_starts_a_facility_of_your_own(tk_root, monkeypatch):
    import ui.bastions_view as bv
    view = bv.BastionsView(tk_root, on_back=lambda: None)
    view.pack(fill="both", expand=True)
    pump(tk_root)
    seen = {}

    class FakeDialog:
        def __init__(self, parent, title, item=None, prefill=None):
            seen["prefill"] = prefill
            self.result = prefill
    monkeypatch.setattr(bv, "BastionEditorDialog", FakeDialog)
    monkeypatch.setattr(view, "wait_window", lambda w: None)
    try:
        assert view.duplicate_btn.cget("state") == "disabled"
        view.list_panel.select_item("Armory")
        view._on_item_selected(get_bastion_manager().get_item("Armory"))
        assert view.duplicate_btn.cget("state") == "normal"
        view._on_duplicate_item()
        pump(tk_root, 4)
        copy = get_bastion_manager().get_item("Armory (Copy)")
        assert copy is not None and copy.is_custom and not copy.is_official
        assert copy.description == get_bastion_manager().get_item("Armory").description
    finally:
        get_bastion_manager().delete_item("Armory (Copy)")
        view.destroy()
