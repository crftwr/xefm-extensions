"""Running ``git`` and reading what it prints. Nothing here imports XeFM, so
the whole module is testable against a scratch repository."""

import os
import subprocess
import threading
import time
import unicodedata
from typing import NamedTuple

#: Seconds a ``git`` call may take before its answer is given up on. A
#: listing waits for nothing, but a stuck ``git status`` in a huge tree would
#: keep a worker busy.
TIMEOUT = 10


class GitError(Exception):
    """``git`` failed, timed out or is not installed."""


def run(cwd, *args, timeout=TIMEOUT, text=True) -> str | bytes:
    """``git <args>`` in ``cwd``; its standard output. Raises GitError."""
    try:
        done = subprocess.run(
            ["git", "-c", "core.quotepath=off", *args], cwd=str(cwd),
            capture_output=True, text=text, timeout=timeout,
            encoding="utf-8" if text else None,
            errors="surrogateescape" if text else None)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise GitError(str(e)) from e
    if done.returncode != 0:
        err = done.stderr if text else done.stderr.decode("utf-8", "replace")
        raise GitError(err.strip() or f"git {args[0]} failed")
    return done.stdout


def nfc(name: str) -> str:
    """Git and the file system can disagree on how an accented name is
    composed (macOS); names are compared composed."""
    return unicodedata.normalize("NFC", name)


class WorkTree(NamedTuple):
    """Where a folder is in its repository: the top, and the folder's path
    below it (``""`` at the top, else ending in ``/``)."""
    top: str
    prefix: str


def work_tree(directory) -> WorkTree | None:
    """The working tree ``directory`` is in, or None — not in one, inside
    ``.git``, or no ``git``."""
    try:
        out = run(directory, "rev-parse", "--show-toplevel", "--show-prefix")
    except GitError:
        return None
    lines = out.split("\n")
    if len(lines) < 2 or not lines[0]:
        return None
    return WorkTree(lines[0], lines[1])


def in_work_tree(directory) -> bool:
    """Whether ``directory`` is inside a working tree, by looking for
    ``.git`` above it — no process, since it runs for every folder opened."""
    return top_of(directory) is not None


def top_of(directory) -> str | None:
    """The top of the working tree ``directory`` is in, found by looking for
    ``.git`` above it (a folder, or the file a linked worktree or a
    submodule has) — no process. None outside one, and inside ``.git``."""
    path = os.path.realpath(os.path.abspath(str(directory)))
    while True:
        if os.path.basename(path) == ".git":
            return None
        if os.path.exists(os.path.join(path, ".git")):
            return path
        parent = os.path.dirname(path)
        if parent == path:
            return None
        path = parent


# --- status ----------------------------------------------------------------- #

#: Status letters, most important first: a folder shows the first that any
#: change inside it has.
ORDER = "UMDRA?"

_CONFLICTS = {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}


def letter(xy: str) -> str:
    """One letter for a porcelain ``XY`` code. Staged and unstaged are not
    told apart: a file is Modified whether or not the change is added."""
    if xy in _CONFLICTS:
        return "U"
    if xy == "??":
        return "?"
    for code in "RDA":
        if code in xy:
            return code
    if "C" in xy:
        return "A"
    return "M"


def status(top, untracked_files: bool = False) -> list[tuple[str, str]]:
    """``(letter, path)`` for every change in the repository at ``top``,
    paths relative to it with ``/``. An untracked folder is one entry
    ending in ``/``, unless ``untracked_files`` lists each file in it."""
    out = run(top, "status", "--porcelain=v1", "-z", "--ignore-submodules=dirty",
              *(["--untracked-files=all"] if untracked_files else []))
    items = out.split("\0")
    changes, i = [], 0
    while i < len(items):
        item = items[i]
        i += 1
        if len(item) < 4:
            continue
        xy, path = item[:2], item[3:]
        if "R" in xy or "C" in xy:
            i += 1                      # the old path of a rename follows
        changes.append((letter(xy), path))
    return changes


#: Seconds a repository's ``git status`` answers for. A listing asks once
#: per folder, and a flat list of a whole tree holds thousands of folders:
#: one ``git status`` of the repository answers all of them, where one per
#: folder started thousands of processes - and each start pauses every
#: thread of a free-threaded Python, the UI thread among them. Short, so the
#: re-list that follows a save (the file monitor waits 200 ms) still asks
#: git again.
STATUS_REUSE = 1.0

_status_lock = threading.Lock()
#: ``top -> (when the run started, {prefix: {name: letter}})``.
_status_cache: dict[str, tuple[float, dict]] = {}
#: ``top -> lock`` held while that repository's ``git status`` runs, so
#: two folders asked for at once share the run.
_status_runs: dict[str, threading.Lock] = {}


def _by_folder(changes) -> dict[str, dict[str, str]]:
    """``{prefix: {name: letter}}``: for every folder holding a change, each
    of its entries with the most important change inside it. ``prefix`` is
    ``""`` at the top, else the folder's path ending in ``/``."""
    out: dict[str, dict[str, str]] = {}
    for code, path in changes:
        parts = [nfc(p) for p in path.rstrip("/").split("/")]
        for depth in range(len(parts)):
            prefix = "".join(p + "/" for p in parts[:depth])
            name = parts[depth]
            best = out.setdefault(prefix, {})
            if name not in best or ORDER.index(code) < ORDER.index(best[name]):
                best[name] = code
    return out


def _folder_index(top: str) -> dict[str, dict[str, str]]:
    """The changes of the repository at ``top``, by folder - one ``git
    status`` per repository, reused for :data:`STATUS_REUSE` seconds.
    Raises GitError."""
    with _status_lock:
        run_lock = _status_runs.setdefault(top, threading.Lock())
    with run_lock:
        found = _status_cache.get(top)
        if found is not None and time.monotonic() - found[0] < STATUS_REUSE:
            return found[1]
        started = time.monotonic()
        # Every untracked file, not the folder that holds them: a folder
        # inside an untracked one needs its own entries marked.
        index = _by_folder(status(top, untracked_files=True))
        _status_cache[top] = (started, index)
        return index


def forget_status() -> None:
    """Drop every repository's reused ``git status``: the next question asks
    git again."""
    with _status_lock:
        _status_cache.clear()


def folder_status(directory, names) -> list[str | None]:
    """One letter per name in ``directory`` — the file's, or for a folder
    the most important one of the changes inside it — or None."""
    top = top_of(directory)
    if top is None:
        return [None] * len(names)
    rel = os.path.relpath(os.path.realpath(os.path.abspath(str(directory))), top)
    prefix = "" if rel == "." else rel.replace(os.sep, "/") + "/"
    try:
        best = _folder_index(top).get(nfc(prefix), {})
    except GitError:
        return [None] * len(names)
    return [best.get(nfc(name)) for name in names]


# --- revisions -------------------------------------------------------------- #

def commit_of(top, rev: str) -> str:
    """The full commit id ``rev`` names. Raises GitError."""
    return run(top, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}").strip()


def has_object(top, rev: str, path: str) -> bool:
    try:
        run(top, "cat-file", "-e", f"{rev}:{path}")
        return True
    except GitError:
        return False


class Ref(NamedTuple):
    rev: str          # what to hand git
    label: str        # what the list shows


def refs(top, recent: int = 50) -> list[Ref]:
    """HEAD, then branches, remote branches and tags, then the last
    ``recent`` commits."""
    out = [Ref("HEAD", "HEAD")]
    listing = run(top, "for-each-ref", "--sort=-committerdate",
                  "--format=%(refname)%00%(refname:short)",
                  "refs/heads", "refs/remotes", "refs/tags")
    for line in listing.splitlines():
        full, _, short = line.partition("\0")
        if full.endswith("/HEAD"):
            continue
        kind = ("branch" if full.startswith("refs/heads/") else
                "remote" if full.startswith("refs/remotes/") else "tag")
        out.append(Ref(short, f"{short}  ({kind})"))
    log = run(top, "log", f"-n{recent}", "--format=%h%x00%ad%x00%s", "--date=short")
    for line in log.splitlines():
        short, date, subject = (line.split("\0") + ["", ""])[:3]
        out.append(Ref(short, f"{short}  {date}  {subject}"))
    return out


class Commit(NamedTuple):
    """One commit of a file's history: the file's path in it, and in its
    parent (None where the commit added the file)."""
    id: str
    short: str
    date: str
    author: str
    subject: str
    path: str
    old_path: str | None

    @property
    def label(self) -> str:
        return f"{self.short}  {self.date}  {self.author}  {self.subject}"


def history(top, path: str, limit: int = 200) -> list[Commit]:
    """The commits that changed ``path`` (relative to ``top``), newest
    first, following renames."""
    out = run(top, "log", "--follow", f"-n{limit}", "--date=short",
              "--format=%x1e%H%x1f%h%x1f%ad%x1f%an%x1f%s", "--name-status",
              "--", path)
    commits = []
    for record in out.split("\x1e")[1:]:
        head, _, body = record.partition("\n")
        fields = head.split("\x1f")
        if len(fields) < 5:
            continue
        status_line = next((ln for ln in body.splitlines() if ln.strip()), "")
        parts = status_line.split("\t")
        code = parts[0][:1] if parts else ""
        if code in ("R", "C") and len(parts) >= 3:
            new, old = parts[2], parts[1]
        elif len(parts) >= 2:
            new = parts[1]
            old = None if code == "A" else new
        else:
            new, old = path, path
        commits.append(Commit(*fields[:5], new, old))
    return commits


# --- URIs ------------------------------------------------------------------- #

def _home() -> str:
    return os.path.expanduser("~").replace("\\", "/").rstrip("/")


def uri(top, rev: str, path: str = "") -> str:
    """``git://<top>#<rev>:<path>`` — git's own ``<rev>:<path>``, after the
    repository it is in. A repository in the home folder is written from
    ``~``, as the pane header writes a home folder."""
    top = str(top).replace("\\", "/")
    home = _home()
    if home and (top == home or top.startswith(home + "/")):
        top = "~" + top[len(home):]
    return f"git://{top}#{rev}:{path.strip('/')}"


def split_uri(text: str) -> tuple[str, str, str] | None:
    """``(top, rev, path)`` of a ``git://`` URI, ``top`` with ``~`` expanded,
    or None."""
    if not text.startswith("git://"):
        return None
    top, sep, rest = text[len("git://"):].partition("#")
    rev, sep2, path = rest.partition(":")
    if not sep or not sep2 or not top or not rev:
        return None
    if top == "~" or top.startswith("~/"):
        top = _home() + top[1:]
    return top, rev, path.strip("/")
