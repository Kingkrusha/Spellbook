"""The character sheet's Subrace drop-down and the Lineages page grouping (subraces.py)."""

import time

import pytest

from character import CharacterSpellList, ClassLevel
from character_manager import CharacterManager


def pump(root, seconds=0.2):
    end = time.time() + seconds
    while time.time() < end:
        root.update()
        time.sleep(0.01)


@pytest.fixture
def sheet_view(tk_root):
    import customtkinter as ctk
    from spell_manager import SpellManager
    from ui.character_sheet_view import CharacterSheetView, get_sheet_manager
    tk_root.geometry("1500x1000")
    frame = ctk.CTkFrame(tk_root)
    frame.pack(fill="both", expand=True)
    manager = CharacterManager()
    name = f"Subrace {int(time.time() * 1000) % 100000}"
    manager.add_character(CharacterSpellList(name=name, lineage="Hill Dwarf",
                                             classes=[ClassLevel.from_dict({"class": "Fighter", "level": 3})]))
    sm = SpellManager()
    sm.load_spells()
    view = CharacterSheetView(frame, manager, spell_manager=sm)
    view.pack(fill="both", expand=True)
    pump(tk_root, 0.2)
    view.select_character(name)
    pump(tk_root, 0.4)
    yield view
    try:
        get_sheet_manager().delete_sheet(name)
    except Exception:
        pass
    manager.delete_character(name)
    frame.destroy()
    tk_root.update()


def test_sheet_shows_subrace_dropdown(sheet_view, tk_root):
    view = sheet_view
    # an existing character with a 2014 subrace opens as Dwarf + Hill Dwarf
    assert view.lineage_var.get() == "Dwarf"
    assert view.subrace_var.get() == "Hill Dwarf"
    assert view.subrace_frame.winfo_manager()
    assert "Mountain Dwarf" in view.subrace_combo.cget("values")
    assert "Hill Dwarf" not in view.lineage_combo.cget("values")      # subraces aren't lineages of their own

    view._on_subrace_change("Mountain Dwarf")
    assert view.current_character.lineage == "Mountain Dwarf"
    traits = [t.name for t in view._get_lineage_traits()]
    assert "Dwarven Armor Training" in traits

    view._on_subrace_change("(None)")
    assert view.current_character.lineage == "Dwarf"

    view.lineage_var.set("Goliath")
    view._on_lineage_change("Goliath")
    assert view.current_character.lineage == "Goliath"
    assert not view.subrace_frame.winfo_manager()                     # Goliath has no subraces

    view.lineage_var.set("Elf")
    view._on_lineage_change("Elf")
    pump(tk_root, 0.05)
    assert view.subrace_frame.winfo_manager()
    assert view.subrace_var.get() == "(None)"


def test_lineages_page_groups_subraces(tk_root):
    import customtkinter as ctk
    from ui.lineages_view import LineagesView
    frame = ctk.CTkFrame(tk_root)
    frame.pack(fill="both", expand=True)
    try:
        view = LineagesView(frame)
        view.pack(fill="both", expand=True)
        pump(tk_root, 0.2)
        view.search_var.set("dwarf")
        view._on_filter_changed(immediate=True)
        pump(tk_root, 0.1)
        listed = [l.name for l in view._filtered_lineages]
        assert listed[0] == "Dwarf" and "Hill Dwarf" in listed[1:]     # subraces right under their lineage
        panel = view.list_panel
        assert panel.row_text(view._filtered_lineages[1]).strip().startswith("↳")
        assert not panel.row_text(view._filtered_lineages[0]).startswith(" ")
        view.search_var.set("hill")
        view._on_filter_changed(immediate=True)
        pump(tk_root, 0.1)
        assert [l.name for l in view._filtered_lineages] == ["Hill Dwarf"]   # its lineage didn't match
        assert not panel.row_text(view._filtered_lineages[0]).startswith(" ")
        view.search_var.set("")
        view._on_filter_changed(immediate=True)
        pump(tk_root, 0.1)
        view.list_panel.select_lineage("Dwarf")
        pump(tk_root, 0.1)
        assert "Hill Dwarf" in view.detail_panel.family_label.cget("text")
        view.list_panel.select_lineage("Hill Dwarf")
        pump(tk_root, 0.1)
        assert view.detail_panel.family_label.cget("text").startswith("A subrace of Dwarf")
    finally:
        frame.destroy()
        tk_root.update()


def test_builder_species_step_offers_subraces(tk_root):
    from ui.character_builder_view import CharacterBuilderView, NONE
    errors = []
    tk_root.report_callback_exception = lambda *exc: errors.append(exc)
    builder = CharacterBuilderView(tk_root, CharacterManager())
    builder.pack(fill="both", expand=True)
    try:
        d = builder.draft
        d.name, d.level, d.class_name, d.lineage = "Sub", 1, "Fighter", "Hill Dwarf"
        assert "Hill Dwarf" not in [x.name for x in builder.src.lineages()]
        assert "Hill Dwarf" in builder.src.subraces("Dwarf")
        builder.show_step("lineage")
        tk_root.update()
        assert builder._species_base == "Dwarf"
        assert d.lineage == "Hill Dwarf"                          # the subrace choice is kept
        assert builder.src.lineage("Hill Dwarf") is not None
        assert not errors, errors
    finally:
        builder.destroy()
