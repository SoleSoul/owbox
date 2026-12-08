#!/usr/bin/env python3
"""Tests of owbox-settings: its rc.xml editing, and its window.

    tests/settings_test.py
"""

import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "settings"))

from owbox_settings.rcxml import RcXml  # noqa: E402
from owbox_settings.keybinds import (KeyBindings, key_label,  # noqa: E402
                                    tap_from_keys)

failures = []


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name +
          ("" if cond else "  " + str(detail)))
    if not cond:
        failures.append(name)


def main():
    tmp = tempfile.mkdtemp(prefix="owbox-settings-test-")
    path = os.path.join(tmp, "rc.xml")
    shutil.copy(os.path.join(ROOT, "data", "rc.xml"), path)
    original = open(path).read()

    rc = RcXml(path)
    check("reads the theme", rc.get("theme/name") == "Clearlooks")
    check("reads an owbox setting", rc.get_int("owbox/keyboard/repeatRate") == 25)
    check("reads an attribute path",
          rc.get("theme/font[place=ActiveWindow]/size") == "8",
          rc.get("theme/font[place=ActiveWindow]/size"))

    rc.set("theme/name", "Onyx")
    rc.set("owbox/keyboard/layout", "us,il")
    rc.set_bool("focus/followMouse", True)
    rc.set("desktops/names/name", "Work")
    kb = KeyBindings(rc)
    n = len(kb.bindings())
    kb.add("W-Return", "Execute", "foot")
    we = kb.find("W-e")
    we.set_action("Execute", "thunar")
    left = kb.find("C-A-Left")
    left.key = "W-C-Left"
    left.set_action("GoToDesktop", "left")
    kb.remove(kb.find("W-d"))
    rc.save()

    text = open(path).read()
    rc2 = RcXml(path)
    kb2 = KeyBindings(rc2)
    check("values are saved", rc2.get("theme/name") == "Onyx" and
          rc2.get("owbox/keyboard/layout") == "us,il" and
          rc2.get_bool("focus/followMouse"))
    check("bindings are added and removed", len(kb2.bindings()) == n and
          kb2.find("W-Return") and not kb2.find("W-d"))
    check("a new binding is indented like the others",
          '  <keybind key="W-Return">\n    <action name="Execute">'
          '<command>foot</command></action>\n  </keybind>' in text,
          text[text.find('W-Return') - 20:text.find('W-Return') + 120])
    check("editing an option keeps the action's other options",
          '<keybind key="W-C-Left">\n    <action name="GoToDesktop">'
          '<to>left</to><wrap>no</wrap></action>' in text)
    check("an edited command is changed", kb2.find("W-e").option() == "thunar")
    check("comments are kept", text.count("<!--") == original.count("<!--"),
          (text.count("<!--"), original.count("<!--")))
    check("the default namespace is kept",
          'xmlns="http://openbox.org/3.4/rc"' in text and "ns0:" not in text)
    check("key labels", key_label("W-A-Left") == "Super+Alt+Left" and
          key_label("C-A-d") == "Ctrl+Alt+D", key_label("C-A-d"))
    check("descriptions", kb2.find("W-Return").description() ==
          "Run a command: foot", kb2.find("W-Return").description())
    check("Alt-Tab with finalactions is editable",
          kb2.find("A-Tab").is_simple())
    rc4 = RcXml(path)
    kb4 = KeyBindings(rc4)
    kb4.add("Super_R", "TogglePanels", "fuzzel")
    rc4.save()
    b = KeyBindings(RcXml(path)).find("Super_R")
    check("a modifier alone is bound as a tap",
          b is not None and b.elem.get("tap") == "yes" and
          b.option() == "fuzzel" and key_label("Super_R") == "Right Super (tap)",
          b.elem.attrib if b is not None else None)
    check("modifiers together are a tap",
          tap_from_keys(["Control_L", "Super_L"]) == "C-Super_L" and
          tap_from_keys(["Super_L", "Alt_L"]) == "W-Alt_L" and
          key_label("C-Super_L") == "Ctrl+Super (tap)",
          (tap_from_keys(["Control_L", "Super_L"]), key_label("C-Super_L")))
    check("media key labels", key_label("XF86AudioMute") == "Mute" and
          key_label("S-Print") == "Shift+Print Screen",
          key_label("S-Print"))

    # an older rc.xml, without some of owbox's default bindings, gets them
    # from the system's (XDG_CONFIG_DIRS)
    sysdir = os.path.join(tmp, "sys")
    os.makedirs(os.path.join(sysdir, "owbox"))
    shutil.copy(os.path.join(ROOT, "data", "rc.xml"),
                os.path.join(sysdir, "owbox", "rc.xml"))
    os.environ["XDG_CONFIG_DIRS"] = sysdir
    old = os.path.join(tmp, "old.xml")
    shutil.copy(os.path.join(ROOT, "data", "rc.xml"), old)
    rc3 = RcXml(old)
    kb3 = KeyBindings(rc3)
    for key in ("Print", "XF86AudioMute"):
        kb3.remove(kb3.find(key))
    kb3.find("W-e").set_action("Execute", "thunar")
    rc3.save()
    rc3 = RcXml(old)
    kb3 = KeyBindings(rc3)
    missing = [b.key for b in kb3.missing_defaults()]
    check("missing default bindings are found",
          missing == ["XF86AudioMute", "Print"], missing)
    for b in kb3.missing_defaults():
        kb3.add_copy(b)
    rc3.save()
    kb3 = KeyBindings(RcXml(old))
    check("and added, keeping the user's own",
          kb3.find("Print") is not None and not kb3.missing_defaults() and
          kb3.find("W-e").option() == "thunar")
    check("an added binding is written like the others",
          '\n  <keybind key="Print">\n    <action name="Execute">' in
          open(old).read())
    del os.environ["XDG_CONFIG_DIRS"]

    # the look of applications, with GSettings in a file of its own
    cfg = os.path.join(tmp, "config")
    os.makedirs(os.path.join(cfg, "gtk-3.0"))
    os.makedirs(os.path.join(cfg, "qt6ct"))
    with open(os.path.join(cfg, "gtk-3.0", "settings.ini"), "w") as f:
        f.write("# mine\n[Settings]\ngtk-enable-animations=false\n")
    with open(os.path.join(cfg, "qt6ct", "qt6ct.conf"), "w") as f:
        f.write("[Appearance]\nstyle=Fusion\n\n[Fonts]\nfixed=x\n")
    r = subprocess.run([sys.executable, __file__, "--desktop"],
                       env=dict(os.environ, XDG_CONFIG_HOME=cfg,
                                GSETTINGS_BACKEND="keyfile"),
                       capture_output=True, text=True)
    check("the look of applications is read back",
          r.stdout.split("\n")[0] == "WhiteSur-Dark Papirus 32 prefer-dark",
          r.stdout + r.stderr)
    check("title bars are like owbox's", r.stdout.split("\n")[1:3] ==
          ["icon:minimize,maximize,close toggle-maximize lower menu",
           "close,maximize:minimize,icon minimize none none"], r.stdout + r.stderr)
    ini = open(os.path.join(cfg, "gtk-3.0", "settings.ini")).read()
    check("and written for applications on X", "# mine" in ini and
          "gtk-enable-animations=false" in ini and
          "gtk-theme-name=WhiteSur-Dark" in ini and
          "gtk-application-prefer-dark-theme=true" in ini and
          "gtk-decoration-layout=close,maximize:minimize,icon" in ini and
          "gtk-titlebar-double-click=minimize" in ini, ini)
    qt = open(os.path.join(cfg, "qt6ct", "qt6ct.conf")).read()
    check("and the icon theme for Qt", qt ==
          "[Appearance]\nstyle=Fusion\nicon_theme=Papirus\n\n"
          "[Fonts]\nfixed=x\n", qt)

    check_autostart(tmp)
    check_brightness(tmp)
    check_sound(tmp)
    check_other(tmp)
    check_defaults(tmp)

    # owbox reads the result without complaints
    owbox = os.path.join(ROOT, "build", "owbox")
    out = os.path.join(tmp, "run")
    subprocess.run([os.path.join(HERE, "headless.sh"), out,
                    "--config-file", path], env=dict(os.environ, OWBOX=owbox),
                   check=True)
    subprocess.run(["sleep", "1"])
    log = open(os.path.join(out, "owbox.log"), errors="replace").read()
    check("owbox loads it", "Loaded config file " + path in log and
          "syntax error" not in log.lower())
    r = subprocess.run([os.path.join(HERE, "run.sh"), out, owbox, "--msg",
                        "outputs"], capture_output=True, text=True, timeout=10)
    check("the current monitor, for the brightness keys",
          r.stdout.count('"current":true') == 1, r.stdout)

    # owbox Settings' window, in that owbox, builds and shows every page
    cfg = os.path.join(tmp, "window-config")
    os.makedirs(cfg)
    r = subprocess.run([os.path.join(HERE, "run.sh"), out, sys.executable,
                        __file__, "--window", path],
                       env=dict(os.environ, XDG_CONFIG_HOME=cfg,
                                XDG_CACHE_HOME=os.path.join(tmp, "cache"),
                                GSETTINGS_BACKEND="keyfile",
                                PATH=os.path.dirname(owbox) + os.pathsep +
                                os.environ["PATH"]),
                       capture_output=True, text=True, timeout=60)
    subprocess.run([os.path.join(HERE, "stop.sh"), out])
    check("the window shows every page", r.stdout.strip() ==
          "pages: theme appearance applications defaults windows panels "
          "displays sound desktops keyboard mouse keys autostart other\n"
          "the panels key keeps its launcher: owbox-launcher" and
          "Traceback" not in r.stderr,
          r.stdout + r.stderr[-2000:])

    if not failures:
        shutil.rmtree(tmp, ignore_errors=True)
    else:
        print("output in", tmp)
    print("%d failed" % len(failures) if failures else "all passed")
    return 1 if failures else 0


BRIGHTNESSCTL = r"""#!/bin/sh
# brightnessctl -m -d DEV info | brightnessctl -m -d DEV --min-value=1 set X
while [ $# -gt 0 ]; do
    case $1 in
        -d) dev=$2; shift ;;
        -m|-q|--min-value=*) ;;
        *) break ;;
    esac
    shift
done
echo "$dev $*" >> "$OWBOX_TEST_ROOT/calls"
b=$OWBOX_TEST_ROOT/sys/class/backlight/${dev:?}
max=$(cat "$b/max_brightness") cur=$(cat "$b/brightness")
case $1 in
    set) case $2 in
             *%+) cur=$((cur + ${2%%%*} * max / 100)) ;;
             *%-) cur=$((cur - ${2%%%*} * max / 100)) ;;
             *%) cur=$((${2%\%} * max / 100)) ;;
         esac
         [ $cur -lt 1 ] && cur=1
         [ $cur -gt $max ] && cur=$max
         echo $cur > "$b/brightness" ;;
esac
echo "$dev,backlight,$cur,$((cur * 100 / max))%,$max"
"""

DDCUTIL = r"""#!/bin/sh
# ddcutil detect --terse | --bus N getvcp 10 --brief | --bus N setvcp 10 V
echo "ddcutil $*" >> "$OWBOX_TEST_ROOT/calls"
case $1 in
    detect) cat "$OWBOX_TEST_ROOT/detect"; exit ;;
    --bus) f=$OWBOX_TEST_ROOT/vcp-$2 ;;
esac
[ -e "$f" ] || { echo "Bus cannot be used for DDC/CI communication."; exit 1; }
case $* in
    *getvcp*) echo "VCP 10 C $(cat "$f") 200" ;;
    *setvcp*) for v; do :; done; echo "$v" > "$f" ;;
esac
"""

DETECT = """Display 1
   I2C bus:          /dev/i2c-4
   DRM connector:    card0-DP-1
   Monitor:          AAA:One:1

Invalid display
   I2C bus:          /dev/i2c-5
   DRM connector:    card0-HDMI-A-1
   Monitor:          BBB:Two:2

"""


def check_brightness(tmp):
    """owbox-brightness, on a fake /sys with laptops' backlight devices and
    monitors over DDC/CI"""
    root = os.path.join(tmp, "brightness")
    sysfs = os.path.join(root, "sys")
    bindir = os.path.join(root, "bin")
    run = os.path.join(root, "run")
    for d in (bindir, run, os.path.join(root, "dev")):
        os.makedirs(d)
    for name, text in (("brightnessctl", BRIGHTNESSCTL),
                       ("ddcutil", DDCUTIL),
                       ("owbox", "#!/bin/sh\necho '{\"name\":\"DP-1\","
                        "\"current\":false}'\necho '{\"name\":\"eDP-1\","
                        "\"current\":true}'\n")):
        with open(os.path.join(bindir, name), "w") as f:
            f.write(text)
        os.chmod(os.path.join(bindir, name), 0o755)
    open(os.path.join(root, "detect"), "w").write(DETECT)
    open(os.path.join(root, "vcp-4"), "w").write("100\n")
    open(os.path.join(root, "dev", "i2c-4"), "w").close()
    drm = os.path.join(sysfs, "devices", "pci0000:00", "0000:00:02.0")
    for conn in ("card0-eDP-1", "card0-DP-1", "card0-HDMI-A-1"):
        os.makedirs(os.path.join(drm, "drm", "card0", conn))
        os.makedirs(os.path.join(sysfs, "class", "drm"), exist_ok=True)
        os.symlink(os.path.join(drm, "drm", "card0", conn),
                   os.path.join(sysfs, "class", "drm", conn))
        open(os.path.join(drm, "drm", "card0", conn, "edid"), "w").close()

    def backlight(name, kind, parent, cur=50, max=100):
        d = os.path.join(parent, "backlight", name)
        os.makedirs(d)
        os.symlink(parent, os.path.join(d, "device"))
        for k, v in (("type", kind), ("brightness", cur),
                     ("max_brightness", max)):
            open(os.path.join(d, k), "w").write("%s\n" % v)
        os.makedirs(os.path.join(sysfs, "class", "backlight"),
                    exist_ok=True)
        os.symlink(d, os.path.join(sysfs, "class", "backlight", name))
        return d

    def remove(name):
        link = os.path.join(sysfs, "class", "backlight", name)
        shutil.rmtree(os.path.realpath(link))
        os.unlink(link)

    env = dict(os.environ, OWBOX_TEST_ROOT=root, XDG_RUNTIME_DIR=run,
               PATH=bindir + os.pathsep + os.environ["PATH"])
    script = os.path.join(ROOT, "data", "owbox-brightness")

    def brightness(*args, path=None):
        if os.path.exists(os.path.join(root, "calls")):
            os.unlink(os.path.join(root, "calls"))
        r = subprocess.run([script] + list(args), capture_output=True,
                           text=True, env=dict(env, PATH=path or env["PATH"]),
                           timeout=30)
        calls = open(os.path.join(root, "calls")).read() \
            if os.path.exists(os.path.join(root, "calls")) else ""
        return r.returncode, r.stdout.strip(), calls

    # a laptop whose screen's backlight device is linked to the connector,
    # and the firmware's that isn't
    backlight("acpi_video0", "firmware", os.path.join(sysfs, "devices",
                                                      "LNXVIDEO:00"))
    backlight("intel_backlight", "raw",
              os.path.join(drm, "drm", "card0", "card0-eDP-1"), 300, 600)
    r = brightness("get", "eDP-1")
    check("a laptop's screen uses its connector's backlight",
          r[:2] == (0, "50") and r[2].startswith("intel_backlight "), r)
    r = brightness("up")
    check("the keys change the current monitor",
          r[0] == 0 and r[2] == "intel_backlight set 5%+\n", r)
    remove("intel_backlight")
    backlight("nvidia_0", "raw", drm)
    r = brightness("get", "eDP-1")
    check("else firmware's before a GPU's that isn't linked",
          r[0] == 0 and r[2].startswith("acpi_video0 "), r)
    remove("acpi_video0")
    r = brightness("set", "eDP-1", "30")
    check("else the GPU's", r[0] == 0 and r[2] == "nvidia_0 set 30%\n", r)
    remove("nvidia_0")
    check("a laptop's screen without a backlight device",
          brightness("get", "eDP-1")[0] == 3)

    # external monitors
    r = brightness("get", "DP-1")
    check("a monitor's brightness over DDC/CI", r[:2] == (0, "50") and
          "ddcutil --bus 4 getvcp 10 --brief" in r[2], r)
    r = brightness("set", "DP-1", "30")
    check("is set over DDC/CI", r[0] == 0 and
          open(os.path.join(root, "vcp-4")).read() == "60\n", r)
    r = brightness("down", "DP-1")
    check("and changed by the keys", r[0] == 0 and
          open(os.path.join(root, "vcp-4")).read() == "50\n", r)
    check("the monitors on DDC/CI are kept",
          "detect" not in brightness("get", "DP-1")[2])
    r = brightness("get", "HDMI-A-1")
    check("a monitor that doesn't answer DDC/CI", r[0] == 5, r)
    check("an output that isn't a monitor",
          brightness("get", "HEADLESS-1")[0] == 3)
    os.makedirs(os.path.join(root, "nobin"))
    for tool in ("sh", "cat", "readlink", "awk", "cksum", "head", "find",
                 "mv", "flock", "cut", "tr"):
        os.symlink(shutil.which(tool), os.path.join(root, "nobin", tool))
    r = brightness("get", "DP-1", path=os.path.join(root, "nobin"))
    check("without ddcutil", r[0] == 4, r)
    os.unlink(os.path.join(root, "dev", "i2c-4"))
    check("without access to I2C", brightness("get", "DP-1")[0] == 6)
    open(os.path.join(root, "dev", "i2c-4"), "w").close()
    # the ddcci driver's backlight device on the monitor's bus
    backlight("ddcci4", "raw", os.path.join(
        drm, "i2c-4", "4-0037", "ddcci4"))
    r = brightness("get", "DP-1")
    check("a monitor with the ddcci driver uses its backlight device",
          r[0] == 0 and r[2].startswith("ddcci4 "), r)
    check("which isn't a laptop screen's", brightness("get", "eDP-1")[0] == 3)


SINKS = """[
 {"name": "analog", "description": "Built-in Audio", "mute": false,
  "volume": {"front-left": {"value": 32768}, "front-right": {"value": 16384}},
  "ports": [{"name": "speaker", "description": "Speakers",
             "availability": "availability unknown"},
            {"name": "headphones", "description": "Headphones",
             "availability": "not available"},
            {"name": "line", "description": "Line Out",
             "availability": "available"}],
  "active_port": "line", "properties": {"device.class": "sound"}},
 {"name": "hdmi", "description": "HDMI", "mute": true,
  "volume": {"mono": {"value": 0}},
  "ports": [{"name": "hdmi-out", "description": "HDMI",
             "availability": "not available"}],
  "active_port": "hdmi-out", "properties": {}}
]"""

SOURCES = """[
 {"name": "analog.monitor", "description": "Monitor of Built-in Audio",
  "mute": false, "volume": {"mono": {"value": 65536}}, "ports": [],
  "properties": {"device.class": "monitor"}},
 {"name": "mic", "description": "Microphone", "mute": false,
  "volume": {"mono": {"value": 65536}}, "ports": [], "properties": {}}
]"""


def check_sound(tmp):
    """The Sound page's devices, and what it asks the sound server"""
    from owbox_settings import sound
    sinks = sound.parse_devices(SINKS)
    sources = sound.parse_devices(SOURCES)
    check("a sink's monitor isn't an input",
          [d["name"] for d in sources] == ["mic"])
    choices = sound.choices(sinks)
    check("a device's plugged ports are choices, an unplugged device says so",
          choices == [("analog", "speaker", "Speakers – Built-in Audio"),
                      ("analog", "line", "Line Out – Built-in Audio"),
                      ("hdmi", None, "HDMI (unplugged)")], choices)
    check("the default device's active port is chosen",
          sound.current_choice(sinks, choices, "analog") == 1 and
          sound.current_choice(sinks, choices, "hdmi") == 2 and
          sound.current_choice(sinks, choices, "gone") is None)
    check("the volume is the loudest channel's", sound.percent(sinks[0]) == 50)
    check("setting it keeps the balance",
          sound.scaled(sinks[0], 100) == [65536, 32768] and
          sound.scaled(sinks[1], 40) == [26214])

    bindir = os.path.join(tmp, "sound-bin")
    os.makedirs(bindir)
    calls = os.path.join(tmp, "pactl-calls")
    with open(os.path.join(bindir, "pactl"), "w") as f:
        f.write('#!/bin/sh\necho "$*" >> "%s"\n' % calls)
    os.chmod(os.path.join(bindir, "pactl"), 0o755)
    path = os.environ["PATH"]
    os.environ["PATH"] = bindir + os.pathsep + path
    try:
        sound.choose("sink", "analog", "speaker")
        sound.set_volume("sink", sinks[0], 80)
        sound.set_mute("source", "mic", True)
    finally:
        os.environ["PATH"] = path
    check("choosing, the volume and muting go to pactl",
          open(calls).read().splitlines() == [
              "set-default-sink analog", "set-sink-port analog speaker",
              "set-sink-volume analog 52429 26214",
              "set-source-mute mic 1"], open(calls).read())


def check_other(tmp):
    """Other Settings offers the installed program, with its application's
    name, or names the package to install"""
    bindir = os.path.join(tmp, "other-bin")
    apps = os.path.join(tmp, "other-data", "applications")
    os.makedirs(bindir)
    os.makedirs(apps)
    with open(os.path.join(bindir, "iwgtk"), "w") as f:
        f.write("#!/bin/sh\n")
    os.chmod(os.path.join(bindir, "iwgtk"), 0o755)
    with open(os.path.join(apps, "iwgtk.desktop"), "w") as f:
        f.write("[Desktop Entry]\nType=Application\nName=Wireless\n"
                "Exec=iwgtk %u\n")
    code = """if 1:
        from owbox_settings.page_other import find_program
        net = [("nm-connection-editor", "network-manager-applet"),
               ("iwgtk", "iwgtk")]
        c, p, app = find_program(net)
        print(c, p, app.get_name() if app else None)
        print(find_program([("nothing-like-it", "nothing")]))
    """
    r = subprocess.run([sys.executable, "-c", code], capture_output=True,
                       text=True, timeout=30,
                       cwd=os.path.join(ROOT, "settings"),
                       env=dict(os.environ, PATH=bindir,
                                XDG_DATA_HOME=os.path.join(tmp, "nowhere"),
                                XDG_DATA_DIRS=os.path.join(tmp,
                                                           "other-data")))
    check("other settings: the installed program and its application",
          r.stdout == "iwgtk iwgtk Wireless\nNone\n", r.stdout + r.stderr)


DEFAULTS_APPS = {
    "old-browser.desktop": "MimeType=x-scheme-handler/http;"
                           "x-scheme-handler/https;text/html;\n",
    "browser.desktop": "MimeType=x-scheme-handler/http;"
                       "x-scheme-handler/https;text/html;image/png;\n",
    "editor.desktop": "MimeType=text/plain;\n",
    "viewer.desktop": "MimeType=image/png;image/jpeg;image/svg+xml;"
                      "application/pdf;\n",
    "archives.desktop": "MimeType=application/zip;application/x-tar;"
                        "application/vnd.oasis.opendocument.text;\n",
    "term.desktop": "Categories=System;TerminalEmulator;\n"
                    "Exec=fake-term --title=T\nX-TerminalArgExec=-x\n",
}

DEFAULTS_CODE = """if 1:
    from owbox_settings import defaultapps as d
    def ids(apps):
        return " ".join(a.get_id() for a in apps)
    print("missing:", d.missing_default("x-scheme-handler/http"))
    print("browsers:", ids(d.applications_for("x-scheme-handler/http")))
    print("calendars:", ids(d.applications_for("text/calendar")))
    app = d.application("browser.desktop")
    print("browser sets:", " ".join(d.types_to_set(
        app, "x-scheme-handler/http", d.CATEGORIES[0][3])))
    d.set_default(app, "x-scheme-handler/http", d.CATEGORIES[0][3])
    for name, title, mime, others in d.CATEGORIES:
        if name in ("images", "archives"):
            d.set_default(d.application(
                name == "images" and "viewer.desktop" or "archives.desktop"),
                mime, others)
    print("browser:", d.default_for("x-scheme-handler/http").get_id(),
          d.missing_default("x-scheme-handler/http"))
    print("terminals:", ids(d.terminals()), d.chosen_terminal())
    d.set_terminal("term.desktop")
    print("terminal:", d.chosen_terminal().get_id())
"""


def check_defaults(tmp):
    """Default Applications: the applications for each, the default that
    isn't installed, and the choices written where every program reads
    them, the terminal's read by owbox-terminal"""
    base = os.path.join(tmp, "defaults")
    apps = os.path.join(base, "data", "applications")
    cfg = os.path.join(base, "config")
    bindir = os.path.join(base, "bin")
    for d in (apps, cfg, bindir):
        os.makedirs(d)
    cache = {}
    for name, keys in DEFAULTS_APPS.items():
        with open(os.path.join(apps, name), "w") as f:
            f.write("[Desktop Entry]\nType=Application\nName=%s\n%s" %
                    (name.split(".")[0], keys + ("" if "Exec" in keys
                                                 else "Exec=true %U\n")))
        for line in keys.splitlines():
            if line.startswith("MimeType="):
                for t in filter(None, line[9:].split(";")):
                    cache.setdefault(t, []).append(name)
    # GIO finds the applications for a type in update-desktop-database's
    # index
    with open(os.path.join(apps, "mimeinfo.cache"), "w") as f:
        f.write("[MIME Cache]\n" + "".join(
            "%s=%s;\n" % (t, ";".join(n)) for t, n in sorted(cache.items())))
    with open(os.path.join(cfg, "mimeapps.list"), "w") as f:
        f.write("[Default Applications]\n"
                "x-scheme-handler/http=gone.desktop;old-browser.desktop\n")
    with open(os.path.join(cfg, "xdg-terminals.list"), "w") as f:
        f.write("# mine\n-other.desktop\n")
    with open(os.path.join(bindir, "fake-term"), "w") as f:
        f.write("#!/bin/sh\necho \"$0 $*\"\n")
    os.chmod(os.path.join(bindir, "fake-term"), 0o755)
    env = dict(os.environ, XDG_CONFIG_HOME=cfg,
               XDG_CONFIG_DIRS=os.path.join(base, "nowhere"),
               XDG_DATA_HOME=os.path.join(base, "nowhere"),
               XDG_DATA_DIRS=os.path.join(base, "data"),
               XDG_CURRENT_DESKTOP="owbox",
               PATH=bindir + os.pathsep + "/usr/bin")
    env.pop("TERMINAL", None)
    r = subprocess.run([sys.executable, "-c", DEFAULTS_CODE],
                       capture_output=True, text=True, timeout=30,
                       cwd=os.path.join(ROOT, "settings"), env=env)
    check("default applications: the choices and the defaults",
          r.stdout == "missing: gone.desktop\n"
          "browsers: browser.desktop old-browser.desktop\n"
          "calendars: \n"
          "browser sets: x-scheme-handler/http x-scheme-handler/https "
          "text/html\n"
          "browser: browser.desktop None\n"
          "terminals: term.desktop None\n"
          "terminal: term.desktop\n", r.stdout + r.stderr)
    mimeapps = keyfile_groups(os.path.join(cfg, "mimeapps.list"))
    defaults = dict(mimeapps.get("Default Applications", {}))
    check("a browser is the default for its links and pages",
          defaults.get("x-scheme-handler/https") == "browser.desktop" and
          defaults.get("text/html") == "browser.desktop" and
          defaults.get("image/png") == "viewer.desktop", defaults)
    check("an image viewer for the images it opens, not PDFs",
          defaults.get("image/svg+xml") == "viewer.desktop" and
          "application/pdf" not in defaults, defaults)
    check("an archive manager for archives, not documents",
          defaults.get("application/x-tar") == "archives.desktop" and
          "application/vnd.oasis.opendocument.text" not in defaults, defaults)
    terms = open(os.path.join(cfg, "xdg-terminals.list")).read()
    check("the terminal goes first in xdg-terminals.list, keeping the rest",
          terms == "# mine\nterm.desktop\n-other.desktop\n", terms)
    r = subprocess.run([os.path.join(ROOT, "data", "owbox-terminal"), "-e",
                        "top", "-d", "1"], capture_output=True, text=True,
                       timeout=30, env=env)
    check("owbox-terminal runs it", r.stdout ==
          os.path.join(bindir, "fake-term") + " --title=T -x top -d 1\n",
          r.stdout + r.stderr)


def keyfile_groups(path):
    """A key file's groups, as dictionaries"""
    groups, group = {}, None
    for line in open(path).read().splitlines():
        if line.startswith("["):
            group = groups.setdefault(line.strip("[]"), {})
        elif "=" in line and group is not None:
            k, v = line.split("=", 1)
            group[k] = v
    return groups


def check_autostart(tmp):
    """The applications and services the Autostart page lists, and turning
    them off and on"""
    from owbox_settings import autostart, services
    saved = {k: os.environ.get(k) for k in
             ("XDG_CONFIG_HOME", "XDG_CONFIG_DIRS", "XDG_CURRENT_DESKTOP")}
    home = os.path.join(tmp, "auto-home")
    system = os.path.join(tmp, "auto-system")
    os.environ.update(XDG_CONFIG_HOME=home, XDG_CONFIG_DIRS=system,
                      XDG_CURRENT_DESKTOP="owbox")

    def write(path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
    entry = "[Desktop Entry]\nType=Application\nName=%s\nExec=true\n"
    write(os.path.join(system, "autostart", "a.desktop"), entry % "A")
    write(os.path.join(system, "autostart", "gnome.desktop"),
          entry % "G" + "OnlyShowIn=GNOME;\n")
    write(os.path.join(system, "autostart", "missing.desktop"),
          entry % "M" + "TryExec=/nonexistent\n")
    write(os.path.join(home, "autostart", "d.desktop"),
          entry % "D" + "Hidden=true\n")

    def listed():
        return [(e.name, e.on) for e in autostart.xdg_entries()]
    check("lists the applications meant for owbox", listed() ==
          [("A", True), ("D", False)], listed())
    a = autostart.xdg_entries()[0]
    autostart.set_xdg_on(a, False)
    check("turns a system's application off with a copy", listed() ==
          [("A", False), ("D", False)] and
          "Hidden=true" in open(os.path.join(home, "autostart",
                                             "a.desktop")).read(), listed())
    autostart.set_xdg_on(autostart.xdg_entries()[0], True)
    check("and on again, removing the copy", listed()[0] == ("A", True) and
          not os.path.exists(os.path.join(home, "autostart", "a.desktop")),
          listed())
    autostart.set_xdg_on(autostart.xdg_entries()[1], True)
    check("turns the user's application on", listed()[1] == ("D", True) and
          "Hidden" not in open(os.path.join(home, "autostart",
                                            "d.desktop")).read(), listed())

    autostart.add("swaybg -i x.jpg")
    autostart.set_panel("mybar --top")
    autostart.set_panel("yambar")
    check("the panel's autostart line is replaced", autostart.panel() ==
          "yambar" and autostart.commands() == ["swaybg -i x.jpg", "yambar"],
          autostart.commands())
    autostart.set_panel(None)
    autostart.add("waybar")
    check("a known panel in the autostart is the panel",
          autostart.panel() == "waybar", autostart.panel())
    autostart.remove("waybar")

    units = os.path.join(tmp, "auto-units")
    unit = "[Unit]\nDescription=%s\n\n[Service]\nExecStart=true\n\n" \
        "[Install]\nWantedBy=%s\n"
    write(os.path.join(units, "bar.service"),
          unit % ("A bar", "graphical-session.target"))
    write(os.path.join(units, "other.service"),
          unit % ("Other", "default.target"))
    write(os.path.join(units, "dock.service"),
          unit % ("A dock", "graphical-session.target"))
    wants = os.path.join(home, "systemd", "user",
                         "graphical-session.target.wants")
    os.makedirs(wants)
    os.symlink(os.path.join(units, "bar.service"),
               os.path.join(wants, "bar.service"))
    saved_dirs = services.SYSTEM_DIRS
    services.SYSTEM_DIRS = [os.path.join(tmp, "auto-etc"), units]
    found = [(s.name, s.description, s.enabled)
             for s in services.session_services()]
    services.SYSTEM_DIRS = saved_dirs
    check("lists the services of the session", found ==
          [("bar.service", "A bar", "user"),
           ("dock.service", "A dock", None)], found)

    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


def desktop_main():
    """Set the look of applications, and print it as read back"""
    from gi.repository import Gio
    from owbox_settings import desktop
    d = desktop.DesktopSettings()
    d.set("gtk-theme", "WhiteSur-Dark")
    d.set("icon-theme", "Papirus")
    d.set("cursor-size", 32)
    d.set("color-scheme", "prefer-dark")
    d = desktop.DesktopSettings()
    print(d.get("gtk-theme"), d.get("icon-theme"), d.get("cursor-size"),
          d.get("color-scheme"))

    # the default rc.xml, and one with other buttons and clicks
    gs = Gio.Settings.new(desktop.WM_SCHEMA)
    for xml in (DEFAULT_RC, TITLEBAR_RC):
        path = os.path.join(os.environ["XDG_CONFIG_HOME"], "rc.xml")
        with open(path, "w") as f:
            f.write(xml)
        desktop.set_titlebar_settings(desktop.titlebar_settings(RcXml(path)))
        print(" ".join(gs.get_string(g)
                       for g, ini in desktop.TITLEBAR_KEYS.values()))
    return 0


DEFAULT_RC = open(os.path.join(ROOT, "data", "rc.xml")).read()

TITLEBAR_RC = """<?xml version="1.0"?>
<openbox_config xmlns="http://openbox.org/3.4/rc">
<theme><titleLayout>CMSLDIN</titleLayout></theme>
<mouse>
  <context name="Titlebar">
    <mousebind button="Left" action="DoubleClick">
      <action name="Raise"/><action name="Iconify"/>
    </mousebind>
    <mousebind button="Right" action="Press">
      <action name="ShowMenu"><menu>root-menu</menu></action>
    </mousebind>
  </context>
</mouse>
</openbox_config>
"""


def window_main():
    """Open owbox Settings on an rc.xml, show each page, print their names"""
    from gi.repository import Gio, GLib
    from owbox_settings import app
    a = app.SettingsApp(sys.argv[2])
    # not the user's running owbox Settings
    a.set_flags(a.get_flags() | Gio.ApplicationFlags.NON_UNIQUE)
    shown = []

    def show_pages():
        win = a.props.active_window
        child = win.stack.get_first_child() if win else None
        while child:
            win.stack.set_visible_child(child)
            while GLib.MainContext.default().iteration(False):
                pass
            shown.append(win.stack.get_page(child).get_name())
            child = child.get_next_sibling()
        print("pages:", " ".join(shown))
        # the key's dialog keeps TogglePanels' launcher
        from owbox_settings.page_input import BindingDialog
        d = BindingDialog(win, win.panels_binding())
        print("the panels key keeps its launcher:", d.option())
        d.destroy()
        a.quit()

    a.connect("activate", lambda *args: GLib.idle_add(show_pages))
    return a.run([sys.argv[0]])


if __name__ == "__main__":
    if "--desktop" in sys.argv:
        sys.exit(desktop_main())
    if "--window" in sys.argv:
        sys.exit(window_main())
    sys.exit(main())
