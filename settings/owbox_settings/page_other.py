# page_other.py for owbox-settings
# Copyright (c) 2026 owbox contributors
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

"""The Other Settings page: the settings that programs made for them do
better, opened from here, or named to install.  They are the ones
docs/GUIDE.md recommends: keep the two in step."""

import os
import shlex
import shutil
import subprocess
from gettext import gettext as _

import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

from .widgets import label, page_box  # noqa: E402

# (title, what it's for, [(command, package)], only when this is installed)
# The first program installed is offered, else the first is named.
OTHER_SETTINGS = [
    (_("Network"), _("Wi-Fi, wired and VPN connections"),
     [("nm-connection-editor", "network-manager-applet"),
      ("iwgtk", "iwgtk")], None),
    (_("Bluetooth"), _("Pairing and connecting devices"),
     [("blueman-manager", "blueman")], None),
    (_("Printers"), _("Adding printers, and their options"),
     [("system-config-printer", "system-config-printer")], None),
    (_("Camera"), _("Exposure, white balance, focus and the like"),
     [("cameractrlsgtk4", "cameractrls"), ("guvcview", "guvcview")], None),
    (_("Firmware updates"), _("Updates for the computer's and devices' "
                              "firmware"),
     [("gnome-firmware", "gnome-firmware")], None),
    (_("Passwords and keys"), _("The keyring's passwords, and SSH and PGP "
                                "keys"),
     [("seahorse", "seahorse")], None),
    (_("Input method"), _("Typing languages such as Chinese or Japanese"),
     [("fcitx5-config-qt", "fcitx5-configtool")], "fcitx5"),
]


def find_program(programs):
    """The first of [(command, package)] that is installed, with its
    application (desktop file) if it has one: (command, package, app or
    None), or None"""
    for command, package in programs:
        if shutil.which(command):
            return command, package, application_of(command)
    return None


def application_of(command):
    """The application that runs a command, for its name and icon"""
    for app in Gio.AppInfo.get_all():
        line = app.get_commandline() or ""
        try:
            words = shlex.split(line)
        except ValueError:
            continue
        if words and os.path.basename(words[0]) == command:
            return app
    return None


class OtherPages:
    """The Other Settings page"""

    def page_other(self):
        scroll, box = page_box()
        intro = label(_("These settings are left to programs made for "
                        "them."), css="dim-label")
        intro.set_margin_top(12)
        intro.set_margin_bottom(6)
        box.append(intro)
        for title, text, programs, needs in OTHER_SETTINGS:
            if needs and not shutil.which(needs):
                continue
            box.append(self.other_row(title, text, programs))
        return scroll

    def other_row(self, title, text, programs):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.set_margin_top(6)
        row.set_margin_bottom(6)
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        texts.set_hexpand(True)
        texts.append(label(title))
        texts.append(label(text, css="dim-label"))
        row.append(texts)

        found = find_program(programs)
        if found:
            command, package, app = found
            name = app.get_name() if app else command
            button = Gtk.Button(valign=Gtk.Align.CENTER)
            content = Gtk.Box(spacing=6)
            if app and app.get_icon():
                content.append(Gtk.Image(gicon=app.get_icon()))
            content.append(Gtk.Label(label=_("Open %s") % name))
            button.set_child(content)
            button.connect("clicked", lambda b: self.other_open(command,
                                                                app))
            row.append(button)
        else:
            names = [p[1] for p in programs]
            hint = _("Install %s") % names[0]
            if len(names) > 1:
                hint += "\n" + _("or %s") % ", ".join(names[1:])
            note = label(hint, xalign=1.0, css="dim-label")
            note.set_wrap(False)
            note.set_justify(Gtk.Justification.RIGHT)
            note.set_valign(Gtk.Align.CENTER)
            note.set_selectable(True)
            row.append(note)
        return row

    def other_open(self, command, app):
        if app:
            try:
                app.launch([], self.get_display().get_app_launch_context())
                return
            except GLib.Error:
                pass
        try:
            subprocess.Popen([command], start_new_session=True)
        except OSError as e:
            self.error(_("Unable to run %s: %s") % (command, e))
