import os
from gi.repository import Gtk, Adw, Gdk

from typing import TYPE_CHECKING

from src.backend.DeckManagement.InputIdentifier import Input
from src.windows.mainWindow.elements.Sidebar.elements.ActionManager import ActionManager
from src.windows.mainWindow.elements.Sidebar.elements.BackgroundEditor import BackgroundEditor
from src.windows.mainWindow.elements.Sidebar.elements.StateSwitcher import StateSwitcher
from src.windows.mainWindow.DeckPlus.ScreenBar import ScreenBarImage

from PIL import Image

if TYPE_CHECKING:
    from src.windows.mainWindow.elements.Sidebar.Sidebar import Sidebar

import globals as gl


def _find_system_fonts() -> list[tuple[str, str]]:
    """Return list of (display_name, path) for available TTF fonts."""
    search_dirs = [
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "DeckNeo"),
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "..", "Assets", "Fonts"),
        "/usr/share/fonts",
        os.path.expanduser("~/.local/share/fonts"),
    ]
    fonts = {}
    for d in search_dirs:
        if not os.path.isdir(d):
            continue
        for root, _, files in os.walk(d):
            for f in files:
                if f.lower().endswith((".ttf", ".otf")):
                    path = os.path.join(root, f)
                    name = os.path.splitext(f)[0]
                    fonts[name] = path
    return sorted(fonts.items())


class ScreenEditor(Gtk.ScrolledWindow):
    def __init__(self, sidebar: "Sidebar"):
        self.sidebar = sidebar
        super().__init__(hexpand=True, vexpand=True)
        self._font_list: list[tuple[str, str]] = []
        self.build()

    def build(self):
        self.clamp = Adw.Clamp(hexpand=True, vexpand=True)
        self.set_child(self.clamp)

        self.main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        self.clamp.set_child(self.main_box)

        self.header = Gtk.Label(label="Touch Bar", css_classes=["large-title", "bold"], margin_top=15, margin_bottom=30)
        self.main_box.append(self.header)

        self.state_switcher = StateSwitcher("touchscreens", margin_start=20, margin_end=20, margin_top=10, margin_bottom=10, hexpand=True)
        self.state_switcher.add_switch_callback(self.on_state_switch)
        self.state_switcher.add_add_new_callback(self.on_add_new_state)
        self.state_switcher.set_n_states(0)
        self.main_box.append(self.state_switcher)

        # --- Display Text ---
        self.text_mode_group = Adw.PreferencesGroup(title="Display Text", margin_top=15, margin_start=20, margin_end=20)
        self.main_box.append(self.text_mode_group)

        self.text_mode_row = Adw.ComboRow(title="Text Mode")
        self.text_mode_model = Gtk.StringList.new(["None", "Clock", "Date", "Date & Time", "Custom"])
        self.text_mode_row.set_model(self.text_mode_model)
        self.text_mode_row.connect("notify::selected", self.on_text_mode_changed)
        self.text_mode_group.add(self.text_mode_row)

        self.custom_text_row = Adw.EntryRow(title="Custom Text")
        self.custom_text_row.connect("changed", self.on_custom_text_changed)
        self.custom_text_row.set_visible(False)
        self.text_mode_group.add(self.custom_text_row)

        # --- Font Settings ---
        self.font_group = Adw.PreferencesGroup(title="Font", margin_top=15, margin_start=20, margin_end=20)
        self.main_box.append(self.font_group)

        self.font_type_row = Adw.ComboRow(title="Font")
        self.font_type_model = Gtk.StringList.new(["Default"])
        self.font_type_row.set_model(self.font_type_model)
        self.font_type_row.connect("notify::selected", self.on_font_type_changed)
        self.font_group.add(self.font_type_row)

        self.font_size_row = Adw.SpinRow.new_with_range(6, 58, 1)
        self.font_size_row.set_title("Font Size")
        self.font_size_row.set_value(0)
        self.font_size_row.connect("notify::value", self.on_font_size_changed)
        self.font_group.add(self.font_size_row)

        self.font_auto_size_row = Adw.SwitchRow(title="Auto Size")
        self.font_auto_size_row.set_active(True)
        self.font_auto_size_row.connect("notify::active", self.on_font_auto_size_changed)
        self.font_group.add(self.font_auto_size_row)

        self.font_color_row = Adw.ActionRow(title="Font Color")
        self.font_color_dialog = Gtk.ColorDialog(with_alpha=False)
        self.font_color_button = Gtk.ColorDialogButton(dialog=self.font_color_dialog, valign=Gtk.Align.CENTER)
        rgba = Gdk.RGBA()
        rgba.red = rgba.green = rgba.blue = rgba.alpha = 1.0
        self.font_color_button.set_rgba(rgba)
        self.font_color_button.connect("notify::rgba", self.on_font_color_changed)
        self.font_color_row.add_suffix(self.font_color_button)
        self.font_group.add(self.font_color_row)

        # --- Background ---
        self.background_editor = BackgroundEditor(self.sidebar, margin_top=25)
        self.main_box.append(self.background_editor)

        # --- Actions ---
        self.action_manager_group = Adw.PreferencesGroup(title="Actions")
        self.main_box.append(self.action_manager_group)

        self.action_manager = ActionManager(self.sidebar)
        self.action_manager_group.add(self.action_manager)

        self.remove_state_button = Gtk.Button(label="Remove State", css_classes=["destructive-action"], margin_top=15, margin_bottom=15, margin_start=15, margin_end=15)
        self.remove_state_button.connect("clicked", self.on_remove_state)
        self.main_box.append(self.remove_state_button)

    # ── helpers ──────────────────────────────────────────────────────────────

    def _get_screen_config(self):
        controller = gl.app.main_win.get_active_controller()
        if controller is None:
            return None, None, None
        if not isinstance(self.sidebar.active_identifier, Input.Screen):
            return None, None, None
        page = controller.active_page
        if page is None:
            return None, None, None
        ident = self.sidebar.active_identifier
        page.dict.setdefault(ident.input_type, {}).setdefault(ident.json_identifier, {})
        return controller, page, ident

    def _apply_screen_update(self, controller, ident):
        screen = controller.get_input(ident)
        if screen:
            screen.update()

    def _save_font(self, page, ident, **kwargs):
        cfg = page.dict[ident.input_type][ident.json_identifier]
        cfg.setdefault("font", {}).update(kwargs)
        page.save()

    def _populate_fonts(self):
        self._font_list = _find_system_fonts()
        names = ["Default"] + [name for name, _ in self._font_list]
        self.font_type_model.splice(0, self.font_type_model.get_n_items(),
                                    [Gtk.StringObject.new(n) for n in names])

    # ── state/touchscreen callbacks (existing) ────────────────────────────────

    def on_state_switch(self, *args):
        visible_child = gl.app.main_win.leftArea.deck_stack.get_visible_child()
        if visible_child is None:
            return
        controller = visible_child.deck_controller
        if controller is None:
            return
        state = self.state_switcher.get_selected_state()
        for t in controller.touchscreens:
            if t.identifier == self.sidebar.active_identifier:
                t.set_state(state, update_sidebar=True)
                break

    def on_add_new_state(self, state):
        controller = gl.app.main_win.get_active_controller()
        if controller is None:
            return
        for t in controller.touchscreens:
            if t.identifier == self.sidebar.active_identifier:
                t.add_new_state()
                self.remove_state_button.set_visible(self.state_switcher.get_n_states() > 1)
                break

    def on_remove_state(self, button):
        if self.state_switcher.get_n_states() <= 1:
            return
        controller = gl.app.main_win.get_active_controller()
        if controller is None:
            return
        active_state = self.state_switcher.get_selected_state()
        for t in controller.touchscreens:
            if t.identifier == self.sidebar.active_identifier:
                t.remove_state(active_state)
                break
        self.remove_state_button.set_visible(self.state_switcher.get_n_states() > 1)

    # ── text mode callbacks ───────────────────────────────────────────────────

    _TEXT_MODE_MAP = {0: None, 1: "clock", 2: "date", 3: "datetime", 4: "custom"}
    _TEXT_MODE_REVERSE = {v: k for k, v in _TEXT_MODE_MAP.items()}

    def on_text_mode_changed(self, row, _param):
        controller, page, ident = self._get_screen_config()
        if page is None:
            return
        selected = row.get_selected()
        mode = self._TEXT_MODE_MAP.get(selected)
        is_custom = (selected == 4)
        self.custom_text_row.set_visible(is_custom)
        if mode is None:
            page.dict[ident.input_type][ident.json_identifier].pop("text_mode", None)
        elif is_custom:
            custom = self.custom_text_row.get_text()
            page.dict[ident.input_type][ident.json_identifier]["text_mode"] = custom if custom else ""
        else:
            page.dict[ident.input_type][ident.json_identifier]["text_mode"] = mode
        page.save()
        self._apply_screen_update(controller, ident)

    def on_custom_text_changed(self, entry):
        controller, page, ident = self._get_screen_config()
        if page is None:
            return
        page.dict[ident.input_type][ident.json_identifier]["text_mode"] = entry.get_text()
        page.save()
        self._apply_screen_update(controller, ident)

    # ── font callbacks ────────────────────────────────────────────────────────

    def on_font_type_changed(self, row, _param):
        controller, page, ident = self._get_screen_config()
        if page is None:
            return
        idx = row.get_selected()
        path = self._font_list[idx - 1][1] if idx > 0 else None
        cfg = page.dict[ident.input_type][ident.json_identifier].setdefault("font", {})
        if path:
            cfg["path"] = path
        else:
            cfg.pop("path", None)
        page.save()
        self._apply_screen_update(controller, ident)

    def on_font_size_changed(self, row, _param):
        controller, page, ident = self._get_screen_config()
        if page is None:
            return
        if self.font_auto_size_row.get_active():
            return
        self._save_font(page, ident, size=int(row.get_value()))
        self._apply_screen_update(controller, ident)

    def on_font_auto_size_changed(self, row, _param):
        controller, page, ident = self._get_screen_config()
        if page is None:
            return
        auto = row.get_active()
        self.font_size_row.set_sensitive(not auto)
        cfg = page.dict[ident.input_type][ident.json_identifier].setdefault("font", {})
        if auto:
            cfg.pop("size", None)
        else:
            cfg["size"] = int(self.font_size_row.get_value())
        page.save()
        self._apply_screen_update(controller, ident)

    def on_font_color_changed(self, button, _param):
        controller, page, ident = self._get_screen_config()
        if page is None:
            return
        rgba = button.get_rgba()
        color = [int(rgba.red * 255), int(rgba.green * 255), int(rgba.blue * 255)]
        self._save_font(page, ident, color=color)
        self._apply_screen_update(controller, ident)

    # ── load ──────────────────────────────────────────────────────────────────

    def load_for_identifier(self, identifier, state):
        self.sidebar.active_identifier = identifier

        controller = gl.app.main_win.get_active_controller()
        if controller is None:
            return

        controller_input = controller.get_input(identifier)

        if isinstance(identifier, Input.Screen):
            self.state_switcher.set_visible(True)
            self.action_manager_group.set_visible(True)
            self.text_mode_group.set_visible(True)
            self.font_group.set_visible(True)
            self.state_switcher.load_for_identifier(identifier, state)
            controller_input.set_state(state, update_sidebar=False)
            self.remove_state_button.set_visible(self.state_switcher.get_n_states() > 1)
            self.action_manager.load_for_identifier(identifier, state)

            # text mode
            current_mode = controller_input.get_text_mode() if controller_input else None
            known_modes = {None, "clock", "date", "datetime"}
            is_custom = current_mode is not None and current_mode not in known_modes
            selected_index = 4 if is_custom else self._TEXT_MODE_REVERSE.get(current_mode, 0)
            self.text_mode_row.handler_block_by_func(self.on_text_mode_changed)
            self.text_mode_row.set_selected(selected_index)
            self.text_mode_row.handler_unblock_by_func(self.on_text_mode_changed)
            self.custom_text_row.set_visible(is_custom)
            if is_custom:
                self.custom_text_row.handler_block_by_func(self.on_custom_text_changed)
                self.custom_text_row.set_text(current_mode)
                self.custom_text_row.handler_unblock_by_func(self.on_custom_text_changed)

            # font settings
            self._populate_fonts()
            font_cfg = controller_input.get_font_settings() if controller_input else {}

            saved_path = font_cfg.get("path")
            font_idx = 0
            if saved_path:
                for i, (_, p) in enumerate(self._font_list):
                    if p == saved_path:
                        font_idx = i + 1
                        break
            self.font_type_row.handler_block_by_func(self.on_font_type_changed)
            self.font_type_row.set_selected(font_idx)
            self.font_type_row.handler_unblock_by_func(self.on_font_type_changed)

            manual_size = font_cfg.get("size")
            auto = manual_size is None
            self.font_auto_size_row.handler_block_by_func(self.on_font_auto_size_changed)
            self.font_auto_size_row.set_active(auto)
            self.font_auto_size_row.handler_unblock_by_func(self.on_font_auto_size_changed)
            self.font_size_row.set_sensitive(not auto)
            self.font_size_row.handler_block_by_func(self.on_font_size_changed)
            self.font_size_row.set_value(manual_size or 30)
            self.font_size_row.handler_unblock_by_func(self.on_font_size_changed)

            color = font_cfg.get("color", [255, 255, 255])
            rgba = Gdk.RGBA()
            rgba.red, rgba.green, rgba.blue, rgba.alpha = color[0]/255, color[1]/255, color[2]/255, 1.0
            self.font_color_button.handler_block_by_func(self.on_font_color_changed)
            self.font_color_button.set_rgba(rgba)
            self.font_color_button.handler_unblock_by_func(self.on_font_color_changed)

        else:
            self.state_switcher.set_visible(True)
            self.text_mode_group.set_visible(False)
            self.font_group.set_visible(False)
            self.action_manager_group.set_visible(True)
            self.state_switcher.load_for_identifier(identifier, state)
            controller_input.set_state(state, update_sidebar=False)
            self.remove_state_button.set_visible(self.state_switcher.get_n_states() > 1)
            self.action_manager.load_for_identifier(identifier, state)

        self.background_editor.load_for_identifier(identifier, state)
