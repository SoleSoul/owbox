# brightness.py for owbox-settings
# Copyright (c) 2026 owbox contributors
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

"""A monitor's brightness, through owbox-brightness (a laptop's backlight,
or DDC/CI).  It isn't kept in rc.xml: the monitors and the system keep it."""

import os
import shutil
from gettext import gettext as _

import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

from .widgets import label  # noqa: E402


def script():
    """owbox-brightness, the source tree's or installed"""
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                        "..", "data", "owbox-brightness")
    return here if os.path.exists(here) else shutil.which("owbox-brightness")


# owbox-brightness's exit status when it can't set a monitor's brightness
# (3, a screen with nothing to set, hides the row)
REASONS = {
    4: _("Install ddcutil to set the brightness of external monitors."),
    5: _("The monitor doesn't answer DDC/CI. It may need turning on in the "
         "monitor's own menu."),
    6: _("ddcutil can't open the I²C devices: the i2c-dev kernel module "
         "needs loading (restarting the computer after installing ddcutil "
         "does it)."),
}


class BrightnessRow(Gtk.Box):
    """A row with a slider, filled in when the brightness has been read
    (DDC/CI takes a while)"""

    def __init__(self, output):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.output = output
        self.set_margin_top(6)
        self.set_margin_bottom(6)
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        texts.set_hexpand(True)
        texts.append(label(_("Brightness")))
        self.note = label("", css="dim-label")
        self.note.set_visible(False)
        texts.append(self.note)
        self.append(texts)
        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,
                                              0, 100, 5)
        self.scale.set_size_request(220, -1)
        self.scale.set_draw_value(True)
        self.scale.set_format_value_func(lambda s, v: "%d%%" % v)
        self.scale.set_valign(Gtk.Align.CENTER)
        self.scale.set_visible(False)
        self.append(self.scale)
        # the value being set, and the next one when the slider moves
        # meanwhile
        self.setting = None
        self.pending = None
        self.run(["get", output], self.got)

    def run(self, args, done):
        path = script()
        if not path:
            self.unavailable(None)
            return
        try:
            p = Gio.Subprocess.new([path] + args,
                                   Gio.SubprocessFlags.STDOUT_PIPE |
                                   Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error:
            self.unavailable(None)
            return
        p.communicate_utf8_async(None, None, done)

    def got(self, p, res):
        try:
            ok, out, err = p.communicate_utf8_finish(res)
        except GLib.Error:
            out = ""
        if not p.get_successful() or not out.strip().isdigit():
            self.unavailable(p.get_exit_status() if p.get_if_exited()
                             else None)
            return
        value = int(out)
        self.scale.set_value(value)
        self.scale.set_visible(True)
        self.scale.connect("value-changed", self.on_changed)

    def unavailable(self, status):
        if status == 3:
            self.set_visible(False)
            return
        self.note.set_label(REASONS.get(status, _("The brightness can't be "
                                                  "read.")))
        self.note.set_visible(True)

    def on_changed(self, scale):
        value = int(round(scale.get_value()))
        if self.setting is not None:
            self.pending = value
            return
        self.setting = value
        self.run(["set", self.output, str(value)], self.was_set)

    def was_set(self, p, res):
        try:
            p.communicate_utf8_finish(res)
        except GLib.Error:
            pass
        self.setting = None
        if self.pending is not None:
            value, self.pending = self.pending, None
            self.setting = value
            self.run(["set", self.output, str(value)], self.was_set)
