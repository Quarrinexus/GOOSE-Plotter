"""`goose-plotter --install-desktop`: an app launcher in the system's menu.

Each launcher runs this Python with `-m goose_plotter`, so it starts the
copy it was installed from (the `uv tool` one, or a checkout's `.venv`),
and keeps working after `uv tool upgrade`, which keeps that Python.
"""

import os
import subprocess
import sys
from pathlib import Path

from PIL import Image

NAME = "GOOSE Plotter"
ICON = Path(__file__).with_name("icon.png")
COMMENT = "Plot columns of oscillation data files"


def install(platform=sys.platform, home=None):
    """Install the launcher for `platform`, returning the file made."""
    home = Path(home) if home else Path.home()
    if platform.startswith("linux") or "bsd" in platform:
        return install_linux(home)
    if platform == "darwin":
        return install_mac(home)
    if platform == "win32":
        return install_windows(home)
    raise SystemExit(f"--install-desktop doesn't know this system ({platform})")


def _python(windowed=False):
    """This Python; on Windows its pythonw.exe, which opens no console."""
    python = Path(sys.executable)
    if windowed:
        quiet = python.with_name("pythonw.exe")
        if quiet.exists():
            return quiet
    return python


# --- Linux (freedesktop) ----------------------------------------------------


def _desktop_quote(arg):
    """An Exec argument, quoted as the Desktop Entry spec asks."""
    arg = str(arg)
    if not any(c in arg for c in ' \t\n"\'\\><~|&;$*?#()`'):
        return arg
    for c in '\\"`$':
        arg = arg.replace(c, "\\" + c)
    # In a .desktop file a backslash is itself escaped once more.
    return '"' + arg.replace("\\", "\\\\") + '"'


def install_linux(home):
    data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local" / "share")
    icons = data / "icons" / "hicolor"
    with Image.open(ICON) as image:
        for size in (48, 128, 256):
            folder = icons / f"{size}x{size}" / "apps"
            folder.mkdir(parents=True, exist_ok=True)
            image.resize((size, size), Image.LANCZOS).save(folder / "goose-plotter.png")
    exec_line = " ".join(_desktop_quote(a) for a in (_python(), "-m", "goose_plotter"))
    entry = data / "applications" / "goose-plotter.desktop"
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={NAME}\n"
        f"Comment={COMMENT}\n"
        f"Exec={exec_line}\n"
        "Icon=goose-plotter\n"
        "Terminal=false\n"
        "Categories=Science;Physics;\n"
        # Tk's className="goose-plotter" gives this WM_CLASS class, so the
        # running window groups under the launcher's icon.
        "StartupWMClass=Goose-plotter\n",
        encoding="utf-8",
    )
    # Menus mostly notice on their own; these just hurry them along.
    for command in (
        ["update-desktop-database", str(entry.parent)],
        ["gtk-update-icon-cache", "-q", "-t", str(icons)],
    ):
        try:
            subprocess.run(command, check=False, capture_output=True, timeout=30)
        except OSError, subprocess.TimeoutExpired:
            pass
    return entry


# --- macOS ------------------------------------------------------------------


def install_mac(home):
    app = home / "Applications" / f"{NAME}.app"
    contents = app / "Contents"
    (contents / "MacOS").mkdir(parents=True, exist_ok=True)
    (contents / "Resources").mkdir(parents=True, exist_ok=True)
    with Image.open(ICON) as image:
        image.save(contents / "Resources" / "goose-plotter.icns")
    script = contents / "MacOS" / "goose-plotter"
    python = str(_python()).replace("'", "'\\''")
    script.write_text(f"#!/bin/sh\nexec '{python}' -m goose_plotter\n", encoding="utf-8")
    script.chmod(0o755)
    (contents / "Info.plist").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"'
        ' "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
        '<plist version="1.0">\n<dict>\n'
        f"  <key>CFBundleName</key><string>{NAME}</string>\n"
        f"  <key>CFBundleDisplayName</key><string>{NAME}</string>\n"
        "  <key>CFBundleIdentifier</key><string>io.github.quarrinexus.goose-plotter</string>\n"
        "  <key>CFBundleExecutable</key><string>goose-plotter</string>\n"
        "  <key>CFBundleIconFile</key><string>goose-plotter</string>\n"
        "  <key>CFBundlePackageType</key><string>APPL</string>\n"
        "  <key>NSHighResolutionCapable</key><true/>\n"
        "</dict>\n</plist>\n",
        encoding="utf-8",
    )
    return app


# --- Windows ----------------------------------------------------------------


def install_windows(home):
    appdata = Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming")
    local = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
    icon = local / "goose-plotter" / "goose-plotter.ico"
    icon.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(ICON) as image:
        image.save(icon, sizes=[(16, 16), (32, 32), (48, 48), (128, 128)])
    link = appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / f"{NAME}.lnk"
    link.parent.mkdir(parents=True, exist_ok=True)

    def ps(text):
        return "'" + str(text).replace("'", "''") + "'"

    script = (
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut("
        f"{ps(link)}); "
        f"$s.TargetPath = {ps(_python(windowed=True))}; "
        "$s.Arguments = '-m goose_plotter'; "
        f"$s.WorkingDirectory = {ps(home)}; "
        f"$s.IconLocation = {ps(icon)}; "
        f"$s.Description = {ps(COMMENT)}; "
        "$s.Save()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
        check=True,
    )
    return link
