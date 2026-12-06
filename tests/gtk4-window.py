#!/usr/bin/env python3
"""A GTK 4 window with its own titlebar (client-side decorations), for the
smoke test.

    tests/gtk4-window.py TITLE
"""
import sys

import gi
gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

loop = GLib.MainLoop()
window = Gtk.Window(title=sys.argv[1] if len(sys.argv) > 1 else "gtk4")
window.set_titlebar(Gtk.HeaderBar())
window.set_default_size(400, 300)
window.connect("close-request", lambda w: loop.quit() or False)
window.present()
loop.run()
