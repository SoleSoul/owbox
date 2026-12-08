# Design decisions

Why owbox is the way it is. Newest decisions go at the end.

## The project's brief (2026-10)

The owner used Openbox for a long time and wanted it on Wayland, with
Openbox's goals: standards compliant, complete, sane defaults, light. It
should be a drop-in replacement where appropriate (the same config files
and themes, the same feel), and built on minimal, high quality libraries
that map well onto Openbox's structure. The brief also allowed challenging
that, and adding quality of life features or the features Openbox users
want most.

In the one decision session before implementation, the owner chose:

| Question | Choice |
|---|---|
| Base | **From scratch, faithful to Openbox**, not a fork of labwc |
| Configuration | **Drop-in plus extensions**: read Openbox's files, put additions where Openbox ignores them |
| Extras | **Snapping and tiling**, and **optional eye candy**, and asked for recommendations |
| Desktops | **Global, like Openbox** (not per monitor) |

## Recommendations made on the extras

Asked for a recommendation even after choosing, these were the
recommendations, in priority order:

1. **Snapping**: halves and quarters by dragging to edges and corners, top
   edge maximizes, keyboard snapping. This is the most requested window
   manager feature of the last decade. *Done.*
2. **A scripting interface**: Openbox users script with xdotool and wmctrl,
   which can't work on Wayland. A small socket that runs Openbox actions
   and lists windows covers that. *Done* (`owbox --msg`).
3. **An applications menu built in**: every Openbox setup needs a menu
   generator (obmenu-generator, xdg-menu). *Done* (`applications-menu`).
4. **Touchpad gestures bound to actions**, through rc.xml like mouse
   bindings. *Roadmap.*
5. **Eye candy**: rounded corners, shadows, animations. Off by default,
   since a light and fast window manager is the point of Openbox. *Roadmap.*

Tiling beyond snapping (automatic layouts) was not recommended: it changes
what Openbox is, and Openbox users who want it use a tiling compositor.

## Technical decisions

**Port Openbox's code, rather than reimplement its behavior.** Openbox's
"feel" is hundreds of small decisions in its code (placement, focus
stealing prevention, resistance, menu timing, Alt-Tab order). Reusing the
code is the only way to get them all right, and it's GPL-2.0-or-later like
owbox. Openbox modules stay recognizable, and X-specific parts are replaced
by small emulation layers (ObFWin, ObEvent, ObClientImpl).

**wlroots 0.20 with its scene graph.** It's the reference library for
stacking compositors (sway, labwc, wayfire), with the widest protocol
support, and its scene graph matches Openbox's X window tree. Smithay
(Rust) and libweston were ruled out: one means rewriting Openbox, the other
is a whole compositor's policy.

**Keep glib's main loop.** Openbox is built around it, so the Wayland event
loop is added to it as a GSource rather than the other way around.

**obrender into cairo.** Openbox's theme engine is ported to draw in memory
with cairo, and its text with pango. Themes look pixel identical, and
there's no new theme format.

**Restart is reconfigure.** A Wayland compositor that execs itself loses
all its clients.

**New windows go in the middle, cascading (2026-10).** Openbox's Smart
placement looks for the free area with the least overlap. Under X most
applications remembered their own positions, and Smart placed the rest;
on Wayland it places every window, and when there's no free area (a
maximized window) a new one lands in the monitor's top left corner,
away from where the user is looking. KDE replaced the same kind of
placement as its default with Centered for that reason, and labwc (an
Openbox-like Wayland compositor) took KWin's algorithm as its default
cascade: in the middle, moved down and right only where it would hide a
whole window. owbox does the same for Smart; Openbox's is
`<placement>openbox</placement>`. The setting is in `<owbox>` because an
Openbox rc.xml always says Smart, so a new value of Openbox's `<policy>`
would never be the default. Mutter's first fit (middle, then beside other
windows, then a cascade) was the other candidate, but next to other windows
is what surprised in Openbox's.

**The monitor in use is where the pointer or the focus moved last.**
That's KWin's active output, and owbox puts new windows, launchers and
popups there (`Current`). Openbox's choices are the primary monitor, the
pointer's (Mutter's choice) or the focused window's, and each is wrong
some of the time: the pointer is left on another monitor while typing,
and the focus stays behind when clicking a panel on another monitor.
Openbox's own values keep their meaning.

**Decorations: decorate unless the client insists.** xdg-decoration
clients get server-side decorations unless they ask for client-side ones.
GTK 3 uses KDE's server-decoration protocol, which defaults to server-side.
Clients with neither (GTK 4) are treated like X windows whose Motif hints
ask for no decorations. That is the nearest equivalent of Openbox's X
behavior.

**Configuration lookup goes directory by directory**: `~/.config/owbox`,
`~/.config/openbox`, then the system's `owbox`, `openbox`. A user's Openbox
config beats the system owbox defaults, which is what drop-in means.

**Reload when rc.xml changes.** Openbox relied on ObConf and editors
sending `openbox --reconfigure`. Watching the file makes ObConf (run
through Xwayland) and any editor work without that.

**X applications through wlroots' xwm**, rather than running Openbox's own
X code as the X window manager. Two window managers would disagree. wlroots'
xwm already reads every property Openbox needs, and xwayland.c maps them
back to Openbox's semantics.

**Pings are polled.** wlroots doesn't report pongs, so ping.c checks every
3 seconds whether the last ping is still unanswered. Openbox's timing (warn
after two missed intervals) is kept.

**Window groups become processes**, since Wayland has no window groups.

**Icon and cursor themes default to the desktop's** (GNOME/GTK settings),
since Openbox users usually set them for GTK and don't want to repeat it.

**The look of applications is kept in GSettings** (org.gnome.desktop.interface),
where GTK on Wayland, the settings portal (libadwaita, Electron, browsers)
and owbox read it, so it works like under other desktops and other tools
(nwg-look, gsettings) can change it too. owbox Settings' Applications page
also writes it to GTK's settings.ini, which GTK applications on X read
(there is no XSETTINGS daemon), and the icon theme to qt5ct/qt6ct, Qt's
own settings. Openbox users had LXAppearance, which writes only the X
files.

**Applications' own title bars are made like owbox's, not replaced.**
GTK 4 has no server-side decoration protocol, so it always draws its
header bar. owbox Settings writes org.gnome.desktop.wm.preferences (and
settings.ini) from rc.xml instead: `button-layout` from the theme's
`<titleLayout>` and the title bar click actions from the `Titlebar`
mouse bindings. The keys are shared with GNOME, so it's a switch on the
Applications page, on by default; turned off, it stops writing them.

**owbox's scale is the theme's.** `<owbox><scale>` makes frames, menus and
popups larger without making applications larger (an output's scale does
both). Openbox's window management code takes every size from the theme,
so the scale is applied in obrender when the theme loads: its sizes are
multiplied, fonts are opened at 96 dpi times the scale, and XBM masks and
one pixel lines (bevels, borders, interlacing) are drawn at the scale
rounded to a whole number. Masks are pixel art: smoothed at 125% they
were blurry, a one pixel pattern turned grey. Gradients draw at
any size. The few sizes Openbox hardcodes in the popups, menus and dialogs
are multiplied where they are defined, and the code using them is
unchanged. Drawing at the theme's size and enlarging the picture would have
been simpler but blurry, text especially.

**Idle and locking are built in**, rather than left to swayidle. Openbox
users had X's screen blanking for free, and a session whose monitors never
turn off, or that suspends unlocked, is broken out of the box. owbox
already knows the input, the idle inhibitors (videos) and the lock state,
and serves `org.freedesktop.ScreenSaver` for applications that ask through
D-Bus. logind's idle inhibitors don't keep the monitors on: they are for
the system's idle (logind's IdleAction, suspending), and programs take them
to keep the computer reachable (Claude Desktop's Remote Control holds one
all the time), when the monitors should still turn off. Keeping the screen
on is asked for with idle-inhibit, `org.freedesktop.ScreenSaver` or the
portal.
It runs a screen locker (swaylock and others, found or configured) and
doesn't draw one. A monitor turned off stays in the layout, so its windows
don't move. logind is used only when owbox runs on the hardware: a test
owbox must not lock the user's session.

**The session is a systemd target** (`owbox-session.target`, bound to
graphical-session.target), started when owbox runs on the hardware and
stopped when it exits. Services tied to the graphical session (portals,
gvfs, panels run as services) then stop at logout instead of serving a
display that is gone.

**Brightness is set the standard ways, by a script.** A laptop's screen
through its kernel backlight device, by logind (`brightnessctl`), the one
linked to the screen's connector first, then firmware, platform and raw
devices as the kernel's documentation orders them. An external monitor over
DDC/CI (`ddcutil`, matched to the output by its DRM connector), or through
the backlight device the ddcci kernel driver makes for it. `owbox-brightness`
does it for the keys and owbox Settings both, so they agree, and nothing in
owbox needs root, I2C or a library. The keys change the monitor the user is
on (as Openbox's active monitor), since a desktop's monitors each have
their own. The brightness isn't in rc.xml: the monitors keep it, and
systemd-backlight restores a laptop's.

**owbox Settings sets owbox, and what every desktop's settings must**
(monitors, sound, input, the look of applications). The rest (network,
Bluetooth, printers, the camera, firmware, passwords) is left to programs
made for it, which do it fully: its Other Settings page opens them, or
names the package to install. That list is GUIDE.md's recommendations,
kept in step in `page_other.py`.

**The default applications are set in the standard files**, not in
rc.xml: `mimeapps.list` (through GIO, as `xdg-mime` writes it) and
xdg-terminal-exec's `xdg-terminals.list`. Every toolkit, `xdg-open` and
the portals read them, so one choice holds everywhere, and Openbox has no
setting of its own to keep. The categories are GNOME's and KDE's: a
category is one type that chooses the applications offered, and the
chosen one takes the related types it opens (all `image/` types for an
image viewer, archives but not the documents that are zip files for an
archive manager). Only the applications made for the type are offered,
not those for its parent types (text editors for `text/calendar`).
`owbox-terminal` reads the terminals' list itself when xdg-terminal-exec
isn't installed, so the choice works without it.

**The Sound page goes through pactl**, PulseAudio's API, which PipeWire
serves too, so it works with either, needs nothing the volume keys don't,
and follows changes with `pactl subscribe`. It does what a desktop's sound
settings do (the devices, their volume, the input's level); pavucontrol
keeps each application's volume and the profiles.

**Super alone is a tap binding** (`<keybind key="Super_L" tap="yes">`), run
when the key is released with nothing pressed in between. Openbox runs a
binding of a modifier on its press, which breaks every Super+key binding,
so the new behavior is asked for with an attribute and an Openbox rc.xml
means what it meant.

**The panels mode belongs to the compositor.** A bar can't know about
Escape, clicks elsewhere or focus changes, and can't put itself above a
fullscreen window, so showing panels is owbox's job (TogglePanels), done
for any layer-shell bar rather than one program. The launcher runs with
it, so the second tap can close it instead of starting another. The dim
is a one pixel buffer stretched over the monitors that clicks go through,
so a click on a window under it goes to the window.

**wlroots, not a river window manager** (2026-11). River 0.4+ runs the
window manager as a separate process over a stable protocol, which is
Openbox's own shape on X, and would take over owbox's input routing,
backends and asynchronous configure. Not now: it can't hide panels or
close the launcher (the panels mode), it tells little about X windows
(no type, role, struts or EWMH states), it would mean rewriting owbox's
lower half, and river forbids AI-written contributions, so the protocol
extensions owbox would need can't be asked for the way owbox is
developed. Revisit if river reaches 1.0 with those extensions, or if
wlroots upgrades become a burden.

**The applications menu goes by category, not by the Desktop Menu
Specification** (2026-11). The specification builds menus from
`applications.menu` files, which desktop environments install (each its
own) and which need merge rules to read. owbox lists the desktop entries
under their main category, as Openbox's menu generators do: it works with
no menu package installed, and each application is in it once. Revisit if
people ask for their desktop environment's menu layout.

**Protocols left out** (2026-11). color-management and color-representation
(HDR and wide color): wlroots' support is new, and owbox's decorations and
menus would need color handling too. drm-lease (VR headsets): nothing to
test it on. transient-seat (a separate seat for each remote desktop
user): owbox has one seat, as Openbox has one pointer and keyboard.
xdg-toplevel-tag: tags for window rules, which few applications set;
owbox's per-application rules match the class, title and role. Revisit
each when applications or users need it.
