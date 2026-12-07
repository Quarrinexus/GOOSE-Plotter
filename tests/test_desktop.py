"""`--install-desktop`: the launcher files, made under a temporary home."""

import sys

import pytest
from PIL import Image

import goose_plotter
from goose_plotter import desktop


def test_linux_launcher_and_icons(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setattr(sys, "executable", "/home/a b/.venv/bin/python")
    entry = desktop.install("linux", home=tmp_path)
    assert entry == tmp_path / "share" / "applications" / "goose-plotter.desktop"
    text = entry.read_text()
    assert 'Exec="/home/a b/.venv/bin/python" -m goose_plotter\n' in text
    assert "Icon=goose-plotter\n" in text
    assert "StartupWMClass=Goose-plotter\n" in text
    icon = tmp_path / "share/icons/hicolor/128x128/apps/goose-plotter.png"
    assert Image.open(icon).size == (128, 128)


def test_desktop_quoting():
    assert desktop._desktop_quote("/usr/bin/python3") == "/usr/bin/python3"
    assert desktop._desktop_quote('/a "b"/$c') == r'"/a \\"b\\"/\\$c"'


def test_mac_app_bundle(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "executable", "/Users/me/it's/python")
    app = desktop.install("darwin", home=tmp_path)
    assert app == tmp_path / "Applications" / "GOOSE Plotter.app"
    script = app / "Contents" / "MacOS" / "goose-plotter"
    assert script.read_text().endswith("exec '/Users/me/it'\\''s/python' -m goose_plotter\n")
    assert script.stat().st_mode & 0o111
    assert "<string>goose-plotter</string>" in (app / "Contents" / "Info.plist").read_text()
    assert (app / "Contents" / "Resources" / "goose-plotter.icns").stat().st_size


def test_unknown_system_says_so(tmp_path):
    with pytest.raises(SystemExit, match="doesn't know"):
        desktop.install("plan9", home=tmp_path)


def test_flag_installs_instead_of_opening_the_window(monkeypatch, capsys):
    monkeypatch.setattr(desktop, "install", lambda: "/somewhere/goose-plotter.desktop")
    goose_plotter.main(["--install-desktop"])
    assert "Installed GOOSE Plotter: /somewhere/goose-plotter.desktop" in capsys.readouterr().out


def test_windows_start_menu_shortcut(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "Local"))
    monkeypatch.setattr(sys, "executable", r"C:\Users\O'Brien\python.exe")
    ran = []
    monkeypatch.setattr(desktop.subprocess, "run", lambda args, **kw: ran.append(args))
    link = desktop.install("win32", home=tmp_path)
    assert link.parts[-3:] == ("Start Menu", "Programs", "GOOSE Plotter.lnk")
    icon = tmp_path / "Local" / "goose-plotter" / "goose-plotter.ico"
    assert icon.stat().st_size
    script = ran[0][-1]
    assert "$s.Arguments = '-m goose_plotter'" in script
    assert r"'C:\Users\O''Brien\python.exe'" in script
    assert f"$s.IconLocation = '{icon}'" in script
