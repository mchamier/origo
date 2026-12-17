"""Code markers: the files git lists under the project root, and the IDs their markers name.

A marker says that code implements or verifies spec objects. This module depends on the model and
the findings only, and it never raises: whatever it cannot read is left out, and a git failure
comes back as a message for the loader to report.
"""

import ast
import os
import re
import subprocess
import warnings
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from origo.findings import Location
from origo.model import ID_PATTERN, MARKER_FIELDS, MARKER_TARGETS, VERIFIES, ObjectType

GIT_TIMEOUT = 30
_BINARY_PROBE = 8000
_NOT_READ = "no marker was read: "
_ID_RE = re.compile(ID_PATTERN)
_LINE_END = re.compile(r"\r\n|\r|\n")
_COMMA = re.compile(r"[ \t]*,[ \t]*")
_MARKER_RE = re.compile(
    r"(?<!\w)origo:[ \t]+(" + "|".join(MARKER_TARGETS) + r")[ \t]+"
    r"([^ \t,]*(?:[ \t]*,[ \t]*[^ \t,]*)*)"
)


@dataclass(frozen=True)
class Marker:
    """One object named by one marker: the verb, the ID, and the file and line it stands on."""

    verb: str
    target: str
    location: Location


# --- the markers in one file's text ---------------------------------------------------------


def _named(listed: str) -> list[str]:
    """The IDs a marker's list names: none when any token breaks the ID pattern, and not the
    `_EXAMPLE` ones, which documentation uses to show a marker."""
    tokens = _COMMA.split(listed)
    if not all(_ID_RE.fullmatch(token) for token in tokens):
        return []
    return [token for token in tokens if not token.endswith("_EXAMPLE")]


def comment_markers(text: str) -> list[tuple[int, str, str]]:
    """Each (line, verb, ID) that a marker in the text names, once per line, in reading order.

    CRLF, CR and LF end a line; no other character does, as in an editor and in `ast`.
    """
    if "origo:" not in text:
        return []
    found: list[tuple[int, str, str]] = []
    for number, line in enumerate(_LINE_END.split(text), start=1):
        named = (
            (number, match.group(1), oid)
            for match in _MARKER_RE.finditer(line)
            for oid in _named(match.group(2))
        )
        found.extend(dict.fromkeys(named))
    return found


def _is_verifies_call(call: ast.Call) -> bool:
    """`mark.verifies(...)` or `<name>.mark.verifies(...)`, whatever it decorates."""
    func = call.func
    if not isinstance(func, ast.Attribute) or func.attr != VERIFIES:
        return False
    owner = func.value
    if isinstance(owner, ast.Name):
        return owner.id == "mark"
    return (
        isinstance(owner, ast.Attribute)
        and owner.attr == "mark"
        and isinstance(owner.value, ast.Name)
    )


def _parse(text: str) -> ast.Module | None:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # a SyntaxWarning is no reason to read no marker
            return ast.parse(text)
    except Exception:  # any parser failure: syntax, a null byte, nesting too deep, memory
        return None


def pytest_markers(text: str) -> list[tuple[int, str]]:
    """Each (call line, string) that a `mark.verifies` call of the Python text names, once."""
    if VERIFIES not in text:
        return []
    tree = _parse(text)
    if tree is None:
        return []
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and _is_verifies_call(n)]
    calls.sort(key=lambda call: (call.lineno, call.col_offset))
    found = [
        (call.lineno, arg.value)
        for call in calls
        for arg in call.args
        if isinstance(arg, ast.Constant)
        and isinstance(arg.value, str)
        and not (arg.value.endswith("_EXAMPLE") and _ID_RE.fullmatch(arg.value))
    ]
    return list(dict.fromkeys(found))


# --- the files git lists --------------------------------------------------------------------


def _why(stderr: bytes) -> str:
    for line in stderr.decode("utf-8", errors="replace").splitlines():
        if line.strip():
            return f": {line.strip()}"
    return ""


def _git(root: Path, args: list[str], env: Mapping[str, str]) -> tuple[bytes, str | None]:
    """The stdout of git run in root, or the reason it gave none."""
    try:
        done = subprocess.run(
            ["git", *args], cwd=root, env=env, capture_output=True, timeout=GIT_TIMEOUT
        )
    except OSError as err:
        return b"", f"git cannot be run: {err.strerror or err}"
    except subprocess.TimeoutExpired:
        return b"", f"git did not finish within {GIT_TIMEOUT:g} seconds"
    if done.returncode != 0:
        return b"", f"git exited with status {done.returncode}{_why(done.stderr)}"
    return done.stdout, None


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return ""


def _is_below(name: str) -> bool:
    path = Path(name)
    return bool(name) and not path.is_absolute() and ".." not in path.parts


def listed_files(root: Path) -> tuple[list[Path], str | None]:
    """The files git lists under root, absolute, sorted, once, and why it listed none.

    With no `.git` entry in root or above it there is no repository: no files and no reason, and
    git does not run. In a repository git runs without the variables that pick another one.
    """
    root = root.absolute()
    if not any(os.path.lexists(top / ".git") for top in (root, *root.parents)):
        return [], None
    out, problem = _git(root, ["rev-parse", "--local-env-vars"], os.environ)
    if problem is None:
        dropped = out.decode("utf-8", errors="replace").split()
        env = {name: value for name, value in os.environ.items() if name not in dropped}
        listing = ["ls-files", "-z", "--cached", "--others", "--exclude-standard"]
        out, problem = _git(root, listing, env)
    if problem is not None:
        return [], _NOT_READ + problem
    names = (_decode(raw) for raw in out.split(b"\0"))
    return sorted({root / name for name in names if _is_below(name)}), None


# --- the scan -------------------------------------------------------------------------------


def _read_text(path: Path) -> str | None:
    """The text of a regular file that is not binary and is valid UTF-8, else None."""
    try:
        if path.is_symlink() or not path.is_file():
            return None
        with path.open("rb") as handle:
            head = handle.read(_BINARY_PROBE)
            data = None if b"\0" in head else head + handle.read()
        return None if data is None else data.decode("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return None


def _file_markers(path: Path, text: str) -> list[Marker]:
    found = [Marker(verb, oid, Location(path, line)) for line, verb, oid in comment_markers(text)]
    if path.name.endswith(".py"):
        found += [Marker(VERIFIES, oid, Location(path, line)) for line, oid in pytest_markers(text)]
    return found


def scan_markers(root: Path, skip: tuple[Path, ...]) -> tuple[tuple[Marker, ...], str | None]:
    """The markers of the files git lists under root, except those under a skip directory.

    Sorted by path, line, verb and target, each once; with the reason when git listed no file.
    """
    files, problem = listed_files(root)
    found: set[Marker] = set()
    for path in files:
        text = None if any(path.is_relative_to(under) for under in skip) else _read_text(path)
        if text is not None:
            found.update(_file_markers(path, text))
    ordered = sorted(found, key=lambda m: (m.location.path, m.location.line or 0, m.verb, m.target))
    return tuple(ordered), problem


def locations_by_id(
    markers: Iterable[Marker], root: Path, types: Mapping[str, ObjectType]
) -> dict[str, dict[str, list[str]]]:
    """For each ID, its computed key (`MARKER_FIELDS`, in that order) and the `<path>:<line>`
    strings of the markers that name it, path relative to root, sorted by path then line number.

    A marker counts only when its target's type is one its verb accepts, so a key appears only
    with a location.
    """
    root = root.absolute()
    found: dict[str, dict[str, set[tuple[str, int]]]] = {}
    for item in markers:
        kind = types.get(item.target)
        if kind is None or kind not in MARKER_TARGETS[item.verb]:
            continue
        where = (item.location.path.relative_to(root).as_posix(), item.location.line or 0)
        found.setdefault(item.target, {}).setdefault(MARKER_FIELDS[item.verb], set()).add(where)
    return {
        oid: {
            key: [f"{path}:{line}" for path, line in sorted(by_key[key])]
            for key in MARKER_FIELDS.values()
            if key in by_key
        }
        for oid, by_key in found.items()
    }
