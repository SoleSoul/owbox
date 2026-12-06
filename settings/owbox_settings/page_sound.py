# page_sound.py for owbox-settings
# Copyright (c) 2026 owbox contributors
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

"""The Sound page: the output and input devices, their volume, and the
input's level.  It follows changes made elsewhere (the volume keys, a
headset plugged in) through `pactl subscribe`."""

import math
import shutil
import subprocess
import time
from array import array
from gettext import gettext as _

import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

from . import sound  # noqa: E402
from .widgets import label, row, section, page_box  # noqa: E402

# the input's level: how many samples a second, read how often
LEVEL_RATE = 8000
LEVEL_CHUNK = LEVEL_RATE // 20 * 2


class SoundControls:
    """The rows of an output or an input"""

    def __init__(self, page, kind, box):
        self.page, self.kind = page, kind
        self.devs, self.choices, self.default = [], [], None
        self.updating = False
        # when the user last moved the slider: changes reported meanwhile
        # are their own, and mustn't move it back
        self.touched = 0

        self.model = Gtk.StringList()
        self.dropdown = Gtk.DropDown(model=self.model)
        self.dropdown.connect("notify::selected", self.on_chosen)
        box.append(row(_("Output device") if kind == "sink"
                       else _("Input device"), self.dropdown))

        vol = Gtk.Box(spacing=6)
        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,
                                              0, 100, 5)
        self.scale.set_size_request(220, -1)
        self.scale.set_draw_value(True)
        self.scale.set_format_value_func(lambda s, v: "%d%%" % v)
        self.scale.connect("value-changed", self.on_volume)
        vol.append(self.scale)
        self.mute = Gtk.ToggleButton(
            icon_name="audio-volume-muted-symbolic" if kind == "sink"
            else "microphone-disabled-symbolic",
            tooltip_text=_("Mute"), valign=Gtk.Align.CENTER)
        self.mute.connect("toggled", self.on_mute)
        vol.append(self.mute)
        box.append(row(_("Volume"), vol))

        self.level = None
        if kind == "source":
            self.level = Gtk.LevelBar(min_value=0, max_value=1,
                                      valign=Gtk.Align.CENTER)
            self.level.set_size_request(220, -1)
            box.append(row(_("Input level"), self.level,
                           _("Speak to check that it hears you")))

    def default_dev(self):
        name = self.default
        return next((d for d in self.devs if d["name"] == name), None)

    def update(self):
        """Read the devices again, and show them"""
        self.devs = sound.devices(self.kind)
        self.default = sound.default(self.kind)
        choices = sound.choices(self.devs)
        self.updating = True
        if [c[2] for c in choices] != [c[2] for c in self.choices]:
            self.model.splice(0, self.model.get_n_items(),
                              [c[2] for c in choices])
        self.choices = choices
        i = sound.current_choice(self.devs, choices, self.default)
        self.dropdown.set_selected(Gtk.INVALID_LIST_POSITION if i is None
                                   else i)
        dev = self.default_dev()
        self.scale.set_sensitive(dev is not None)
        self.mute.set_sensitive(dev is not None)
        if dev:
            if time.monotonic() - self.touched > 1:
                value = sound.percent(dev)
                # louder than 100% (set elsewhere) stays possible
                self.scale.set_range(0, max(100, value))
                self.scale.set_value(value)
            self.mute.set_active(dev["mute"])
        self.updating = False

    def on_chosen(self, dd, pspec):
        i = dd.get_selected()
        if self.updating or i >= len(self.choices):
            return
        name, port, text = self.choices[i]
        self.page.sound_call(sound.choose, self.kind, name, port)

    def on_volume(self, scale):
        dev = self.default_dev()
        if self.updating or not dev:
            return
        self.touched = time.monotonic()
        self.page.sound_call(sound.set_volume, self.kind, dev,
                             int(round(scale.get_value())))

    def on_mute(self, button):
        dev = self.default_dev()
        if self.updating or not dev:
            return
        self.page.sound_call(sound.set_mute, self.kind, dev["name"],
                             button.get_active())


class SoundPages:
    """The Sound page"""

    def page_sound(self):
        scroll, box = page_box()
        self.sound_note = label("", css="dim-label")
        self.sound_note.set_margin_top(12)
        box.append(self.sound_note)
        self.sound_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(self.sound_box)
        self.sound_box.append(section(_("Output")))
        self.sound_out = SoundControls(self, "sink", self.sound_box)
        self.sound_box.append(section(_("Input")))
        self.sound_in = SoundControls(self, "source", self.sound_box)

        mixer = next((m for m in ("pavucontrol", "pwvucontrol")
                      if shutil.which(m)), None)
        if mixer:
            self.sound_box.append(section(_("More")))
            button = Gtk.Button(label=_("Open %s") % mixer)
            button.connect("clicked", lambda b: subprocess.Popen(
                [mixer], start_new_session=True))
            self.sound_box.append(row(
                _("Each application's volume, and the devices' profiles"),
                button))

        self.sound_events = None
        self.sound_refresh_id = 0
        self.sound_meter = None
        self.sound_meter_device = None
        self.sound_refresh()
        self.sound_subscribe()
        scroll.connect("map", lambda w: self.sound_shown())
        scroll.connect("unmap", lambda w: self.sound_meter_stop())
        self.connect("destroy", lambda w: self.sound_stop())
        return scroll

    def sound_shown(self):
        """The page shows: it may have missed changes while the sound server
        was away"""
        if not self.sound_events:
            self.sound_refresh()
            self.sound_subscribe()
        self.sound_meter_start()

    def sound_refresh(self):
        self.sound_refresh_id = 0
        try:
            self.sound_out.update()
            self.sound_in.update()
        except sound.Unavailable:
            self.sound_box.set_visible(False)
            if not shutil.which("pactl"):
                text = _("Install pactl (libpulse) to set the sound here.")
            else:
                text = _("No sound server answers: PipeWire (with "
                         "pipewire-pulse) or PulseAudio needs to be "
                         "running.")
            self.sound_note.set_label(text)
            self.sound_note.set_visible(True)
            return False
        self.sound_box.set_visible(True)
        self.sound_note.set_visible(False)
        if self.sound_meter and \
                self.sound_meter_device != self.sound_in.default:
            self.sound_meter_stop()
            self.sound_meter_start()
        return False

    def sound_call(self, func, *args):
        """Change something, then show what the sound server made of it"""
        try:
            func(*args)
        except sound.Unavailable:
            pass
        self.sound_queue_refresh()

    def sound_queue_refresh(self):
        if not self.sound_refresh_id:
            self.sound_refresh_id = GLib.timeout_add(100,
                                                     self.sound_refresh)

    # ---- changes made elsewhere ----

    def sound_subscribe(self):
        if not shutil.which("pactl"):
            return
        try:
            self.sound_events = Gio.Subprocess.new(
                ["pactl", "subscribe"], Gio.SubprocessFlags.STDOUT_PIPE |
                Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error:
            return
        stream = Gio.DataInputStream.new(self.sound_events.get_stdout_pipe())
        stream.read_line_async(GLib.PRIORITY_DEFAULT, None,
                               self.sound_event, None)

    def sound_event(self, stream, res, data):
        try:
            line, length = stream.read_line_finish_utf8(res)
        except GLib.Error:
            line = None
        if line is None:
            # the server went away: show it, and listen when it's back
            self.sound_events = None
            self.sound_queue_refresh()
            return
        # "Event 'change' on sink #56"
        if any(" on %s" % w in line for w in ("sink", "source", "server",
                                              "card")) and \
                " on sink-input" not in line and \
                " on source-output" not in line:
            self.sound_queue_refresh()
        stream.read_line_async(GLib.PRIORITY_DEFAULT, None,
                               self.sound_event, None)

    # ---- the input's level, while the page shows ----

    def sound_meter_start(self):
        dev = self.sound_in.default_dev()
        if self.sound_meter or not dev or not shutil.which("parec"):
            return
        try:
            self.sound_meter = Gio.Subprocess.new(
                ["parec", "--device=" + dev["name"], "--raw",
                 "--format=s16le", "--channels=1",
                 "--rate=%d" % LEVEL_RATE, "--latency-msec=50",
                 "--client-name=owbox Settings",
                 "--stream-name=Input level"],
                Gio.SubprocessFlags.STDOUT_PIPE |
                Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error:
            return
        self.sound_meter_device = dev["name"]
        self.sound_meter.get_stdout_pipe().read_bytes_async(
            LEVEL_CHUNK, GLib.PRIORITY_DEFAULT, None, self.sound_level,
            self.sound_meter)

    def sound_level(self, stream, res, proc):
        try:
            data = stream.read_bytes_finish(res).get_data()
        except GLib.Error:
            data = b""
        if proc is not self.sound_meter or not data:
            self.sound_in.level.set_value(0)
            return
        samples = array("h", data[:len(data) // 2 * 2])
        peak = max((abs(s) for s in samples), default=0) / 32768
        # -60 dB to 0 dB
        db = 20 * math.log10(peak) if peak > 0 else -60
        self.sound_in.level.set_value(max(0.0, (db + 60) / 60))
        stream.read_bytes_async(LEVEL_CHUNK, GLib.PRIORITY_DEFAULT, None,
                                self.sound_level, proc)

    def sound_meter_stop(self):
        if self.sound_meter:
            self.sound_meter.force_exit()
            self.sound_meter = None
        self.sound_in.level.set_value(0)

    def sound_stop(self):
        self.sound_meter_stop()
        if self.sound_events:
            self.sound_events.force_exit()
            self.sound_events = None
