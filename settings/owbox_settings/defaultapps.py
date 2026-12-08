# defaultapps.py for owbox-settings
# Copyright (c) 2026 owbox contributors
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

"""The default applications, in the standard places every desktop and
toolkit reads: mimeapps.list (the MIME Applications Associations
specification, through GIO, as xdg-mime and xdg-settings write it) and
xdg-terminals.list (xdg-terminal-exec's, which owbox-terminal reads)."""

import os
from gettext import gettext as _

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

try:
    gi.require_version("GioUnix", "2.0")
    from gi.repository import GioUnix  # noqa: E402
    DesktopAppInfo = GioUnix.DesktopAppInfo
except (ValueError, ImportError):
    # GLib before 2.86
    DesktopAppInfo = Gio.DesktopAppInfo

# Archives, for the archive manager: an archive manager also opens
# documents that are zip files (OpenDocument, Office), which it mustn't
# take
ARCHIVES = [
    "application/zip", "application/x-7z-compressed", "application/vnd.rar",
    "application/x-rar", "application/x-tar", "application/x-compressed-tar",
    "application/x-bzip-compressed-tar", "application/x-bzip2-compressed-tar",
    "application/x-bzip3-compressed-tar", "application/x-xz-compressed-tar",
    "application/x-zstd-compressed-tar", "application/x-lzma-compressed-tar",
    "application/x-lz4-compressed-tar", "application/x-lzip-compressed-tar",
    "application/x-tarz", "application/gzip", "application/x-bzip",
    "application/x-bzip2", "application/x-bzip3", "application/x-xz",
    "application/zstd", "application/x-lzma", "application/x-lz4",
    "application/x-lzip", "application/x-compress", "application/x-cpio",
    "application/x-archive", "application/x-arj", "application/x-lha",
    "application/vnd.ms-cab-compressed",
]

# (name, title, the type whose applications are offered, the other types
# the chosen one becomes the default for when it opens them: a list, or
# the start of their names).  As GNOME's and KDE's default applications.
CATEGORIES = [
    ("browser", _("Web browser"), "x-scheme-handler/http",
     ["x-scheme-handler/https", "text/html", "application/xhtml+xml"]),
    ("email", _("Email"), "x-scheme-handler/mailto", []),
    ("calendar", _("Calendar"), "text/calendar", []),
    ("files", _("File manager"), "inode/directory", []),
    ("terminal", _("Terminal"), None, None),
    ("editor", _("Text editor"), "text/plain", []),
    ("images", _("Image viewer"), "image/png", "image/"),
    ("music", _("Music"), "audio/mpeg", "audio/"),
    ("video", _("Video"), "video/mp4", "video/"),
    ("pdf", _("PDF viewer"), "application/pdf", []),
    ("archives", _("Archive manager"), "application/zip", ARCHIVES),
]


def _dirs(home, dirs, default):
    return [home] + [d for d in (os.environ.get(dirs) or default).split(":")
                     if d]


def config_dirs():
    return _dirs(GLib.get_user_config_dir(), "XDG_CONFIG_DIRS", "/etc/xdg")


def data_dirs():
    return _dirs(GLib.get_user_data_dir(), "XDG_DATA_DIRS",
                 "/usr/local/share:/usr/share")


def current_desktops():
    return [d.lower() for d in
            os.environ.get("XDG_CURRENT_DESKTOP", "").split(":") if d]


def list_files(dirs, name):
    """The files of a list named name in dirs, in the order of their
    priority: the current desktops' own first in each"""
    files = []
    for d in dirs:
        for desktop in current_desktops():
            files.append(os.path.join(d, "%s-%s" % (desktop, name)))
        files.append(os.path.join(d, name))
    return files


def application(app_id):
    """The installed application with this desktop file ID, or None (not
    installed, hidden, or its TryExec missing)"""
    try:
        return DesktopAppInfo.new(app_id)
    except (TypeError, GLib.Error):
        return None


# ---- MIME types ----

def mimeapps_files():
    return (list_files(config_dirs(), "mimeapps.list") +
            list_files([os.path.join(d, "applications")
                        for d in data_dirs()], "mimeapps.list"))


def listed_defaults(mime):
    """The desktop file IDs that mimeapps.list files make the default for
    a type, with their file, in the order of their priority"""
    ids = []
    for path in mimeapps_files():
        kf = GLib.KeyFile()
        try:
            kf.load_from_file(path, GLib.KeyFileFlags.NONE)
            ids += [(i, path) for i in
                    kf.get_string_list("Default Applications", mime)]
        except GLib.Error:
            continue
    return ids


def default_for(mime):
    """The application that opens a type, the default or GIO's choice"""
    return Gio.AppInfo.get_default_for_type(mime, False)


def missing_default(mime):
    """The desktop file ID set as the default for a type that isn't
    installed, when it is in the way of the one used, or None"""
    for app_id, path in listed_defaults(mime):
        if application(app_id):
            return None
        return app_id
    return None


def default_source(mime):
    """The mimeapps.list that sets the default for a type, or None"""
    for app_id, path in listed_defaults(mime):
        if application(app_id):
            return path
    return None


def applications_for(mime):
    """The applications for a type, by their name: those that say they
    open it, or are associated with it in mimeapps.list, not those that
    open its parent types (text editors for text/calendar); shown in
    menus, or the default"""
    current = default_for(mime)
    current = current.get_id() if current else None
    apps = {app.get_id(): app
            for app in Gio.AppInfo.get_recommended_for_type(mime)
            if app.get_id() and (app.should_show() or
                                 app.get_id() == current)}
    return sorted(apps.values(), key=lambda a: a.get_name().casefold())


def types_to_set(app, mime, others):
    """The types an application becomes the default for: the category's
    type, and the others it opens"""
    supported = app.get_supported_types() or []
    if isinstance(others, str):
        extra = [t for t in supported if t.startswith(others)]
    else:
        extra = [t for t in others if t in supported]
    return [mime] + [t for t in extra if t != mime]


def set_default(app, mime, others):
    """Make an application the default for a category's types, in the
    user's mimeapps.list"""
    for t in types_to_set(app, mime, others):
        app.set_as_default_for_type(t)


# ---- terminals ----

TERMINALS_LIST = "xdg-terminals.list"


def terminal_list_files():
    """xdg-terminal-exec's lists: the configuration's, then those that
    come with the system"""
    return (list_files(config_dirs(), TERMINALS_LIST) +
            list_files([os.path.join(d, "xdg-terminal-exec")
                        for d in data_dirs()[1:]], TERMINALS_LIST))


def is_terminal(app):
    return "TerminalEmulator" in (app.get_categories() or "").split(";")


def listed_terminals():
    """The terminals the lists choose, by desktop file ID, in the order of
    their priority (exclusions and directives left out)"""
    ids = []
    for path in terminal_list_files():
        try:
            with open(path) as f:
                lines = f.read().splitlines()
        except OSError:
            continue
        for line in lines:
            line = line.strip()
            if not line or line[0] in "#+-/":
                continue
            app_id = line.split(":", 1)[0]
            if app_id not in ids:
                ids.append(app_id)
    return ids


def chosen_terminal():
    """The terminal the lists choose (the first installed one), or None"""
    for app_id in listed_terminals():
        app = application(app_id)
        if app and is_terminal(app):
            return app
    return None


def terminals():
    """The installed terminal emulators, by their name"""
    apps = {a.get_id(): a for a in Gio.AppInfo.get_all()
            if a.get_id() and a.should_show() and is_terminal(a)}
    chosen = chosen_terminal()
    if chosen:
        apps.setdefault(chosen.get_id(), chosen)
    return sorted(apps.values(), key=lambda a: a.get_name().casefold())


def set_terminal(app_id):
    """Put a terminal first in the user's xdg-terminals.list, keeping the
    rest of it"""
    path = os.path.join(GLib.get_user_config_dir(), TERMINALS_LIST)
    try:
        with open(path) as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        lines = ["# The preferred terminal emulators, the first installed "
                 "one is used", "# (xdg-terminal-exec, owbox-terminal)"]
    lines = [line for line in lines
             if line.strip().split(":", 1)[0] != app_id]
    # after the comments at the top
    at = 0
    while at < len(lines) and lines[at].lstrip().startswith("#"):
        at += 1
    lines.insert(at, app_id)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, path)
