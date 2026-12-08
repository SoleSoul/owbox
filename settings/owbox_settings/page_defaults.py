# page_defaults.py for owbox-settings
# Copyright (c) 2026 owbox contributors
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

"""The Default Applications page: the applications that open links,
folders and files, and the terminal (defaultapps.py)."""

import os
import shutil
from gettext import gettext as _

import gi
gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from . import defaultapps  # noqa: E402
from .widgets import label, page_box  # noqa: E402


class DefaultRow:
    """A category's row: its title, a note, and the applications to choose
    from"""

    def __init__(self, window, name, title, mime, others):
        self.window = window
        self.name = name
        self.mime = mime
        self.others = others
        self.apps = []
        self.first = 0      # the items before the applications
        self.names = None
        self.updating = False

        self.box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,
                           spacing=12)
        self.box.set_margin_top(6)
        self.box.set_margin_bottom(6)
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        texts.set_hexpand(True)
        texts.set_valign(Gtk.Align.CENTER)
        texts.append(label(title))
        self.note = label("", css="dim-label")
        texts.append(self.note)
        self.box.append(texts)
        self.choice = Gtk.DropDown(valign=Gtk.Align.CENTER)
        self.choice.connect("notify::selected", self.on_selected)
        self.box.append(self.choice)
        self.none = label(_("None installed"), xalign=1.0, css="dim-label")
        self.none.set_wrap(False)
        self.none.set_valign(Gtk.Align.CENTER)
        self.box.append(self.none)

    def update(self):
        """Show the applications and the current one, as they are now"""
        if self.mime:
            self.apps = defaultapps.applications_for(self.mime)
            current = defaultapps.default_for(self.mime)
            missing = defaultapps.missing_default(self.mime)
            notes = []
            if missing:
                notes.append(_("%s, set as the default, isn't installed") %
                             missing)
            first = []
            if current and current.get_id() not in [a.get_id()
                                                    for a in self.apps]:
                # one for a parent type: a text editor for text/calendar
                notes.append(_("%s opens them, but isn't made for them") %
                             current.get_name())
                first = [current.get_name()]
            elif not current:
                first = [_("None")]
            note = "\n".join(notes)
        else:
            self.apps = defaultapps.terminals()
            current = defaultapps.chosen_terminal()
            env = os.environ.get("TERMINAL")
            notes = []
            if env:
                notes.append(_("TERMINAL=%s is set, owbox runs it instead") %
                             env)
            # GLib looks for it first, before a list of terminals that
            # leaves many out (foot): without it, GTK applications such as
            # Thunar may find none
            if not shutil.which("xdg-terminal-exec"):
                notes.append(_("Install xdg-terminal-exec for GTK "
                               "applications to use it too"))
            note = "\n".join(notes)
            # until one is chosen, xdg-terminal-exec and owbox-terminal
            # take the first one they find
            first = [] if current else [_("The first one found")]
        self.first = len(first)
        ids = [a.get_id() for a in self.apps]
        current_id = current.get_id() if current else None

        names = first + [a.get_name() for a in self.apps]
        self.updating = True
        if names != self.names:
            self.names = names
            self.choice.set_model(Gtk.StringList.new(names))
        self.choice.set_selected(len(first) + ids.index(current_id)
                                 if current_id in ids else 0)
        self.updating = False
        self.choice.set_visible(bool(self.apps))
        self.none.set_visible(not self.apps)
        self.note.set_label(note)
        self.note.set_visible(bool(note))
        return False

    def on_selected(self, dd, pspec):
        if self.updating:
            return
        i = dd.get_selected() - self.first
        if i < 0 or i >= len(self.apps):
            return
        app = self.apps[i]
        try:
            if self.mime:
                defaultapps.set_default(app, self.mime, self.others)
                now = defaultapps.default_for(self.mime)
                if not now or now.get_id() != app.get_id():
                    self.window.error(
                        _("%s chooses another application, which comes "
                          "first: change it there") %
                        defaultapps.default_source(self.mime))
            else:
                defaultapps.set_terminal(app.get_id())
        except (GLib.Error, OSError) as e:
            self.window.error(_("Unable to make %s the default: %s") %
                              (app.get_name(), e))
        # not while the list that chose it is still busy: replacing its
        # model there makes GTK loop
        GLib.idle_add(self.update)



class DefaultsPages:
    """The Default Applications page"""

    def page_defaults(self):
        scroll, box = page_box()
        intro = label(_("The applications that open links, folders and "
                        "files, for all applications."), css="dim-label")
        intro.set_margin_top(12)
        intro.set_margin_bottom(6)
        box.append(intro)
        rows = []
        for name, title, mime, others in defaultapps.CATEGORIES:
            r = DefaultRow(self, name, title, mime, others)
            rows.append(r)
            box.append(r.box)
        self.default_rows = rows

        # they may have been changed elsewhere since the page was shown
        def update(*args):
            for r in rows:
                r.update()
        scroll.connect("map", update)
        update()
        return scroll
