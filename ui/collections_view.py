"""
Collections View for D&D Spellbook Application.
Provides access to various content collections (Spells, Feats, Classes, etc.)
"""

import os

import customtkinter as ctk
from typography import ui_font
from tkinter import messagebox, filedialog
from typing import Optional, Callable
from theme import get_theme_manager
from ui.global_search import GlobalSearchBar
from ui.splash_screen import ProgressWindowMixin
from ui.window_utils import add_export_cancel

class ImportProgressSplash(ProgressWindowMixin, ctk.CTkToplevel):
    """Progress splash screen shown during content import."""
    
    def __init__(self, parent):
        super().__init__(parent)
        
        self.theme = get_theme_manager()
        
        # Configure window
        self.title("Importing...")
        self.geometry("400x200")
        self.resizable(False, False)
        
        # Remove window decorations for cleaner look
        self.overrideredirect(True)
        
        # Center on parent
        self.transient(parent)
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - 400) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 200) // 2
        self.geometry(f"400x200+{x}+{y}")
        
        # Keep on top
        self.attributes("-topmost", True)
        self.grab_set()
        
        self._create_widgets()
        self.lift()
        self.update()
    
    def _create_widgets(self):
        """Create splash screen widgets."""
        bg_color = self.theme.get_current_color('bg_secondary')
        
        self.container = ctk.CTkFrame(self, fg_color=bg_color, corner_radius=12)
        self.container.pack(fill="both", expand=True, padx=2, pady=2)
        
        # Add border effect
        border_frame = ctk.CTkFrame(
            self.container, 
            fg_color=self.theme.get_current_color('bg_primary'),
            corner_radius=10
        )
        border_frame.pack(fill="both", expand=True, padx=2, pady=2)
        
        # Title
        self.title_label = ctk.CTkLabel(
            border_frame,
            text="📥 Importing Content",
            font=ui_font("heading", 20, bold=True)
        )
        self.title_label.pack(pady=(25, 15))
        
        # Status message
        self.status_label = ctk.CTkLabel(
            border_frame,
            text="Preparing import...",
            font=ui_font("body"),
            text_color=self.theme.get_text_secondary()
        )
        self.status_label.pack(pady=(0, 12))
        
        # Progress bar
        self.progress = ctk.CTkProgressBar(
            border_frame,
            width=320,
            height=12,
            progress_color=self.theme.get_current_color('accent_primary'),
            fg_color=self.theme.get_current_color('bg_tertiary'),
            corner_radius=6
        )
        self.progress.pack(pady=(0, 15))
        self.progress.set(0)
        
        # Item counter
        self.count_label = ctk.CTkLabel(
            border_frame,
            text="",
            font=ui_font("small"),
            text_color=self.theme.get_text_secondary()
        )
        self.count_label.pack(pady=(0, 10))
    
    def set_count(self, current: int, total: int, item_type: str = "items"):
        """Update the item counter."""
        self.count_label.configure(text=f"{current} / {total} {item_type}")
        self.update()
    
    def update_progress(self, message: str, value: float, current: int = 0, total: int = 0, item_type: str = ""):
        """Update status, progress, and optionally count."""
        self.set_status(message)
        self.set_progress(value)
        if total > 0:
            self.set_count(current, total, item_type)
        self.update()


class ImportResultDialog(ctk.CTkToplevel):
    """Shown when an import finishes. Managers are reloaded automatically, but any collection
    list already open (spells, feats, etc.) was built before the import and won't show the new
    content until it's told to refresh - the Reload button does that without a restart."""

    def __init__(self, parent, title: str, message: str, on_reload: Optional[Callable] = None, warning: bool = False):
        super().__init__(parent)

        self.theme = get_theme_manager()
        self.on_reload = on_reload

        self.title(title)
        self.geometry("480x380")
        self.minsize(420, 280)

        self.transient(parent)
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - 480) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 380) // 2
        self.geometry(f"+{x}+{y}")

        self._create_widgets(title, message, warning)
        self.grab_set()

    def _create_widgets(self, title, message, warning):
        container = ctk.CTkFrame(self, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=20, pady=20)

        icon = "⚠️" if warning else "✅"
        ctk.CTkLabel(
            container, text=f"{icon} {title}",
            font=ui_font("heading", bold=True)
        ).pack(anchor="w", pady=(0, 12))

        text_box = ctk.CTkTextbox(container, wrap="word", fg_color=self.theme.get_current_color('bg_secondary'))
        text_box.pack(fill="both", expand=True, pady=(0, 15))
        text_box.insert("1.0", message)
        text_box.configure(state="disabled")

        btn_frame = ctk.CTkFrame(container, fg_color="transparent")
        btn_frame.pack(fill="x")

        self.reload_btn = ctk.CTkButton(
            btn_frame, text="🔄 Reload Collections Lists",
            fg_color=self.theme.get_current_color('accent_primary'),
            hover_color=self.theme.get_current_color('accent_secondary'),
            command=self._do_reload
        )
        self.reload_btn.pack(side="left")

        ctk.CTkButton(
            btn_frame, text="Close",
            width=100,
            fg_color="transparent",
            hover_color=self.theme.get_current_color('bg_tertiary'),
            command=self.destroy
        ).pack(side="right")

    def _do_reload(self):
        if self.on_reload:
            self.on_reload()
        self.reload_btn.configure(text="✓ Reloaded", state="disabled")


class CollectionsView(ctk.CTkFrame):
    """Main collections hub with buttons for different content types."""
    
    def __init__(self, parent, spell_manager=None, on_navigate: Optional[Callable[..., None]] = None,
                 on_home: Optional[Callable[[], None]] = None, on_open_studio: Optional[Callable[[], None]] = None):
        super().__init__(parent, fg_color="transparent")
        self.on_open_studio = on_open_studio

        self.spell_manager = spell_manager
        self.on_navigate = on_navigate  # Callback for navigation to sub-pages
        self.on_home = on_home  # Callback for the "Home" back button
        self.main_window = parent  # the MainWindow instance (not the Tk root winfo_toplevel() gives)
        self.theme = get_theme_manager()
        
        self._create_widgets()
    
    def _create_widgets(self):
        """Create the collections UI."""
        # Main scrollable container
        self.container = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.container.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Header
        header_frame = ctk.CTkFrame(self.container, fg_color="transparent")
        header_frame.pack(fill="x", pady=(0, 20))
        
        if self.on_home:
            ctk.CTkButton(
                header_frame, text="← Home",
                width=90, height=32,
                fg_color=self.theme.get_current_color('button_normal'),
                hover_color=self.theme.get_current_color('button_hover'),
                command=self.on_home
            ).pack(side="left", padx=(0, 15))

        ctk.CTkLabel(
            header_frame, text="Collections",
            font=ui_font("title", 28, bold=True)
        ).pack(side="left")
        
        # Import/Export buttons in header
        btn_frame = ctk.CTkFrame(header_frame, fg_color="transparent")
        btn_frame.pack(side="right")
        
        if self.on_open_studio:
            ctk.CTkButton(
                btn_frame, text="🛠 Homebrew Studio",
                width=150,
                fg_color=self.theme.get_current_color('accent_primary'),
                hover_color=self.theme.get_current_color('accent_secondary'),
                command=self.on_open_studio
            ).pack(side="left", padx=5)

        # Content import/export
        ctk.CTkButton(
            btn_frame, text="📥 Import",
            width=100,
            fg_color=self.theme.get_current_color('button_normal'),
            hover_color=self.theme.get_current_color('button_hover'),
            command=self._on_import
        ).pack(side="left", padx=5)
        
        ctk.CTkButton(
            btn_frame, text="📤 Export",
            width=100,
            fg_color=self.theme.get_current_color('button_normal'),
            hover_color=self.theme.get_current_color('button_hover'),
            command=self._on_export
        ).pack(side="left", padx=5)
        
        # Global search bar
        self.search_bar = GlobalSearchBar(
            self.container,
            on_result_selected=self._on_search_result_selected
        )
        self.search_bar.pack(fill="x", pady=(0, 15))
        
        # Description
        ctk.CTkLabel(
            self.container,
            text="Browse and manage your D&D 5e content collections.",
            font=ui_font("subheading"),
            text_color=self.theme.get_text_secondary()
        ).pack(anchor="w", pady=(0, 20))
        
        # Collection buttons grid
        collections_frame = ctk.CTkFrame(self.container, fg_color="transparent")
        collections_frame.pack(fill="both", expand=True)
        self.cards_frame = collections_frame   # (the guided tour points at it)

        # Configure grid
        for i in range(3):
            collections_frame.columnconfigure(i, weight=1, uniform="col")
        self._build_cards()

        # New collections and added fields redraw the cards (custom_collections.py)
        from custom_collections import get_collection_manager
        self._collections = get_collection_manager()
        self._collections.add_listener(self._on_collections_changed)

    # The built-in collections: (title, key, description)
    BUILTIN_CARDS = [
        ("📜 Spells", "spells", "Browse and manage your spell database"),
        ("⚔️ Feats", "feats", "Character feats and abilities"),
        ("🧬 Lineages", "lineages", "Races and species options"),
        ("✨ Magic Items", "magic_items", "Magical equipment and artifacts"),
        ("🎭 Classes", "classes", "Character class definitions"),
        ("📖 Backgrounds", "backgrounds", "Character background options"),
        ("🛡️ Equipment", "equipment", "Mundane items and gear"),
        ("👹 Monsters", "monsters", "Creature stat blocks"),
        ("📚 Rules", "rules", "Game rules and references, searchable by their text"),
        ("🏰 Bastions", "bastions", "Special facilities for a character's Bastion"),
    ]

    def destroy(self):
        collections = getattr(self, "_collections", None)
        if collections is not None:
            collections.remove_listener(self._on_collections_changed)
        super().destroy()

    def _on_collections_changed(self):
        try:
            if self.winfo_exists():
                self._build_cards()
        except Exception:
            pass

    def _build_cards(self):
        """The cards: the built-in collections, the ones the user made, then "New collection"."""
        from custom_collections import get_collection_manager
        frame = self.cards_frame
        for child in frame.winfo_children():
            child.destroy()
        mgr = get_collection_manager()
        cards = []
        for title, key, description in self.BUILTIN_CARDS:
            try:
                added = len(mgr.builtin_fields(key))
            except Exception:
                added = 0
            if added:
                description += f"  ·  {added} field{'s' if added != 1 else ''} of yours"
            cards.append((title, key, description))
        try:
            custom = mgr.custom_types()
        except Exception as e:
            print(f"Could not read your collections: {e}")
            custom = []
        for ctype in custom:
            count = mgr.entry_count(ctype.key)
            text = ctype.description or "Your own collection"
            text += f"  ·  {count} entr{'y' if count == 1 else 'ies'}"
            cards.append((ctype.title, ctype.page_key, text))
        for index, (title, key, description) in enumerate(cards):
            self._create_collection_card(frame, title, key, True, description, index // 3, index % 3)
        self._create_new_collection_card(frame, len(cards) // 3, len(cards) % 3)

    def _create_new_collection_card(self, parent, row: int, col: int):
        card = ctk.CTkFrame(parent, fg_color="transparent", corner_radius=12, border_width=2,
                            border_color=self.theme.get_current_color('bg_tertiary'))
        card.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=20, pady=20)
        ctk.CTkLabel(inner, text="＋ New collection", font=ui_font("heading", bold=True)).pack(anchor="w")
        ctk.CTkLabel(inner, text="Make a collection of your own (deities, factions, places...) with the "
                                 "fields you choose", font=ui_font("body"),
                     text_color=self.theme.get_text_secondary(), wraplength=200, justify="left").pack(
            anchor="w", pady=(5, 15))
        self.new_collection_btn = ctk.CTkButton(
            inner, text="Create…", width=120,
            fg_color=self.theme.get_current_color('button_normal'),
            hover_color=self.theme.get_current_color('button_hover'),
            command=self._new_collection)
        self.new_collection_btn.pack(anchor="w")

    def _new_collection(self):
        from ui.collection_type_editor import CollectionTypeEditor
        dialog = CollectionTypeEditor(self.winfo_toplevel(), None)
        self.wait_window(dialog)
        if dialog.result is not None:
            self._navigate_to(dialog.result.page_key)

    def _edit_fields(self, key: str):
        """The ⚙ on a card: the added fields of a built-in collection, or all of a new collection."""
        from custom_collections import get_collection_manager
        from ui.collection_type_editor import CollectionTypeEditor
        ctype = get_collection_manager().get_type(key)
        if ctype is None:
            return
        dialog = CollectionTypeEditor(self.winfo_toplevel(), ctype)
        self.wait_window(dialog)

    def _create_collection_card(self, parent, title: str, key: str, is_active: bool, 
                                 description: str, row: int, col: int):
        """Create a collection card button."""
        # Card frame
        card = ctk.CTkFrame(
            parent,
            fg_color=self.theme.get_current_color('bg_secondary'),
            corner_radius=12
        )
        card.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
        
        # Inner padding frame
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Title
        title_color = self.theme.get_current_color('text_primary') if is_active else self.theme.get_text_secondary()
        ctk.CTkLabel(
            inner, text=title,
            font=ui_font("heading", bold=True),
            text_color=title_color
        ).pack(anchor="w")
        
        # Description
        ctk.CTkLabel(
            inner, text=description,
            font=ui_font("body"),
            text_color=self.theme.get_text_secondary(),
            wraplength=200,
            justify="left"
        ).pack(anchor="w", pady=(5, 15))
        
        # Status or button
        if is_active:
            buttons = ctk.CTkFrame(inner, fg_color="transparent")
            buttons.pack(anchor="w")
            btn = ctk.CTkButton(
                buttons, text="Browse →",
                width=120,
                fg_color=self.theme.get_current_color('accent_primary'),
                hover_color=self.theme.get_current_color('accent_secondary'),
                command=lambda k=key: self._navigate_to(k)
            )
            btn.pack(side="left")
            gear = ctk.CTkButton(
                buttons, text="⚙", width=34,
                fg_color=self.theme.get_current_color('button_normal'),
                hover_color=self.theme.get_current_color('button_hover'),
                command=lambda k=key: self._edit_fields(k))
            gear.pack(side="left", padx=(6, 0))
            from ui.tooltip import HoverTooltip
            HoverTooltip(gear, "Edit this collection's fields" if key.startswith("custom:")
                         else "Add your own fields to this collection")
        else:
            # Inactive status
            status_frame = ctk.CTkFrame(inner, fg_color="transparent")
            status_frame.pack(anchor="w")
            
            ctk.CTkLabel(
                status_frame,
                text="🚧 Incomplete",
                font=ui_font("body"),
                text_color=self.theme.get_text_secondary()
            ).pack(side="left")
            
            # Disabled button
            btn = ctk.CTkButton(
                inner, text="Coming Soon",
                width=120,
                fg_color=self.theme.get_current_color('bg_tertiary'),
                hover_color=self.theme.get_current_color('bg_tertiary'),
                text_color=self.theme.get_text_secondary(),
                state="disabled"
            )
            btn.pack(anchor="w", pady=(10, 0))
    
    def _navigate_to(self, collection_key: str):
        """Navigate to a specific collection."""
        # Clean up search bar before navigating
        if hasattr(self, 'search_bar'):
            self.search_bar.cleanup()
        if self.on_navigate:
            self.on_navigate(collection_key)
    
    def _on_search_result_selected(self, section: str, name: str, result_id: int):
        """Handle selection of a search result."""
        # Map section names to navigation keys
        section_map = {
            'Spells': 'spells',
            'Feats': 'feats', 
            'Lineages': 'lineages',
            'Classes': 'classes',
            'Subclasses': 'classes',  # Subclasses navigate to classes
            'Backgrounds': 'backgrounds',
            'Equipment': 'equipment',
            'Magic Items': 'magic_items',
            'Monsters': 'monsters',
            'Rules': 'rules',
            'Random Tables': 'random_tables',
            'Bastions': 'bastions',
        }
        
        nav_key = section_map.get(section)
        if nav_key is None:
            # an entry of a collection the user made: the section is that collection's name
            from custom_collections import get_collection_manager
            ctype = get_collection_manager().type_by_name(section)
            nav_key = ctype.page_key if ctype else section.lower()
        
        # Navigate with the item name to open
        if self.on_navigate:
            # Pass the name as a second argument for the view to open
            self.on_navigate(nav_key, name)
    
    def _on_import(self):
        """Handle import button click."""
        # Show import options dialog
        dialog = ImportDialog(
            self.winfo_toplevel(),
            self.spell_manager,
            on_import_complete=self._on_import_complete,
            main_window=self.main_window
        )
        dialog.grab_set()

    def _on_import_complete(self):
        """Handle post-import refresh of all managers (the underlying data). The visible
        collection lists are refreshed separately, by the Reload button on the import result
        dialog - see ImportDialog._reload_collection_views."""
        # Reload all managers to pick up new content
        from character_class import get_class_manager
        from feat import get_feat_manager
        from lineage import get_lineage_manager
        from magic_item import get_magic_item_manager
        from equipment import get_equipment_manager

        # Reload class manager (which also updates CharacterClass custom classes)
        class_manager = get_class_manager()
        class_manager.load()

        # Reload feat manager
        feat_manager = get_feat_manager()
        feat_manager.load()

        # Reload lineage manager
        lineage_manager = get_lineage_manager()
        lineage_manager.load_lineages()

        # Reload backgrounds, equipment and magic items
        from background import get_background_manager
        get_background_manager().load_backgrounds()
        get_equipment_manager().load()
        get_magic_item_manager().load()
        from monster import get_monster_manager
        get_monster_manager().load()
        from rules import get_rules_manager
        get_rules_manager().load()
        from bastion import get_bastion_manager
        get_bastion_manager().load()

        # Reload spell manager if available
        if self.spell_manager:
            self.spell_manager.load_spells()

        # Try to refresh the main window's class filter dropdown
        try:
            refresh_class_filter = getattr(self.main_window, 'refresh_class_filter', None)
            if callable(refresh_class_filter):
                refresh_class_filter()
        except Exception:
            pass

    def _on_export(self):
        """Handle export button click."""
        # Show export options dialog  
        dialog = ExportDialog(self.winfo_toplevel(), self.spell_manager)
        dialog.grab_set()


class ImportDialog(ctk.CTkToplevel):
    """Dialog for importing content files (JSON bundles) with auto-detection."""

    def __init__(self, parent, spell_manager=None, on_import_complete: Optional[Callable] = None,
                 main_window=None):
        super().__init__(parent)

        self.spell_manager = spell_manager
        self.on_import_complete = on_import_complete
        self.main_window = main_window  # the MainWindow instance, for refreshing collection lists
        self.theme = get_theme_manager()
        self.link_mentions_var = ctk.BooleanVar(value=True)

        self.title("Import Content")
        self.geometry("540x520")
        self.resizable(False, False)

        # Center on parent
        self.transient(parent)
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - 540) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 520) // 2
        self.geometry(f"+{x}+{y}")

        self._create_widgets()

    def _create_widgets(self):
        """Create import dialog UI."""
        container = ctk.CTkFrame(self, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(
            container, text="Import Content",
            font=ui_font("heading", 20, bold=True)
        ).pack(anchor="w", pady=(0, 10))

        ctk.CTkLabel(
            container,
            text="Import content from JSON files (you can pick several at once).\n"
                 "The system detects the content types in each file automatically.",
            font=ui_font("body"),
            text_color=self.theme.get_text_secondary(),
            justify="left"
        ).pack(anchor="w", pady=(0, 15))

        btn_frame = ctk.CTkFrame(container, fg_color="transparent")
        btn_frame.pack(fill="x", pady=5)

        ctk.CTkButton(
            btn_frame, text="📄 Import from JSON",
            width=200, height=40,
            fg_color=self.theme.get_current_color('accent_primary'),
            hover_color=self.theme.get_current_color('accent_secondary'),
            command=self._import_json
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_frame, text="📜 Import Spells from TXT",
            width=200, height=40,
            fg_color=self.theme.get_current_color('button_normal'),
            hover_color=self.theme.get_current_color('button_hover'),
            command=self._import_spells_txt
        ).pack(side="left")

        ctk.CTkCheckBox(
            container,
            text="Link mentions of other content in the imported text",
            variable=self.link_mentions_var,
            font=ui_font("body")
        ).pack(anchor="w", pady=(15, 0))
        ctk.CTkLabel(
            container,
            text='e.g. "the Misty Step spell" becomes a clickable link. Links already in the file are kept.',
            font=ui_font("small"),
            text_color=self.theme.get_text_secondary(),
            wraplength=480, justify="left"
        ).pack(anchor="w", padx=(28, 0), pady=(2, 0))

        # Info text
        info_frame = ctk.CTkFrame(container, fg_color=self.theme.get_current_color('bg_secondary'), corner_radius=8)
        info_frame.pack(fill="x", pady=(18, 0))

        ctk.CTkLabel(
            info_frame,
            text="ℹ️ JSON files can contain any of these content types:\n"
                 "   • Spells (with summon stat blocks), Feats, Classes, Subclasses\n"
                 "   • Lineages, Backgrounds, Equipment, Magic Items, Monsters, Rules\n"
                 "   • Imported content is marked as custom (unofficial)\n"
                 "   • Official content is never overwritten: an entry with the\n"
                 "     same name as an official one is skipped and reported\n"
                 "   • Importing the same file again updates your earlier import",
            font=ui_font("small"),
            text_color=self.theme.get_text_secondary(),
            justify="left"
        ).pack(padx=15, pady=12, anchor="w")

        ctk.CTkButton(
            container, text="Close",
            width=100,
            fg_color="transparent",
            hover_color=self.theme.get_current_color('bg_tertiary'),
            command=self.destroy
        ).pack(pady=(20, 0))

    def _import_json(self):
        """Import content from one or more JSON files, with progress and a full report."""
        import content_io

        file_paths = filedialog.askopenfilenames(
            title="Select JSON File(s) to Import",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            parent=self
        )
        if not file_paths:
            return

        link = bool(self.link_mentions_var.get())
        total_report = content_io.ImportReport()
        file_lines = []           # one line per file for the result dialog
        bad_files = []
        splash = ImportProgressSplash(self)
        try:
            for index, path in enumerate(file_paths):
                name = os.path.basename(path)
                try:
                    data = content_io.load_bundle_file(path)
                except ValueError as e:
                    bad_files.append(f"{name}: {e}")
                    continue
                except OSError as e:
                    bad_files.append(f"{name}: {e}")
                    continue

                def progress(text, fraction, _i=index, _n=len(file_paths), _name=name):
                    splash.update_progress(text, (_i + fraction) / _n, _i + 1, _n, "files")

                try:
                    report = content_io.import_bundle(
                        data, self.spell_manager, link_mentions=link, progress=progress,
                        defer_link_check=True)
                except Exception as e:                  # a bug must not lose the other files
                    bad_files.append(f"{name}: import failed ({e})")
                    continue
                total_report.merge(report)
                summary = "; ".join(report.summary_lines()) or "nothing new"
                file_lines.append(f"{name}: {summary}")
        finally:
            splash.destroy()
        # links between the files just imported only make sense to check once they are all in
        content_io.finalize_link_check(total_report)

        if total_report.imported or total_report.skipped or total_report.failed or bad_files:
            ImportReportDialog(self, total_report, file_lines, bad_files)
        if total_report.imported and self.on_import_complete:
            self.on_import_complete()

    def _import_spells_txt(self):
        """Import spells from a legacy pipe-delimited text file."""
        file_path = filedialog.askopenfilename(
            title="Select Spell Text File",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
            parent=self
        )

        if file_path and self.spell_manager:
            try:
                count = self.spell_manager.import_from_text_file(file_path)
                self.spell_manager.load_spells()
                ImportResultDialog(self.winfo_toplevel(), "Import Complete",
                                    f"Successfully imported {count} spells.",
                                    on_reload=self._reload_collection_views)
            except Exception as e:
                messagebox.showerror("Import Error", f"Failed to import spells:\n{e}", parent=self)

    def _reload_collection_views(self):
        """Refresh whichever collection lists are already open in the main window, so this
        import's content shows up immediately instead of needing an app restart."""
        try:
            refresh_all = getattr(self.main_window, 'refresh_all_collection_views', None)
            if callable(refresh_all):
                refresh_all()
        except Exception:
            pass


class ImportReportDialog(ctk.CTkToplevel):
    """Scrollable summary of an import: what was added, what was skipped and why."""

    def __init__(self, parent, report, file_lines, bad_files):
        super().__init__(parent)
        self.theme = get_theme_manager()
        self.title("Import Complete" if report.imported else "Import Finished")
        self.geometry("620x520")
        self.minsize(480, 360)
        self.transient(parent)
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - 620) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 520) // 2
        self.geometry(f"+{x}+{y}")

        problems = report.problem_lines(limit=25) + [f"Skipped file {b}" for b in bad_files]

        lines = []
        summary = report.summary_lines()
        if summary:
            lines.append("Imported:")
            lines += [f"  • {s}" for s in summary]
        else:
            lines.append("Nothing was imported.")
        if len(file_lines) > 1:
            lines.append("")
            lines.append("By file:")
            lines += [f"  • {f}" for f in file_lines]
        if problems:
            lines.append("")
            lines.append(f"Notes ({len(problems)}):")
            lines += [f"  • {p}" for p in problems]

        container = ctk.CTkFrame(self, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=20, pady=20)
        ctk.CTkLabel(
            container, text="✅ Import complete" if report.imported and not problems
            else ("⚠️ Import complete with notes" if report.imported else "⚠️ Nothing imported"),
            font=ui_font("heading", bold=True)
        ).pack(anchor="w", pady=(0, 10))

        box = ctk.CTkTextbox(container, wrap="word", font=ui_font("body"))
        box.pack(fill="both", expand=True)
        box.insert("1.0", "\n".join(lines))
        box.configure(state="disabled")

        btns = ctk.CTkFrame(container, fg_color="transparent")
        btns.pack(fill="x", pady=(12, 0))
        ctk.CTkButton(
            btns, text="Copy details", width=110,
            fg_color=self.theme.get_current_color('button_normal'),
            hover_color=self.theme.get_current_color('button_hover'),
            command=lambda: (self.clipboard_clear(), self.clipboard_append("\n".join(lines)))
        ).pack(side="left")
        ctk.CTkButton(
            btns, text="OK", width=100,
            fg_color=self.theme.get_current_color('accent_primary'),
            hover_color=self.theme.get_current_color('accent_secondary'),
            command=self.destroy
        ).pack(side="right")

        self.after(50, self._grab)

    def _grab(self):
        try:
            self.grab_set()
            self.focus()
        except Exception:
            pass


class ExportDialog(ctk.CTkToplevel):
    """Dialog for exporting the user's own content with type and source selection."""

    def __init__(self, parent, spell_manager=None):
        super().__init__(parent)

        self.spell_manager = spell_manager
        self.theme = get_theme_manager()

        self.title("Export Content")
        self.geometry("500x500")
        self.minsize(500, 450)
        self.resizable(True, True)

        # Center on parent
        self.transient(parent)
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - 500) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 500) // 2
        self.geometry(f"+{x}+{y}")

        self._create_widgets()

    def _create_widgets(self):
        """Create export dialog UI."""
        import content_io

        container = ctk.CTkFrame(self, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(
            container, text="Export Content",
            font=ui_font("heading", 20, bold=True)
        ).pack(anchor="w", pady=(0, 10))

        ctk.CTkLabel(
            container,
            text="Only custom (non-official) content can be exported. Links between\n"
                 "objects are kept, so the file can be imported straight back.",
            font=ui_font("body"),
            text_color=self.theme.get_text_secondary(),
            justify="left"
        ).pack(anchor="w", pady=(0, 20))

        # Content type selection dropdown
        type_frame = ctk.CTkFrame(container, fg_color="transparent")
        type_frame.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(type_frame, text="Content Type:", font=ui_font("subheading", 13, bold=True)).pack(side="left", padx=(0, 10))

        self.content_type_var = ctk.StringVar(value="All")
        # display label -> content_io kind key
        self._kind_by_label = {content_io.label(k): k for k in content_io.DISPLAY_ORDER}
        content_types = ["All"] + [content_io.label(k) for k in content_io.DISPLAY_ORDER]

        self.type_combo = ctk.CTkComboBox(
            type_frame, width=200, height=35,
            values=content_types,
            variable=self.content_type_var,
            command=lambda _: self._update_sources(),
            state="readonly"
        )
        self.type_combo.pack(side="left")

        # Source selection dropdown
        source_frame = ctk.CTkFrame(container, fg_color="transparent")
        source_frame.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(source_frame, text="Source:", font=ui_font("subheading", 13, bold=True)).pack(side="left", padx=(0, 10))

        self.source_var = ctk.StringVar(value="All Sources")
        self.source_combo = ctk.CTkComboBox(
            source_frame, width=250, height=35,
            values=["All Sources"],
            variable=self.source_var,
            command=lambda _: self._update_info(),
            state="readonly"
        )
        self.source_combo.pack(side="left")

        # Initialize sources
        self._update_sources()

        # Export preview info
        preview_frame = ctk.CTkFrame(container, fg_color=self.theme.get_current_color('bg_secondary'), corner_radius=8)
        preview_frame.pack(fill="x", pady=(10, 0))

        self.info_label = ctk.CTkLabel(
            preview_frame,
            text="",
            font=ui_font("body"),
            justify="left"
        )
        self.info_label.pack(padx=15, pady=12, anchor="w")
        self._update_info()

        # Export button
        btn_frame = ctk.CTkFrame(container, fg_color="transparent")
        btn_frame.pack(fill="x", pady=(25, 0))

        add_export_cancel(btn_frame, self.theme, "📤 Export to JSON", self._export, self.destroy)

    def _selected_kinds(self):
        """content_io kinds chosen in the dropdown (None = all of them)."""
        choice = self.content_type_var.get()
        if choice == "All":
            return None
        kind = self._kind_by_label.get(choice)
        return [kind] if kind else None

    def _update_sources(self):
        """Update source dropdown based on selected content type."""
        import content_io

        kinds = self._selected_kinds()
        sources = content_io.unofficial_sources(kinds[0] if kinds else "all", self.spell_manager)

        self.source_combo.configure(values=["All Sources"] + sources)
        self.source_var.set("All Sources")
        self._update_info()

    def _get_export_counts(self) -> dict:
        """Get counts of items that will be exported, keyed by content_io kind."""
        import content_io

        source = self.source_var.get()
        source_filter = None if source == "All Sources" else source
        found = content_io.collect_export(self.spell_manager, self._selected_kinds(), source_filter)
        return {kind: len(objs) for kind, objs in found.items()}

    def _update_info(self):
        """Update the info label with export preview."""
        import content_io

        # Guard against being called before info_label is created
        if not hasattr(self, 'info_label'):
            return

        counts = self._get_export_counts()

        if not counts:
            self.info_label.configure(text="No custom content available to export.")
        else:
            lines = ["Will export:"]
            total = 0
            for kind, count in counts.items():
                lines.append(f"  • {count} {content_io.label(kind).lower()}")
                total += count
            lines.append(f"\nTotal: {total} item(s)")
            self.info_label.configure(text="\n".join(lines))

    def _export(self):
        """Export selected content to JSON."""
        import content_io

        counts = self._get_export_counts()
        if not counts:
            messagebox.showwarning("Nothing to Export", "No custom content available to export.", parent=self)
            return

        choice = self.content_type_var.get()
        source = self.source_var.get()
        source_filter = None if source == "All Sources" else source

        # Determine default filename
        if choice == "All":
            default_name = "content_export.json"
        else:
            default_name = f"{choice.lower().replace(' ', '_')}_export.json"

        file_path = filedialog.asksaveasfilename(
            title="Export Content",
            defaultextension=".json",
            initialfile=default_name,
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            parent=self
        )

        if not file_path:
            return

        try:
            exported = content_io.export_to_file(
                file_path, self.spell_manager, self._selected_kinds(), source_filter)
            lines = [f"{n} {content_io.label(k).lower()}" for k, n in exported.items()]
            messagebox.showinfo(
                "Export Complete",
                "Successfully exported:\n• " + "\n• ".join(lines),
                parent=self
            )
            self.destroy()

        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export content:\n{e}", parent=self)
