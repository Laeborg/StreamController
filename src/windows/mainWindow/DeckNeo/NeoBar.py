"""
Author: Core447
Year: 2024

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
any later version.

This programm comes with ABSOLUTELY NO WARRANTY!

You should have received a copy of the GNU General Public License
along with this program. If not, see <https://www.gnu.org/licenses/>.
"""
import gi
from loguru import logger as log
from PIL import Image

from src.backend.DeckManagement.InputIdentifier import Input
from src.backend.DeckManagement.ImageHelpers import image2pixbuf
from src.backend.DeckManagement.HelperMethods import recursive_hasattr

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

import globals as gl
from gi.repository import Gtk, Adw, Gdk, GLib, Gio
import cairo

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from src.windows.mainWindow.elements.PageSettingsPage import PageSettingsPage


class NeoBar(Gtk.Box):
    """Horizontal bar showing the two Neo touch keys and the activity display strip."""

    def __init__(self, page_settings_page: "PageSettingsPage", **kwargs):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, homogeneous=False,
                         halign=Gtk.Align.CENTER, spacing=4, **kwargs)
        self.page_settings_page = page_settings_page
        self.deck_controller = page_settings_page.deck_controller

        self.touch_key_buttons: list[NeoTouchKeyButton] = []
        self.build()
        self.connect("map", self.on_map)

    def build(self):
        n_touch_keys = self.deck_controller.deck.touch_key_count()

        left_index = 0
        right_index = 1 if n_touch_keys > 1 else None

        self.left_button = NeoTouchKeyButton(self, Input.TouchKey(str(left_index)))
        self.touch_key_buttons.append(self.left_button)
        self.append(self.left_button)

        self.screen_image = NeoScreenImage(self, Input.Screen("sd-neo"))
        self.screen_image.set_margin_start(6)
        self.screen_image.set_margin_end(6)
        self.append(self.screen_image)

        if right_index is not None:
            self.right_button = NeoTouchKeyButton(self, Input.TouchKey(str(right_index)))
            self.touch_key_buttons.append(self.right_button)
            self.append(self.right_button)
        else:
            self.right_button = None

    def on_map(self, widget):
        self.load_from_changes()
        self.reload_touch_key_colors()

    def reload_touch_key_colors(self) -> None:
        for btn in self.touch_key_buttons:
            controller_input = self.deck_controller.get_input(btn.identifier)
            if controller_input:
                btn.update_color(controller_input.get_active_state().get_color())

    def load_from_changes(self) -> None:
        if not hasattr(self.deck_controller, "ui_image_changes_while_hidden"):
            return
        tasks = self.deck_controller.ui_image_changes_while_hidden

        for btn in self.touch_key_buttons:
            if btn.identifier in tasks:
                tasks.pop(btn.identifier)
                controller_input = self.deck_controller.get_input(btn.identifier)
                if controller_input:
                    btn.update_color(controller_input.get_active_state().get_color())

        screen_ident = Input.Screen("sd-neo")
        if screen_ident in tasks:
            image = tasks.pop(screen_ident)
            if image is not None:
                self.screen_image.set_image(image)

    def update_touch_key(self, index: int, color: tuple):
        for btn in self.touch_key_buttons:
            if btn.identifier.index == index:
                btn.update_color(color)
                break


class NeoTouchKeyButton(Gtk.Frame):
    """Clickable button representing one Neo soft touch key as a horizontal light bar."""

    BAR_WIDTH = 60
    BAR_HEIGHT = 12

    def __init__(self, neo_bar: NeoBar, identifier: "Input.TouchKey", **kwargs):
        super().__init__(**kwargs)
        self.neo_bar = neo_bar
        self.identifier = identifier
        self._color = (0, 0, 0)

        self.set_css_classes(["key-button-frame-hidden"])
        self.set_halign(Gtk.Align.CENTER)
        self.set_valign(Gtk.Align.CENTER)

        self.drawing_area = Gtk.DrawingArea()
        self.drawing_area.set_size_request(self.BAR_WIDTH, self.BAR_HEIGHT)
        self.drawing_area.set_draw_func(self._draw)
        self.drawing_area.set_focusable(True)
        self.set_child(self.drawing_area)

        focus_controller = Gtk.EventControllerFocus()
        self.drawing_area.add_controller(focus_controller)
        focus_controller.connect("enter", self.on_focus_in)

        self.click_ctrl = Gtk.GestureClick.new()
        self.click_ctrl.connect("pressed", self.on_click)
        self.click_ctrl.set_button(0)
        self.drawing_area.add_controller(self.click_ctrl)

        self.set_focus_child(self.drawing_area)

    def _draw(self, area, cr, width, height):
        import math
        r, g, b = (c / 255.0 for c in self._color)
        radius = height / 2
        cr.new_sub_path()
        cr.arc(width - radius, radius, radius, -math.pi / 2, math.pi / 2)
        cr.arc(radius, radius, radius, math.pi / 2, 3 * math.pi / 2)
        cr.close_path()
        cr.set_source_rgb(r, g, b)
        cr.fill()

    def update_color(self, color: tuple):
        self._color = tuple(color[:3])
        self.drawing_area.queue_draw()

    def on_focus_in(self, *args):
        self.set_border_active(True)

    def set_border_active(self, active: bool):
        deck_config = self.neo_bar.page_settings_page.deck_config
        if active:
            if deck_config.active_widget not in [self, None]:
                deck_config.active_widget.set_border_active(False)
            deck_config.active_widget = self
            self.set_css_classes(["key-button-frame"])
        else:
            self.set_css_classes(["key-button-frame-hidden"])
            deck_config.active_widget = None

    def on_click(self, gesture, n_press, x, y):
        if gesture.get_current_button() == 1 and n_press == 1:
            self.drawing_area.grab_focus()
            controller_input = self.neo_bar.deck_controller.get_input(self.identifier)
            if controller_input is None:
                return
            state = controller_input.get_active_state().state
            gl.app.main_win.sidebar.load_for_identifier(self.identifier, state)


class NeoScreenImage(Gtk.Frame):
    """Displays the Neo activity display strip image (248x58)."""

    def __init__(self, neo_bar: NeoBar, identifier: "Input.Screen", **kwargs):
        super().__init__(**kwargs)
        self.neo_bar = neo_bar
        self.identifier = identifier

        self.set_css_classes(["key-button-frame-hidden"])
        self.set_halign(Gtk.Align.CENTER)
        self.set_hexpand(True)

        self.picture = Gtk.Picture(
            keep_aspect_ratio=True,
            can_shrink=True,
            content_fit=Gtk.ContentFit.SCALE_DOWN,
            halign=Gtk.Align.CENTER,
            hexpand=False,
            width_request=80,
            height_request=20,
            valign=Gtk.Align.CENTER,
            vexpand=False,
        )
        self.set_child(self.picture)

        focus_controller = Gtk.EventControllerFocus()
        self.picture.add_controller(focus_controller)
        focus_controller.connect("enter", self.on_focus_in)

        self.click_ctrl = Gtk.GestureClick.new()
        self.click_ctrl.connect("pressed", self.on_click)
        self.click_ctrl.set_button(0)
        self.picture.add_controller(self.click_ctrl)

        self.set_focus_child(self.picture)
        self.picture.set_focusable(True)

        self.latest_task_id: int = None
        self.on_map_tasks: list = []
        self.picture.connect("map", self.on_map)

        self.set_image(Image.new("RGBA", (248, 58), (0, 0, 0, 0)))

    def on_map(self, *args):
        for task in self.on_map_tasks:
            task()
        self.on_map_tasks.clear()

    def set_image(self, image: Image.Image):
        if not self.picture.get_mapped():
            self.on_map_tasks = [lambda: self.set_image(image)]
            return

        thumbnail = image.copy()
        thumbnail.thumbnail((248, 58))
        pixbuf = image2pixbuf(thumbnail.convert("RGBA"), force_transparency=True)
        task_id = (self.latest_task_id or 0) + 1
        self.latest_task_id = task_id
        GLib.idle_add(self._set_pixbuf, pixbuf, task_id, priority=GLib.PRIORITY_HIGH)
        thumbnail.close()

    def _set_pixbuf(self, pixbuf, task_id: int):
        if task_id != self.latest_task_id:
            return
        self.picture.set_pixbuf(pixbuf)
        del pixbuf

    def on_focus_in(self, *args):
        self.set_border_active(True)

    def set_border_active(self, active: bool):
        deck_config = self.neo_bar.page_settings_page.deck_config
        if active:
            if deck_config.active_widget not in [self, None]:
                deck_config.active_widget.set_border_active(False)
            deck_config.active_widget = self
            self.set_css_classes(["key-button-frame"])
        else:
            self.set_css_classes(["key-button-frame-hidden"])
            deck_config.active_widget = None

    def on_click(self, gesture, n_press, x, y):
        if gesture.get_current_button() == 1 and n_press == 1:
            self.picture.grab_focus()
            controller_input = self.neo_bar.deck_controller.get_input(self.identifier)
            if controller_input is None:
                return
            state = controller_input.get_active_state().state
            gl.app.main_win.sidebar.load_for_identifier(self.identifier, state)
