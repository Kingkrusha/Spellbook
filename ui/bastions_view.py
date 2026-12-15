"""
The Bastions page: the special facilities a character can build in their Bastion (bastion.py), filtered by the
level they need, their space, their hirelings and the order they take, with a "View Rules" button at the top of the
list that opens the Bastions rules page (rules.json) in a tab beside this one.

Laid out like the other collection pages: back, search and the Order filter in the top bar, the rest in the
"▼ Filters" panel (ui/folding_filters.py), a Sort drop-down (collection_sort.bastion_sorts), "Your fields"
(custom_collections.py), and the Select bar's Set Source and Export PDF.
"""

from tkinter import messagebox
from typing import List, Optional

import customtkinter as ctk

from bastion import (Bastion, DEFAULT_ORDER, DEFAULT_SPACE, LEVELS, NO_PREREQUISITE, ORDERS, RULES_PAGE,
                     SPACE_SQUARES, SPACES, get_bastion_manager)
from settings import get_settings_manager
from theme import get_theme_manager
from typography import ui_font
from ui.bulk_actions import BulkActionsMixin
from ui.collection_page import CollectionPageMixin
from ui.editor_host import DialogWindow, EditorBody, EmbeddedWindow
from ui.extra_fields import show_extra_fields
from ui.filter_widgets import SourceFilterMode
from ui.item_view_base import ItemDetailBase
from ui.label_text import LabeledLabel
from ui.tooltip import HoverTooltip
from ui.virtual_list import VirtualListPanel
from ui.window_utils import center_on_parent

ANY_ORDER = "All Orders"
ANY_LEVEL = "Any Level"
ANY_SPACE = "Any Space"
ANY_HIRELINGS = "Any"
ANY_PREREQ = "Any"
NO_PREREQ = "None needed"
HAS_PREREQ = "Has a prerequisite"

# What each order does, in a word or two (the tooltip on the detail pane's Order line)
ORDER_HINTS = {
    "Craft": "Hirelings make an item that can be made in this facility.",
    "Empower": "The facility gives you or someone else a temporary benefit.",
    "Harvest": "Hirelings gather a resource the facility produces.",
    "Recruit": "Hirelings bring creatures to the Bastion, such as Bastion Defenders.",
    "Research": "Hirelings gather information.",
    "Trade": "Hirelings buy and sell goods or services of this facility.",
}


def level_label(level: int) -> str:
    return f"Level {level}"


class BastionListPanel(VirtualListPanel):
    """The list of facilities, with the "View Rules" button at its top."""

    TITLE = "Bastions"
    NOUN = "facility"

    def _count_text(self, n: int) -> str:
        return f"{n} {'facility' if n == 1 else 'facilities'}"

    def row_text(self, item: Bastion) -> str:
        name = f"* {item.name}" if item.is_custom else item.name
        return f"{name}  (Level {item.level})"

    def get_selected_item(self) -> Optional[Bastion]:
        return self.get_selected()

    def select_item(self, name: str) -> bool:
        return self.select_by_name(name)

    def add_rules_button(self, command):
        """The "📖 View Rules" button: a full-width bar at the top of the list, under its title."""
        theme = get_theme_manager()
        self.rules_btn = ctk.CTkButton(
            self, text="📖 View Rules", height=32,
            fg_color=theme.get_current_color('button_normal'),
            hover_color=theme.get_current_color('button_hover'),
            text_color=theme.get_current_color('text_primary'),
            command=command)
        self.rules_btn.pack(fill="x", padx=10, pady=(0, 8), before=self._body)
        HoverTooltip(self.rules_btn, "Open the Bastion rules: turns, orders, basic facilities, events and more.")
        return self.rules_btn


class BastionDetailPanel(ItemDetailBase):
    """The selected facility: its level, prerequisite, space, hirelings and order, then its description."""

    IMAGE_KIND = "bastions"

    def _create_widgets(self):
        self._add_scroll_and_name()
        self.level_badge = ctk.CTkLabel(
            self.scroll_frame, text="", font=ui_font("small"),
            fg_color=self.theme.get_current_color('accent_primary'),
            text_color=self.theme.get_current_color('text_primary'),
            corner_radius=5, padx=8, pady=2)
        self.stats_frame = ctk.CTkFrame(self.scroll_frame, corner_radius=8,
                                        fg_color=self.theme.get_current_color('bg_secondary'))
        self._stat_values = {}
        for row, label in enumerate(("Prerequisite", "Space", "Hirelings", "Order")):
            ctk.CTkLabel(self.stats_frame, text=f"{label}:", font=ui_font("body", bold=True),
                         anchor="w").grid(row=row, column=0, sticky="nw", padx=(10, 8), pady=(6 if row == 0 else 1, 1))
            value = LabeledLabel(self.stats_frame, text="", font=ui_font("body"), anchor="w", justify="left",
                                 wraplength=380)
            value.grid(row=row, column=1, sticky="w", padx=(0, 10), pady=(6 if row == 0 else 1, 1))
            self._stat_values[label] = value
        self.stats_frame.grid_columnconfigure(1, weight=1)
        ctk.CTkFrame(self.stats_frame, height=5, fg_color="transparent").grid(row=4, column=0)
        self._order_tip = HoverTooltip(self._stat_values["Order"], "")
        self._add_source_label()
        self._add_properties_and_description()

    def _update_colors(self):
        self.level_badge.configure(fg_color=self.theme.get_current_color('accent_primary'),
                                   text_color=self.theme.get_current_color('text_primary'))
        self.stats_frame.configure(fg_color=self.theme.get_current_color('bg_secondary'))

    def show_item(self, item: Optional[Bastion]):
        self._show_item_details(item)
        show_extra_fields(self, "bastions", item.name if item else None)

    def _show_item_details(self, item: Optional[Bastion]):
        self._current_item = item
        for w in (self.level_badge, self.stats_frame, self.desc_frame, self.source_label):
            w.pack_forget()
        self._clear_description()
        if item is None:
            self.name_label.configure(text="Select a facility")
            self._show_picture(None)
            return

        self.name_label.configure(text=f"* {item.name}" if item.is_custom else item.name)
        self._show_picture(item.name)
        self.level_badge.configure(text=f"Level {item.level} Bastion Facility")
        self.level_badge.pack(anchor="w", pady=(0, 8))

        squares = SPACE_SQUARES.get(item.space)
        space = f"{item.space} (up to {squares} squares)" if squares else item.space
        self._stat_values["Prerequisite"].configure(text=item.prerequisite or NO_PREREQUISITE)
        self._stat_values["Space"].configure(text=space)
        self._stat_values["Hirelings"].configure(text=item.hirelings)
        self._stat_values["Order"].configure(text=item.order)
        self._order_tip.update_text(ORDER_HINTS.get(item.order, ""))
        self.stats_frame.pack(fill="x", anchor="w", pady=(0, 6))

        self._render_description(item.description)
        self._show_source_footer(item)


class BastionEditorBody(EditorBody):
    """The form for a facility of your own."""

    def __init__(self, parent, title: str, item: Optional[Bastion] = None, prefill: Optional[Bastion] = None):
        super().__init__(parent)
        self.title(title)
        self.geometry("620x760")
        self.minsize(520, 560)
        self.transient(parent)
        self.grab_set()
        self.theme = get_theme_manager()
        self.manager = get_bastion_manager()
        self.result = None
        self._editing = item
        self._create_widgets()
        if item is not None or prefill is not None:      # prefill: a copy to start from (Duplicate)
            self._populate(item or prefill)
        center_on_parent(self, parent)

    def _create_widgets(self):
        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=20, pady=20)

        self.name_entry = self._add_entry_field(scroll, "Name *", pady=(0, 10))

        row = ctk.CTkFrame(scroll, fg_color="transparent")
        row.pack(fill="x", pady=(0, 10))

        def column(text):
            col = ctk.CTkFrame(row, fg_color="transparent")
            col.pack(side="left", padx=(0, 15))
            self._field_label(col, text)
            return col

        self.level_var = ctk.StringVar(value=str(LEVELS[0]))
        ctk.CTkComboBox(column("Level"), width=80, values=[str(l) for l in LEVELS],
                        variable=self.level_var).pack()
        self.space_var = ctk.StringVar(value=DEFAULT_SPACE)
        ctk.CTkComboBox(column("Space"), width=110, values=list(SPACES), variable=self.space_var).pack()
        self.hirelings_entry = ctk.CTkEntry(column("Hirelings"), width=70)
        self.hirelings_entry.pack()
        self.order_var = ctk.StringVar(value=DEFAULT_ORDER)
        ctk.CTkComboBox(column("Order"), width=120, values=list(ORDERS), variable=self.order_var).pack()

        self.prereq_entry = self._add_entry_field(scroll, "Prerequisite", placeholder="None", pady=(0, 10))
        self.source_entry = self._add_entry_field(scroll, "Source", placeholder="e.g., Homebrew", pady=(0, 10))
        self._add_description_editor(scroll, height=260)
        self._add_save_buttons(scroll)

    def _populate(self, item: Bastion):
        self.name_entry.insert(0, item.name)
        self.level_var.set(str(item.level))
        self.space_var.set(item.space)
        self.hirelings_entry.insert(0, item.hirelings)
        self.order_var.set(item.order)
        if item.prerequisite and item.prerequisite != NO_PREREQUISITE:
            self.prereq_entry.insert(0, item.prerequisite)
        if item.source:
            self.source_entry.insert(0, item.source)
        self.desc_text.insert("1.0", item.description)

    def build_result(self, strict: bool = True) -> Bastion:
        name = self.name_entry.get().strip()
        if not name and strict:
            raise ValueError("Name is required.")
        try:
            level = int(self.level_var.get().strip())
            if not 1 <= level <= 20:
                raise ValueError
        except ValueError:
            if strict:
                raise ValueError("Level must be a whole number from 1 to 20.")
            level = LEVELS[0]
        hirelings = self.hirelings_entry.get().strip() or "1"
        if strict and not hirelings[:1].isdigit():
            raise ValueError("Hirelings must start with a number, such as 1 or 2+.")
        if strict and not self.EMBEDDED:              # the Studio warns about a name clash itself
            clash = self.manager.get_item(name)
            if clash is not None and (self._editing is None or name.lower() != self._editing.name.lower()):
                raise ValueError(f"There is already a facility called '{clash.name}'.")
        return Bastion(
            name=name,
            level=level,
            prerequisite=self.prereq_entry.get().strip() or NO_PREREQUISITE,
            space=self.space_var.get().strip().title() or DEFAULT_SPACE,
            hirelings=hirelings,
            order=self.order_var.get().strip().title() or DEFAULT_ORDER,
            source=self.source_entry.get().strip(),
            description=self.desc_text.get("1.0", "end-1c").strip(),
            is_official=False,
            is_custom=True,
        )


class BastionEditorDialog(BastionEditorBody, DialogWindow):
    """The facility form as a dialog."""


class BastionEditorPanel(BastionEditorBody, EmbeddedWindow):
    """The facility form inside the Homebrew Studio."""


class BastionsView(BulkActionsMixin, CollectionPageMixin, ctk.CTkFrame):
    """Browse, filter and add Bastion special facilities."""

    MANAGER_ATTR = "item_manager"
    PLURAL = "bastion facilities"
    BULK_ACTIONS = ("source",)
    BULK_NOUN, BULK_PLURAL = "facility", "facilities"

    def __init__(self, parent, character_manager=None, on_back=None):
        self.theme = get_theme_manager()
        super().__init__(parent, fg_color=self.theme.get_current_color('bg_primary'))
        self.item_manager = get_bastion_manager()
        self.settings_manager = get_settings_manager()
        self.character_manager = character_manager
        self.on_back = on_back
        self._all_items: List[Bastion] = []
        self._filter_debounce_id: Optional[str] = None
        self._filter_debounce_delay = 150
        self._selected_sources: List[str] = []
        self._source_filter_mode: SourceFilterMode = SourceFilterMode.INCLUDE

        self._create_widgets()
        self._setup_bulk_actions()
        self._build_context_menu([("Edit", self._on_edit_item), ("Delete", self._on_delete_item)])
        self._context_item = None
        self._load_items()
        self.theme.add_listener(self._on_theme_changed)

    def destroy(self):
        try:
            self.theme.remove_listener(self._on_theme_changed)
        except Exception:
            pass
        super().destroy()

    # ---- layout -----------------------------------------------------------------

    def _create_panes(self):
        self.list_panel = BastionListPanel(self.paned, on_select=self._on_item_selected,
                                           on_right_click=self._on_item_right_click)
        self.list_panel.add_rules_button(self.open_rules)
        self.detail_panel = BastionDetailPanel(self.paned)
        self.paned.add(self.list_panel, minsize=280, stretch="always")
        self.paned.add(self.detail_panel, minsize=400, stretch="always")

    def _create_filter_bar(self):
        bar = self._top_bar
        self._add_back_button(bar)
        self._add_search_entry(bar, "Search facilities...", 170)
        self._add_filter_combo(bar, "order", "Order:", ANY_ORDER, [ANY_ORDER, *ORDERS], 130)
        self._add_sort_control(bar, "bastions", padx=(0, 15))
        self._add_action_buttons(bar, "+ Add Facility", 120, self._on_add_item,
                                 self._on_edit_item, self._on_delete_item, start_disabled=True)
        self.duplicate_btn = ctk.CTkButton(
            bar, text="Duplicate", width=80, height=35,
            fg_color=self.theme.get_current_color('button_normal'),
            hover_color=self.theme.get_current_color('button_hover'),
            command=self._on_duplicate_item, state="disabled")
        self.duplicate_btn.pack(side="right", padx=(0, 5))

        # The "▼ Filters" panel: level, space, hirelings; prerequisite, content, source; your fields, clear
        row = self._filter_row()
        self._add_filter_combo(row, "level", "Level:", ANY_LEVEL,
                               [ANY_LEVEL, *[level_label(l) for l in LEVELS]], 110, padx=(0, 6))
        self.level_or_lower_var = ctk.BooleanVar(value=False)
        lower = ctk.CTkCheckBox(row, text="or lower", variable=self.level_or_lower_var, width=24,
                                command=lambda: self._on_filter_changed(immediate=True))
        lower.pack(side="left", padx=(0, 20))
        lower.flow_with_previous = True
        HoverTooltip(lower, "Every facility a character of that level can have, not only the ones of that level.")
        self._add_filter_combo(row, "space", "Space:", ANY_SPACE, [ANY_SPACE, *SPACES], 110, padx=(0, 20))
        self._add_filter_combo(row, "hirelings", "Hirelings:", ANY_HIRELINGS, [ANY_HIRELINGS], 80, padx=(0, 20))

        row2 = self._filter_row()
        self._add_filter_combo(row2, "prereq", "Prerequisite:", ANY_PREREQ, [ANY_PREREQ, NO_PREREQ, HAS_PREREQ],
                               170, padx=(0, 20))
        self._add_content_filter(row2)
        self._add_source_filter(row2)

        row3 = self._filter_row(pady=(0, 0))
        self._add_field_filter(row3, "bastions")
        self._add_clear_button(row3)

    # ---- rules -----------------------------------------------------------------

    def open_rules(self):
        """Open the Bastions rules page in a tab beside this one."""
        from ui.object_link_widgets import open_rule
        if not open_rule(RULES_PAGE):
            messagebox.showinfo("Bastion Rules", "The Bastions rules page couldn't be opened here.", parent=self)

    # ---- loading and filtering -------------------------------------------------------

    def _load_items(self):
        self._all_items = list(self.item_manager.items)
        orders = [ANY_ORDER, *self.item_manager.get_all_orders()]
        self.order_combo.configure(values=orders)
        if self.order_var.get() not in orders:
            self.order_var.set(ANY_ORDER)
        spaces = [ANY_SPACE, *self.item_manager.get_all_spaces()]
        self.space_combo.configure(values=spaces)
        if self.space_var.get() not in spaces:
            self.space_var.set(ANY_SPACE)
        levels = [ANY_LEVEL, *[level_label(l) for l in self.item_manager.get_all_levels()]]
        self.level_combo.configure(values=levels)
        if self.level_var.get() not in levels:
            self.level_var.set(ANY_LEVEL)
        counts = [ANY_HIRELINGS, *[str(n) for n in self.item_manager.get_all_hireling_counts()]]
        self.hirelings_combo.configure(values=counts)
        if self.hirelings_var.get() not in counts:
            self.hirelings_var.set(ANY_HIRELINGS)
        self._on_filter_changed(immediate=True)

    def _wanted_level(self) -> Optional[int]:
        text = self.level_var.get()
        if text == ANY_LEVEL:
            return None
        try:
            return int(text.split()[-1])
        except (ValueError, IndexError):
            return None

    def matches(self, item: Bastion) -> bool:
        """Whether ``item`` passes every filter on the page."""
        search = self.search_var.get().strip().lower()
        if not self._passes_search(search, item.name,
                                   lambda: [item.prerequisite, item.plain_description()]):
            return False
        order = self.order_var.get()
        if order != ANY_ORDER and item.order != order:
            return False
        level = self._wanted_level()
        if level is not None:
            if self.level_or_lower_var.get():
                if item.level > level:
                    return False
            elif item.level != level:
                return False
        space = self.space_var.get()
        if space != ANY_SPACE and item.space != space:
            return False
        hirelings = self.hirelings_var.get()
        if hirelings != ANY_HIRELINGS and str(item.hireling_number) != hirelings:
            return False
        prereq = self.prereq_var.get()
        if prereq == NO_PREREQ and item.has_prerequisite:
            return False
        if prereq == HAS_PREREQ and not item.has_prerequisite:
            return False
        if not self._passes_official_filter(item.is_official and not item.is_custom, self.official_var.get()):
            return False
        if not self._passes_source_filter(item.source):
            return False
        return self._passes_field_filter(item.name)

    def _apply_filters(self):
        self.list_panel.set_items(self._sorted([b for b in self._all_items if self.matches(b)]))

    def _clear_filters(self):
        self.search_var.set("")
        self.titles_var.set(False)
        self.order_var.set(ANY_ORDER)
        self.level_var.set(ANY_LEVEL)
        self.level_or_lower_var.set(False)
        self.space_var.set(ANY_SPACE)
        self.hirelings_var.set(ANY_HIRELINGS)
        self.prereq_var.set(ANY_PREREQ)
        self.official_var.set("Any Content")
        self._clear_field_filter()
        self._selected_sources = []
        self._source_filter_mode = SourceFilterMode.INCLUDE
        self._update_source_label()
        self._on_filter_changed(immediate=True)

    # ---- selection, editing ------------------------------------------------------------

    def _on_item_selected(self, item):
        self.detail_panel.show_item(item)
        self._set_edit_buttons(item)
        self.duplicate_btn.configure(state="normal" if item is not None else "disabled")

    def _on_item_right_click(self, item, x: int, y: int):
        if not item or not item.is_custom:
            return                              # official facilities can't be edited or deleted
        self.list_panel.select_item(item.name)
        try:
            self.context_menu.tk_popup(x, y)
        finally:
            self.context_menu.grab_release()

    def _on_add_item(self):
        from ui.studio_launch import open_in_studio
        if open_in_studio(self, "bastions"):
            return
        dialog = BastionEditorDialog(self.winfo_toplevel(), "Add Bastion Facility")
        self.wait_window(dialog)
        self._save_new(dialog.result)

    def _on_duplicate_item(self):
        """Start a facility of your own from the selected one (official or not)."""
        item = self.list_panel.get_selected_item()
        if not item:
            return
        name = f"{item.name} (Copy)"
        n = 2
        while self.item_manager.get_item(name) is not None:
            name, n = f"{item.name} (Copy {n})", n + 1
        copy = Bastion.from_dict({**item.to_dict(), "name": name, "is_official": False, "is_custom": True})
        from ui.studio_launch import open_in_studio
        if open_in_studio(self, "bastions", name=copy.name, record=copy.to_dict()):
            return
        dialog = BastionEditorDialog(self.winfo_toplevel(), "Duplicate Bastion Facility", prefill=copy)
        self.wait_window(dialog)
        self._save_new(dialog.result)

    def _save_new(self, result: Optional[Bastion]):
        if result and self.item_manager.add_item(result):
            self._load_items()
            self.list_panel.select_when_listed(result.name)

    def _on_edit_item(self):
        item = self.list_panel.get_selected_item()
        if not item or not item.is_custom:
            return
        dialog = BastionEditorDialog(self.winfo_toplevel(), "Edit Bastion Facility", item)
        self.wait_window(dialog)
        if dialog.result and self.item_manager.update_item(item.name, dialog.result):
            self._load_items()
            self.list_panel.select_when_listed(dialog.result.name)

    def _on_delete_item(self):
        item = self.list_panel.get_selected_item()
        if not item or not item.is_custom:
            return
        if messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete '{item.name}'?", parent=self):
            if self.item_manager.delete_item(item.name):
                self._load_items()
                self.detail_panel.show_item(None)

    # ---- bulk actions ---------------------------------------------------------------------

    def _bulk_fetch(self, name: str):
        return self.item_manager.get_item(name)

    def _bulk_store(self, entries: list) -> int:
        with self.item_manager.batch():
            return sum(bool(self.item_manager.update_item(e.name, e)) for e in entries)

    def _bulk_reload(self):
        self._load_items()

    def _bulk_all_sources(self) -> List[str]:
        return self.item_manager.get_all_sources()

    # ---- what the main window calls ------------------------------------------------------------

    def refresh(self):
        self.item_manager.load()
        self._load_items()

    def select_item(self, name: str) -> bool:
        """Show a facility (clears the filters if they hide it)."""
        if self.list_panel.select_item(name):
            return True
        if self.item_manager.get_item(name) is None:
            return False
        self._clear_filters()
        self._apply_filters()
        return self.list_panel.select_item(name)
