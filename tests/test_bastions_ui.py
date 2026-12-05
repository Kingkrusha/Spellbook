"""The Bastions collection page, driven through its widgets."""

import time

import pytest

from bastion import Bastion, get_bastion_manager


def pump(root, n=12):
    for _ in range(n):
        time.sleep(0.02)
        root.update()


@pytest.fixture
def view(tk_root):
    from ui.bastions_view import BastionsView
    v = BastionsView(tk_root, on_back=lambda: None)
    v.pack(fill="both", expand=True)
    pump(tk_root)
    v._apply_filters()
    yield v
    v.destroy()


def shown(v):
    return [i.name for i in v.list_panel._items]


def refilter(v, root):
    v._apply_filters()
    v.folding.refresh()
    pump(root, 3)


def test_the_page_lists_every_facility_by_level(view):
    names = shown(view)
    assert len(names) == 64
    levels = [get_bastion_manager().get_item(n).level for n in names]
    assert levels == sorted(levels)                      # the page starts sorted by Level
    assert view.list_panel.count_label.cget("text") == "64 facilities"


def test_the_filters_narrow_by_order_level_space_hirelings_and_prerequisite(view, tk_root):
    m = get_bastion_manager()
    view.order_var.set("Craft")
    refilter(view, tk_root)
    assert shown(view) and all(m.get_item(n).order == "Craft" for n in shown(view))
    view._clear_filters()
    refilter(view, tk_root)

    view.level_var.set("Level 9")
    refilter(view, tk_root)
    assert shown(view) and all(m.get_item(n).level == 9 for n in shown(view))
    view.level_or_lower_var.set(True)
    refilter(view, tk_root)
    assert {m.get_item(n).level for n in shown(view)} == {5, 9}

    view._clear_filters()
    view.space_var.set("Cramped")
    view.hirelings_var.set("1")
    refilter(view, tk_root)
    assert "Meditation Chamber" in shown(view)
    assert all(m.get_item(n).space == "Cramped" and m.get_item(n).hireling_number == 1 for n in shown(view))

    view._clear_filters()
    view.hirelings_var.set("2")
    refilter(view, tk_root)
    assert "War Room" in shown(view)                     # "2+" counts as 2

    view._clear_filters()
    view.prereq_var.set("None needed")
    refilter(view, tk_root)
    assert "Library" in shown(view) and "Arcane Study" not in shown(view)
    view.prereq_var.set("Has a prerequisite")
    refilter(view, tk_root)
    assert "Arcane Study" in shown(view) and "Library" not in shown(view)

    view._clear_filters()
    refilter(view, tk_root)
    assert len(shown(view)) == 64


def test_the_filter_panel_folds_and_marks_itself_when_used(view, tk_root):
    folding = view.folding
    assert not folding.expanded
    view.space_var.set("Vast")
    refilter(view, tk_root)
    assert folding.is_set
    view._clear_filters()
    refilter(view, tk_root)
    assert not folding.is_set


def test_searching_looks_at_the_text_unless_titles_only(view, tk_root):
    view.search_var.set("legend lore")
    refilter(view, tk_root)
    assert {"Archive", "Museum"} <= set(shown(view))
    view.titles_var.set(True)
    refilter(view, tk_root)
    assert shown(view) == []
    view._clear_filters()
    refilter(view, tk_root)


def test_picking_a_facility_shows_its_details(view, tk_root):
    assert view.select_item("War Room")
    pump(tk_root, 4)
    d = view.detail_panel
    assert d.name_label.cget("text") == "War Room"
    assert d.level_badge.cget("text") == "Level 17 Bastion Facility"
    assert d._stat_values["Space"].cget("text") == "Vast (up to 36 squares)"
    assert d._stat_values["Hirelings"].cget("text") == "2+"
    assert d._stat_values["Order"].cget("text") == "Recruit"
    assert view.edit_btn.cget("state") == "disabled"     # official: not editable


def test_selecting_a_hidden_facility_clears_the_filters(view, tk_root):
    view.order_var.set("Trade")
    refilter(view, tk_root)
    assert "Library" not in shown(view)
    assert view.select_item("Library")
    assert view.order_var.get() == "All Orders"


def test_view_rules_opens_the_bastions_rules_page(view, monkeypatch):
    import ui.object_link_widgets as olw
    opened = []
    monkeypatch.setattr(olw, "_rule_opener", opened.append)
    assert view.list_panel.rules_btn.cget("text") == "📖 View Rules"
    view.list_panel.rules_btn.invoke()
    assert opened == ["Bastions"]


def test_adding_editing_and_deleting_a_facility_of_your_own(view, tk_root, monkeypatch):
    import ui.bastions_view as bv
    from tkinter import messagebox
    made = Bastion("Test Hall", level=9, space="Vast", hirelings="2", order="Empower", source="Homebrew",
                   description="A hall.", is_official=False, is_custom=True)

    class FakeDialog:
        def __init__(self, *a, **k):
            self.result = made
    monkeypatch.setattr(bv, "BastionEditorDialog", FakeDialog)
    monkeypatch.setattr(view, "wait_window", lambda w: None)
    try:
        view._on_add_item()
        pump(tk_root, 4)
        assert "Test Hall" in shown(view)
        assert view.list_panel.get_selected_item().name == "Test Hall"
        assert view.edit_btn.cget("state") == "normal"

        made = Bastion("Test Hall", level=13, space="Vast", hirelings="2", order="Empower", source="Homebrew",
                       is_official=False, is_custom=True)
        FakeDialog.__init__ = lambda self, *a, **k: setattr(self, "result", made)
        view._on_edit_item()
        assert get_bastion_manager().get_item("Test Hall").level == 13

        monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: True)
        view._on_delete_item()
        pump(tk_root, 4)
        assert "Test Hall" not in shown(view)
    finally:
        get_bastion_manager().delete_item("Test Hall")


def test_the_editor_checks_what_it_is_given(tk_root):
    from ui import ctk_patches
    ctk_patches.install()
    from ui.bastions_view import BastionEditorDialog
    dialog = BastionEditorDialog(tk_root, "Add Bastion Facility")
    try:
        with pytest.raises(ValueError):
            dialog.build_result()                            # no name
        dialog.name_entry.insert(0, "Library")
        with pytest.raises(ValueError, match="already"):
            dialog.build_result()
        dialog.name_entry.delete(0, "end")
        dialog.name_entry.insert(0, "Test Kennel")
        dialog.hirelings_entry.insert(0, "lots")
        with pytest.raises(ValueError, match="Hirelings"):
            dialog.build_result()
        dialog.hirelings_entry.delete(0, "end")
        dialog.hirelings_entry.insert(0, "2")
        dialog.level_var.set("9")
        dialog.order_var.set("recruit")
        result = dialog.build_result()
        assert (result.name, result.level, result.hirelings, result.order, result.prerequisite) == \
            ("Test Kennel", 9, "2", "Recruit", "None")
        assert result.is_custom and not result.is_official
    finally:
        dialog.result = "done"                           # (no "discard changes?" question)
        dialog.destroy()


def test_the_collections_hub_and_main_window_know_the_page():
    from ui.collections_view import CollectionsView
    from ui.main_window import COLLECTION_KEYS, MainWindow
    assert "bastions" in COLLECTION_KEYS
    assert any(key == "bastions" for _t, key, _d in CollectionsView.BUILTIN_CARDS)
    assert MainWindow._sub_view_class("bastions").__name__ == "BastionsView"
    assert MainWindow.SUB_VIEW_SELECTORS["bastions"] == "select_item"
