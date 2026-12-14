"""Updating itself: telling installs apart, what's newer, the uv commands,
and the window's Updates controls, with GitHub and uv stood in for."""

import json
import subprocess
import time
from types import SimpleNamespace

import pytest

from goose_plotter import updater
from goose_plotter.updater import Install


def fake_dist(monkeypatch, origin, version="0.8.0"):
    dist = SimpleNamespace(
        version=version,
        read_text=lambda name: json.dumps(origin) if origin is not None else None,
    )
    monkeypatch.setattr(updater.metadata, "distribution", lambda name: dist)


def test_tells_installs_apart(tmp_path, monkeypatch):
    tool = tmp_path / "tool"
    tool.mkdir()
    (tool / "uv-receipt.toml").write_text("[tool]\n")
    git = {"url": "x", "vcs_info": {"vcs": "git", "commit_id": "abc123"}}
    fake_dist(monkeypatch, git)
    assert updater.installed(tool) == Install("git", "0.8.0", "abc123")
    assert updater.installed(tmp_path).kind == "other"  # no uv receipt: pip, say
    fake_dist(monkeypatch, {"url": updater.ZIP_URL, "archive_info": {}})
    assert updater.installed(tool) == Install("zip", "0.8.0")
    fake_dist(monkeypatch, {"url": "file:///src", "dir_info": {"editable": True}})
    assert updater.installed(tmp_path) == Install("copy", "0.8.0")
    fake_dist(monkeypatch, None)
    assert updater.installed(tool).kind == "other"


def test_a_git_install_follows_every_commit():
    asked = []

    def get(url, accept=None):
        asked.append((url, accept))
        return "abc123\n"

    assert updater.check(Install("git", "0.8.0", "abc123"), get) == ""
    assert updater.check(Install("git", "0.8.0", "0ld"), get) == "commit abc123"
    assert asked[0] == (
        "https://api.github.com/repos/Quarrinexus/GOOSE-Plotter/commits/master",
        "application/vnd.github.sha",
    )


def test_a_zip_install_follows_the_version_number():
    def get(url, accept=None):
        assert url.endswith("/master/pyproject.toml")
        return '[project]\nname = "goose-plotter"\nversion = "0.10.0"\n'

    assert updater.check(Install("zip", "0.9.1"), get) == "0.10.0"  # not as text
    assert updater.check(Install("zip", "0.10.0"), get) == ""
    assert updater.check(Install("zip", "1.0.0"), get) == ""


def test_offline_is_an_os_error():
    def get(url, accept=None):
        raise OSError("no network")

    with pytest.raises(OSError):
        updater.check(Install("git", "0.8.0", "a"), get)
    with pytest.raises(ValueError):
        updater.check(Install("copy", "0.8.0"), get)


def test_commands_are_the_readme_ones():
    assert updater.command(Install("git", "1")) == [
        "uv",
        "tool",
        "upgrade",
        "goose-plotter",
    ]
    assert updater.command(Install("zip", "1"), "/bin/uv") == [
        "/bin/uv",
        "tool",
        "install",
        "--reinstall",
        updater.ZIP_URL,
    ]
    assert updater.manual(Install("copy", "1")) == "git pull in the project folder"
    assert updater.manual(Install("other", "1")) == "see Update in the README"


def test_install_now_runs_uv(monkeypatch):
    monkeypatch.setattr(updater, "find_uv", lambda: "/bin/uv")
    ran = []

    def run(args, **kw):
        ran.append(args)
        return SimpleNamespace(
            returncode=0, stdout="", stderr="Updated goose-plotter\n"
        )

    assert updater.install_now(Install("git", "1"), run) == (
        True,
        "Updated goose-plotter",
    )
    assert ran == [["/bin/uv", "tool", "upgrade", "goose-plotter"]]

    def fails(args, **kw):
        raise subprocess.TimeoutExpired(args, 600)

    assert updater.install_now(Install("git", "1"), fails)[0] is False
    monkeypatch.setattr(updater, "find_uv", lambda: None)
    assert updater.install_now(Install("git", "1"), run) == (False, "uv wasn't found")


def test_install_at_exit_waits_for_the_program_to_close(monkeypatch):
    monkeypatch.setattr(updater, "find_uv", lambda: "uv")
    registered, started = [], []
    assert updater.install_at_exit(
        Install("git", "1"),
        popen=lambda line, **kw: started.append(line),
        register=registered.append,
    )
    assert not started  # nothing runs until exit
    registered[0]()
    assert started == ["ping -n 4 127.0.0.1 >nul & uv tool upgrade goose-plotter"]


def wait_for(app, done):
    for _ in range(100):
        app.update()
        if done():
            return
        time.sleep(0.02)
    raise AssertionError("the update check never finished")


@pytest.fixture
def git_install(monkeypatch):
    install = Install("git", "0.8.0", "0ld")
    monkeypatch.setattr(updater, "installed", lambda: install)
    monkeypatch.setattr(updater, "WHILE_RUNNING", True)
    return install


def test_check_now_installs_an_update(app, git_install, monkeypatch):
    monkeypatch.setattr(updater, "check", lambda install: "commit abc1234")
    ran = []
    monkeypatch.setattr(
        updater, "install_now", lambda install: ran.append(install) or (True, "")
    )
    app.check_updates(asked=True)
    wait_for(app, lambda: app.updated)
    assert ran == [git_install]
    assert (
        app.status["text"] == "Updated (commit abc1234): it's used from the next start."
    )
    app.check_updates(asked=True)  # not installed twice
    assert ran == [git_install]


def test_check_now_says_when_its_up_to_date_or_offline(app, git_install, monkeypatch):
    monkeypatch.setattr(updater, "check", lambda install: "")
    app.check_updates(asked=True)
    wait_for(app, lambda: app.update_job is None)
    assert app.status["text"] == "GOOSE Plotter is up to date (0.8.0)."

    def offline(install):
        raise OSError("no network")

    monkeypatch.setattr(updater, "check", offline)
    app.check_updates(asked=True)
    wait_for(app, lambda: app.update_job is None)
    assert app.status["text"].startswith("Couldn't reach GitHub")
    app._say("")
    app.check_updates()  # at start: quiet when offline
    wait_for(app, lambda: app.update_job is None)
    assert app.status["text"] == ""


def test_on_windows_it_updates_once_closed(app, git_install, monkeypatch):
    monkeypatch.setattr(updater, "WHILE_RUNNING", False)
    monkeypatch.setattr(updater, "check", lambda install: "commit abc1234")
    monkeypatch.setattr(updater, "install_now", lambda install: pytest.fail("now"))
    monkeypatch.setattr(updater, "install_at_exit", lambda install: True)
    app.check_updates()
    wait_for(app, lambda: app.updated)
    assert app.status["text"] == (
        "Update found (commit abc1234): it's installed when GOOSE Plotter closes."
    )


def test_a_failed_update_says_how_to_do_it_by_hand(app, git_install, monkeypatch):
    monkeypatch.setattr(updater, "check", lambda install: "commit abc1234")
    monkeypatch.setattr(updater, "install_now", lambda install: (False, "boom"))
    app.check_updates()
    wait_for(app, lambda: app.update_job is None)
    assert app.status["text"] == (
        "Couldn't update (boom). To update by hand: uv tool upgrade goose-plotter"
    )
    assert not app.updated


def test_a_copy_of_the_code_isnt_updated(app, monkeypatch):
    monkeypatch.setattr(updater, "installed", lambda: Install("copy", "0.8.0"))
    monkeypatch.setattr(updater, "check", lambda install: pytest.fail("checked"))
    app.check_updates(asked=True)
    assert app.update_job is None
    assert app.status["text"] == (
        "This copy doesn't update by itself: git pull in the project folder."
    )


def test_update_by_itself_is_remembered(app, settings_file, monkeypatch):
    monkeypatch.setattr(updater, "installed", lambda: Install("copy", "0.8.0"))
    app.auto_update.set(True)
    app._set_auto_update()
    assert json.loads(settings_file.read_text())["auto_update"] is True
