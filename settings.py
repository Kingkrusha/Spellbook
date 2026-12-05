"""
Settings management for D&D Spellbook Application.
Handles user preferences and persistent storage.
"""

import json
import os
from dataclasses import dataclass, field, asdict
from typing import Optional

from atomic_io import atomic_write_json, unreadable_note
from paths import user_data_path


@dataclass
class AppSettings:
    """Application settings and user preferences."""
    
    # Appearance
    appearance_mode: str = "dark"  # "dark", "light", or "system"
    theme_name: str = "default"  # Theme preset name or "custom" for custom theme
    use_custom_theme: bool = False  # Deprecated: use theme_name="custom" instead (kept for backwards compatibility)
    
    # Notifications
    show_spell_added_notification: bool = True
    show_rest_notification: bool = True
    
    # Spell list warnings
    warn_too_many_cantrips: bool = True
    warn_wrong_class: bool = True
    warn_spell_too_high_level: bool = True
    warn_too_many_prepared: bool = True  # Show warning when preparing more spells than allowed
    
    # Comparison mode
    show_comparison_highlights: bool = True
    
    # Character sheet
    auto_calculate_hp: bool = True  # Automatically calculate HP maximum based on class and level
    auto_calculate_ac: bool = True  # Automatically calculate AC based on armor and DEX
    auto_fill_proficiencies: bool = True  # Automatically fill proficiencies when creating new sheet
    auto_apply_saving_throws: bool = True  # Automatically apply saving throw proficiencies from starting class
    warn_multiclass_removal: bool = True  # Show warning when removing a multiclass by setting level to 0
    long_rest_hit_dice: str = "all"  # "all", "half", or "none" - how many hit dice to restore on long rest

    # Carrying capacity / encumbrance (inventory tab)
    show_carry_weight_indicator: bool = True  # Show the carry-weight indicator and apply its speed-5ft-at-full-capacity effect
    enable_encumbrance_rule: bool = False  # Optional variant rule: -10 ft speed past 5x STR score (on top of the indicator above)
    
    # Startup
    restore_tabs: bool = True  # Reopen the tabs that were open when the app was last closed

    # Homebrew
    studio_for_new_content: bool = True  # The Add buttons of the collection pages open a Homebrew Studio tab
    # How strict the Studio's Insights are about calling something similar
    studio_min_words: int = 4           # an insight needs at least this many words in common
    studio_max_matches: int = 10        # a part of the draft that matches more than this many things is standard wording (0 = no limit)
    studio_hide_exact: bool = True      # leave out content whose text is exactly the draft's
    studio_include_unofficial: bool = False   # compare with content that is not tagged official too

    # Updates
    auto_check_updates: bool = True  # Check GitHub for a newer release on startup
    skipped_update_version: str = ""  # Version the user chose to skip (don't nag about it)

    # Official spell protection
    allow_delete_official_spells: bool = False  # If False, cannot delete spells tagged as Official
    
    # Legacy content filter
    # Options: "show_all", "show_unupdated", "no_legacy", "legacy_only"
    legacy_content_filter: str = "show_all"
    
    # Preload settings - what to load in background after startup
    preload_classes: bool = True  # Preload class definitions
    preload_feats: bool = True  # Preload feats
    preload_lineages: bool = True  # Preload lineages/races
    preload_backgrounds: bool = True  # Preload backgrounds
    preload_equipment: bool = True  # Preload equipment
    preload_magic_items: bool = True  # Preload magic items
    preload_rules: bool = True  # Preload the rules pages
    preload_character_sheets: bool = False  # Preload character sheet data
    
    # Object linking - as-you-type link suggestions in description/notes fields.
    # Each toggle disables *suggestions* for that category; links already made
    # (and the "Find link suggestions" / "Unlink" right-click actions) are
    # unaffected. Subclasses share the "Classes" toggle.
    link_suggest_spells: bool = True
    link_suggest_feats: bool = True
    link_suggest_lineages: bool = True
    link_suggest_backgrounds: bool = True
    link_suggest_classes: bool = True
    link_suggest_equipment: bool = True
    link_suggest_magic_items: bool = True
    link_suggest_monsters: bool = True
    # Rules pages and their sections are common words ("Action", "Attack"), so they are only
    # offered as suggestions when asked for; [[rule:...]] links already made always work.
    link_suggest_rules: bool = False
    # Facility names are everyday words too ("Library", "Garden"), so the same goes for them.
    link_suggest_bastions: bool = False
    # When linking a suggested word, replace it with the object's exact name
    # (e.g. "fire" -> "Fire Bolt") instead of keeping what was typed.
    link_autocomplete_names: bool = True

    # Monsters
    # Creatures that only exist to be summoned by a spell (Summon Beast's Bestial
    # Spirit, ...) always show on their spell's page; this lists them in the
    # Monsters collection too, and offers them as link suggestions.
    show_spell_only_summons: bool = False

    # LAN sessions (Game Tools > Session). The client id is a random per-install id the host
    # uses to recognise a player who reconnects; it is not shown to anyone.
    lan_player_name: str = ""  # What the player last typed in the "your name" prompt (never auto-filled)
    lan_port: int = 5150
    lan_require_approval: bool = True  # The host approves each player before they join
    lan_discovery: bool = True  # The host can be found automatically by players on the same network
    lan_client_id: str = ""
    lan_last_invite: str = ""  # Last invite a player joined with, to fill the box next time
    lan_overlay_enabled: bool = True  # Show the chat overlay on every page while in a session
    lan_overlay_collapsed: bool = False  # ... collapsed to a small "Chat" button
    lan_overlay_opacity: float = 0.72  # Backdrop opacity of the (Windows) translucent overlay
    # Where the chat button and the chat panel were dragged to: "x,y" as fractions of the room
    # they have to move in ("" = the default: the button bottom right, the panel bottom centre)
    lan_overlay_toggle_pos: str = ""
    lan_overlay_panel_pos: str = ""
    lan_web: bool = False  # The host lets players join from a web browser (lan/web.py)
    lan_web_port: int = 8742
    lan_character: str = ""  # The character this player last said they were playing in a session
    # Initiative tracker
    tracker_window_state: str = ""  # JSON: where each pop-up window was, whether it was pinned, ...
    tracker_turn_beep: bool = True  # Beep (and flash the taskbar) when it becomes your turn
    tracker_auto_open: bool = True  # Open the tracker window when the DM starts combat
    window_geometry: str = ""  # The main window's size and place when it was last closed (ui/window_utils.py)

    lan_overlay_translucent: bool = True  # Use the translucent overlay where the OS allows it

    # Internal flags (not user-configurable)
    # Keyboard shortcuts the user changed: action id -> key ("" = none). See hotkeys.py.
    hotkeys: dict = field(default_factory=dict)
    # Pictures beside spells, monsters, items ... (see content_images.py)
    show_content_images: bool = True
    # Extra folders the PDF library reads (its own PDFs folder is always read; see pdf_library.py)
    pdf_folders: list = field(default_factory=list)
    # How each collection page is sorted: collection -> [choice, descending] (see collection_sort.py)
    collection_sort: dict = field(default_factory=dict)

    initial_official_tag_applied: bool = False  # True after first run marks spells as Official
    # Guided tour (Settings > Help): offered once, at the first start after it was added
    tutorial_offered: bool = False
    tutorial_example_character: str = ""  # the example character a running tour made (deleted when it ends)
    # Crash reports: after Spellbook closes unexpectedly, the next start sends the developer a report with the
    # end of the logs (see crash_report.py). crash_report_done names the last crash already dealt with.
    send_crash_reports: bool = True
    crash_report_done: str = ""
    crash_reports_sent: list = field(default_factory=list)  # when the last few were sent (to send few a day)
    
    def to_dict(self) -> dict:
        """Convert settings to dictionary."""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> "AppSettings":
        """Create settings from dictionary."""
        # Handle backwards compatibility: convert use_custom_theme to theme_name
        if 'theme_name' not in data and 'use_custom_theme' in data:
            data['theme_name'] = 'custom' if data.get('use_custom_theme') else 'default'
        
        # Only use known fields to handle version differences
        known_fields = {
            'appearance_mode', 'theme_name', 'use_custom_theme', 'show_spell_added_notification', 
            'show_rest_notification', 'warn_too_many_cantrips',
            'warn_wrong_class', 'warn_spell_too_high_level', 'warn_too_many_prepared',
            'show_comparison_highlights', 'initial_official_tag_applied',
            'auto_check_updates', 'skipped_update_version', 'restore_tabs', 'studio_for_new_content',
            'studio_min_words', 'studio_max_matches', 'studio_hide_exact', 'studio_include_unofficial',
            'allow_delete_official_spells', 'auto_calculate_hp', 'auto_calculate_ac',
            'auto_fill_proficiencies', 'auto_apply_saving_throws',
            'warn_multiclass_removal', 'long_rest_hit_dice', 'legacy_content_filter',
            'show_carry_weight_indicator', 'enable_encumbrance_rule',
            'preload_classes', 'preload_feats', 'preload_lineages', 'preload_backgrounds',
            'preload_equipment', 'preload_magic_items', 'preload_rules', 'preload_character_sheets',
            'link_suggest_spells', 'link_suggest_feats', 'link_suggest_lineages',
            'link_suggest_backgrounds', 'link_suggest_classes', 'link_suggest_equipment',
            'link_suggest_magic_items', 'link_suggest_monsters', 'link_suggest_rules', 'link_suggest_bastions',
            'link_autocomplete_names',
            'show_spell_only_summons',
            'lan_player_name', 'lan_port', 'lan_require_approval', 'lan_discovery', 'lan_client_id',
            'lan_last_invite', 'lan_overlay_enabled', 'lan_overlay_collapsed',
            'lan_overlay_opacity', 'lan_overlay_translucent', 'lan_web', 'lan_web_port', 'lan_character',
            'lan_overlay_toggle_pos', 'lan_overlay_panel_pos', 'send_crash_reports', 'crash_report_done',
            'crash_reports_sent',
            'tracker_window_state', 'tracker_turn_beep', 'tracker_auto_open', 'window_geometry',
            'hotkeys', 'show_content_images', 'pdf_folders',
            'tutorial_offered', 'tutorial_example_character',
            'collection_sort',
        }
        filtered_data = {k: v for k, v in data.items() if k in known_fields}
        if not isinstance(filtered_data.get('hotkeys', {}), dict):
            filtered_data.pop('hotkeys')
        if not isinstance(filtered_data.get('collection_sort', {}), dict):
            filtered_data.pop('collection_sort')
        return cls(**filtered_data)


class SettingsManager:
    """Manages loading and saving application settings."""
    
    DEFAULT_FILE = "settings.json"
    
    def __init__(self, file_path: Optional[str] = None):
        """Initialize the settings manager."""
        self.file_path = file_path or user_data_path(self.DEFAULT_FILE)
        self._settings: AppSettings = AppSettings()
        self._listeners = []
    
    @property
    def settings(self) -> AppSettings:
        """Get current settings."""
        return self._settings
    
    def add_listener(self, callback):
        """Add a listener to be notified when settings change."""
        self._listeners.append(callback)
    
    def remove_listener(self, callback):
        """Remove a listener to prevent memory leaks when views are destroyed."""
        if callback in self._listeners:
            self._listeners.remove(callback)
    
    def _notify_listeners(self):
        """Notify all listeners of settings change."""
        for listener in self._listeners:
            try:
                listener(self._settings)
            except Exception as e:
                print(f"Error notifying settings listener: {e}")
    
    def load(self) -> bool:
        """Load settings from file. Returns True if successful."""
        if not os.path.exists(self.file_path):
            # Create default settings file
            self._settings = AppSettings()
            self.save()
            return True
        
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self._settings = AppSettings.from_dict(data)
            return True
        except Exception as e:
            print(f"Error loading settings: {e}.{unreadable_note(self.file_path)}")
            self._settings = AppSettings()
            return False
    
    def save(self) -> bool:
        """Save settings to file. Returns True if successful."""
        try:
            atomic_write_json(self.file_path, self._settings.to_dict())
            return True
        except Exception as e:
            print(f"Error saving settings: {e}")
            return False
    
    def update(self, **kwargs) -> bool:
        """Update specific settings and save."""
        for key, value in kwargs.items():
            if hasattr(self._settings, key):
                setattr(self._settings, key, value)
        
        success = self.save()
        if success:
            self._notify_listeners()
        return success
    
    # Not preferences: what the app has already done, which a reset must not undo
    KEPT_ON_RESET = ("initial_official_tag_applied", "tutorial_offered", "tutorial_example_character")

    def reset_to_defaults(self):
        """Reset all settings to defaults."""
        kept = {name: getattr(self._settings, name) for name in self.KEPT_ON_RESET}
        self._settings = AppSettings(**kept)
        self.save()
        self._notify_listeners()


# Global settings instance (singleton pattern)
_settings_manager: Optional[SettingsManager] = None


def get_settings_manager() -> SettingsManager:
    """Get the global settings manager instance."""
    global _settings_manager
    if _settings_manager is None:
        _settings_manager = SettingsManager()
        _settings_manager.load()
    return _settings_manager

