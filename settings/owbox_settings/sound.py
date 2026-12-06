# sound.py for owbox-settings
# Copyright (c) 2026 owbox contributors
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

"""The sound devices, their volume and the default ones, through the
PulseAudio API with pactl (which PipeWire serves too, with pipewire-pulse).
Nothing of it is kept in rc.xml: the sound server keeps it."""

import json
import shutil
import subprocess
from gettext import gettext as _

# PA_VOLUME_NORM, 100%
NORM = 65536

# "sink" for outputs, "source" for inputs
KINDS = ("sink", "source")


class Unavailable(Exception):
    """No pactl, or no sound server answers it"""


def pactl(*args):
    """Run pactl, return its output"""
    if not shutil.which("pactl"):
        raise Unavailable("no pactl")
    try:
        r = subprocess.run(["pactl"] + list(args), capture_output=True,
                           text=True, timeout=3)
    except (OSError, subprocess.SubprocessError) as e:
        raise Unavailable(str(e))
    if r.returncode != 0:
        raise Unavailable(r.stderr.strip())
    return r.stdout


def devices(kind):
    """The sinks or sources, leaving out the sinks' monitors"""
    return parse_devices(pactl("-f", "json", "list", kind + "s"))


def parse_devices(text):
    found = []
    for d in json.loads(text):
        props = d.get("properties", {})
        if props.get("device.class") == "monitor":
            continue
        found.append({
            "name": d["name"],
            "description": d.get("description") or d["name"],
            "mute": bool(d.get("mute")),
            "volume": [v["value"] for v in d.get("volume", {}).values()],
            "ports": [(p["name"], p.get("description") or p["name"],
                       p.get("availability") != "not available")
                      for p in d.get("ports", [])],
            "active_port": d.get("active_port"),
        })
    return found


def default(kind):
    return pactl("get-default-" + kind).strip()


def choices(devs):
    """What to choose from: each device, or each of its ports when it has
    several (a laptop's speakers and headphones), as
    (device, port or None, label).  Unplugged ports are left out, and a
    device whose ports are all unplugged says so."""
    found = []
    for d in devs:
        ports = d["ports"]
        if len(ports) > 1:
            plugged = [p for p in ports if p[2]]
            for p in plugged:
                found.append((d["name"], p[0], "%s – %s" % (p[1],
                                                           d["description"])))
            if plugged:
                continue
        label = d["description"]
        if ports and not any(p[2] for p in ports):
            label += " " + _("(unplugged)")
        found.append((d["name"], None, label))
    return found


def current_choice(devs, choices_, default_name):
    """The index of the default device (and its active port) in choices"""
    for i, (name, port, label) in enumerate(choices_):
        if name != default_name:
            continue
        d = next(d for d in devs if d["name"] == name)
        if port is None or port == d["active_port"]:
            return i
    for i, c in enumerate(choices_):
        if c[0] == default_name:
            return i
    return None


def percent(dev):
    """The volume, as the loudest channel's"""
    vols = dev["volume"]
    return round(max(vols) * 100 / NORM) if vols else 0


def scaled(dev, value):
    """The channels' volumes for a percentage, keeping their balance"""
    vols = dev["volume"] or [0]
    top = max(vols)
    target = round(value * NORM / 100)
    if top == 0:
        return [target] * len(vols)
    return [round(v * target / top) for v in vols]


def choose(kind, name, port):
    pactl("set-default-" + kind, name)
    if port:
        pactl("set-%s-port" % kind, name, port)


def set_volume(kind, dev, value):
    pactl("set-%s-volume" % kind, dev["name"],
          *[str(v) for v in scaled(dev, value)])


def set_mute(kind, name, mute):
    pactl("set-%s-mute" % kind, name, "1" if mute else "0")
