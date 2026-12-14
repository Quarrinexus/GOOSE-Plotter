"""Updating GOOSE Plotter itself, from GitHub, through uv.

Only a copy installed with `uv tool install` (README, Install) can update
itself: from Git it's `uv tool upgrade`, from the ZIP a reinstall of the
ZIP. A clone run with `uv run` is the developer's to `git pull`, and
anything else is left alone. Nothing here touches Tk, so the window runs
`check` and `install` on a thread of their own."""

import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

REPO = "Quarrinexus/GOOSE-Plotter"
BRANCH = "master"
ZIP_URL = f"https://github.com/{REPO}/archive/refs/heads/{BRANCH}.zip"
TIMEOUT = 10  # seconds per request; a lab machine may be offline
# Whether uv can replace the program's files while it runs; on Windows
# they're locked, so the update waits for it to close (install_at_exit).
WHILE_RUNNING = os.name != "nt"


@dataclass(frozen=True)
class Install:
    """How this copy was installed: `kind` "git", "zip", "copy" (a clone,
    run from its folder) or "other" (pip, say), and what it is."""

    kind: str
    version: str
    commit: str = ""  # a Git install's commit


def installed(prefix=None):
    """This copy's `Install`, from its package metadata and uv's receipt."""
    try:
        dist = metadata.distribution("goose-plotter")
    except metadata.PackageNotFoundError:
        return Install("other", "")
    try:
        origin = json.loads(dist.read_text("direct_url.json") or "{}")
    except ValueError:
        origin = {}
    if origin.get("dir_info", {}).get("editable"):
        return Install("copy", dist.version)
    if not (Path(prefix or sys.prefix) / "uv-receipt.toml").exists():
        return Install("other", dist.version)
    if origin.get("vcs_info", {}).get("vcs") == "git":
        return Install("git", dist.version, origin["vcs_info"].get("commit_id", ""))
    if "archive_info" in origin:
        return Install("zip", dist.version)
    return Install("other", dist.version)


def _get(url, accept=None):
    request = urllib.request.Request(url, headers={"User-Agent": "goose-plotter"})
    if accept:
        request.add_header("Accept", accept)
    with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
        return answer.read().decode("utf-8")


def _version_tuple(text):
    return tuple(int(n) for n in re.findall(r"\d+", text)[:3])


def check(install, get=_get):
    """What's newer on GitHub, e.g. "0.9.0" or "commit 1a2b3c4", or "" if
    nothing is. A Git install follows every commit; a ZIP install has no
    commit to compare, so only a new version number counts. Raises OSError
    when GitHub can't be reached."""
    if install.kind == "git":
        latest = get(
            f"https://api.github.com/repos/{REPO}/commits/{BRANCH}",
            accept="application/vnd.github.sha",
        ).strip()
        return f"commit {latest[:7]}" if latest and latest != install.commit else ""
    if install.kind == "zip":
        text = get(f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/pyproject.toml")
        found = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
        if found and _version_tuple(found[1]) > _version_tuple(install.version):
            return found[1]
        return ""
    raise ValueError(f"can't update a {install.kind} install")


def find_uv():
    """uv's path, or None. Started from the app menu, PATH may leave out
    where uv's installer puts it, so look there too."""
    found = shutil.which("uv")
    if found:
        return found
    name = "uv.exe" if os.name == "nt" else "uv"
    for folder in (Path.home() / ".local" / "bin", Path.home() / ".cargo" / "bin"):
        if (folder / name).is_file():
            return str(folder / name)
    return None


def command(install, uv="uv"):
    """The uv command that updates `install`, as README's Update gives it."""
    if install.kind == "git":
        return [uv, "tool", "upgrade", "goose-plotter"]
    if install.kind == "zip":
        return [uv, "tool", "install", "--reinstall", ZIP_URL]
    raise ValueError(f"can't update a {install.kind} install")


def manual(install):
    """What to type to update `install` by hand."""
    if install.kind == "copy":
        return "git pull in the project folder"
    if install.kind in ("git", "zip"):
        return " ".join(command(install))
    return "see Update in the README"


def install_now(install, run=subprocess.run):
    """Run the update; (worked, uv's last line of output)."""
    uv = find_uv()
    if not uv:
        return False, "uv wasn't found"
    try:
        done = run(
            command(install, uv),
            capture_output=True,
            text=True,
            timeout=600,
            **_no_window(),
        )
    except (OSError, subprocess.TimeoutExpired) as err:
        return False, str(err)
    lines = (done.stderr + done.stdout).strip().splitlines()
    return done.returncode == 0, lines[-1] if lines else ""


def install_at_exit(install, popen=subprocess.Popen, register=atexit.register):
    """Update once this process has ended. On Windows the running program's
    files are locked, so uv can't replace them while it runs; a detached
    shell waits a few seconds for it to close, then updates."""
    uv = find_uv()
    if not uv:
        return False
    line = subprocess.list2cmdline(command(install, uv))

    def start():
        popen(
            f"ping -n 4 127.0.0.1 >nul & {line}",
            shell=True,
            close_fds=True,
            creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )

    register(start)
    return True


def _no_window():
    """Keep a console window from flashing up on Windows."""
    return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
