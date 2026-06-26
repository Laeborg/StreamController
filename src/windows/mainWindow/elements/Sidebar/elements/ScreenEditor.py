from gi.repository import Gtk, Adw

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

class ScreenEditor(Gtk.ScrolledWindow):
    def __init__(self, sidebar: "Sidebar"):
        self.sidebar = sidebar
        super().__init__(hexpand=True, vexpand=True)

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

        self.background_editor = BackgroundEditor(self.sidebar, margin_top=25)
        self.main_box.append(self.background_editor)

        self.action_manager_group = Adw.PreferencesGroup(title="Actions")
        self.main_box.append(self.action_manager_group)

        self.action_manager = ActionManager(self.sidebar)
        self.action_manager_group.add(self.action_manager)

        self.remove_state_button = Gtk.Button(label="Remove State", css_classes=["destructive-action"], margin_top=15, margin_bottom=15, margin_start=15, margin_end=15)
        self.remove_state_button.connect("clicked", self.on_remove_state)
        self.main_box.append(self.remove_state_button)


    def on_state_switch(self, *args):
        state = self.state_switcher.get_selected_state()
        # self.sidebar.active_state = self.state_switcher.get_selected_state()

        visible_child = gl.app.main_win.leftArea.deck_stack.get_visible_child()
        if visible_child is None:
            return
        controller = visible_child.deck_controller
        if controller is None:
            return
        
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


    _TEXT_MODE_MAP = {0: None, 1: "clock", 2: "date", 3: "datetime", 4: "custom"}
    _TEXT_MODE_REVERSE = {v: k for k, v in _TEXT_MODE_MAP.items()}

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

    def _apply_screen_update(self, controller, ident, text_mode):
        screen = controller.get_input(ident)
        if screen:
            screen.update()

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
        self._apply_screen_update(controller, ident, mode)

    def on_custom_text_changed(self, entry):
        controller, page, ident = self._get_screen_config()
        if page is None:
            return
        text = entry.get_text()
        page.dict[ident.input_type][ident.json_identifier]["text_mode"] = text
        page.save()
        self._apply_screen_update(controller, ident, text)

    def load_for_identifier(self, identifier, state):
        self.sidebar.active_identifier = identifier

        controller = gl.app.main_win.get_active_controller()
        if controller is None:
            return

        from src.backend.DeckManagement.InputIdentifier import Input

        controller_input = controller.get_input(identifier)

        if isinstance(identifier, Input.Screen):
            self.state_switcher.set_visible(True)
            self.action_manager_group.set_visible(True)
            self.text_mode_group.set_visible(True)
            self.state_switcher.load_for_identifier(identifier, state)
            controller_input.set_state(state, update_sidebar=False)
            self.remove_state_button.set_visible(self.state_switcher.get_n_states() > 1)
            self.action_manager.load_for_identifier(identifier, state)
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
        else:
            self.state_switcher.set_visible(True)
            self.text_mode_group.set_visible(False)
            self.action_manager_group.set_visible(True)
            self.state_switcher.load_for_identifier(identifier, state)
            controller_input.set_state(state, update_sidebar=False)
            self.remove_state_button.set_visible(self.state_switcher.get_n_states() > 1)
            self.action_manager.load_for_identifier(identifier, state)

        self.background_editor.load_for_identifier(identifier, state)
