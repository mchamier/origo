"""Source-structure rules: where components live, what they use, and code outside its component."""

import errno
import posixpath
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from origo.code_markers import Marker
from origo.findings import RULE_SEVERITY, Finding
from origo.model import IMPLEMENTS, Arch, Design
from origo.store import LoadedObject, Spec

# --- one location value ---------------------------------------------------------------------


def _text_problem(value: str, shown: str) -> str | None:
    """The first problem that the text of a value alone shows."""
    glob = next((c for c in value if c in "*?"), None)
    problems = (
        (not value.strip(), f"location value '{shown}' is empty"),
        ("\0" in value, f"location value '{shown}' holds a NUL byte"),
        (
            value.startswith("/"),
            f"location value '{shown}' is absolute; write it relative to the project root",
        ),
        ("\\" in value, f"location value '{shown}' holds a backslash; write / as the separator"),
        (".." in value.split("/"), f"location value '{shown}' has a '..' segment"),
        ("::" in value, f"location value '{shown}' holds '::'; location names no symbol"),
        (glob is not None, f"location value '{shown}' holds the glob character '{glob}'"),
    )
    return next((message for hit, message in problems if hit), None)


def _file_system_problem(root: Path, value: str, shown: str) -> str | None:
    """A loop of symbolic links, or a way out of the root; a path that is missing is no problem."""
    loop = f"location value '{shown}' runs into a loop of symbolic links"
    target = root / value
    try:
        target.stat()
    except OSError as err:
        if err.errno == errno.ELOOP:
            return loop
    except ValueError:  # a path the file system cannot encode cannot exist
        return None
    try:
        inside = target.resolve().is_relative_to(root.resolve())
    except (RuntimeError, OSError):  # Python 3.12 raises on a loop; 3.13 does not
        return loop
    return None if inside else f"location value '{shown}' leads outside the project root"


def path_problem(root: Path, value: str) -> str | None:
    """The first message of REQ_RULE_LOCATION_PATHS that applies to the value, or None."""
    shown = value.replace("\0", "\\0")
    return _text_problem(value, shown) or _file_system_problem(root, value, shown)


def normalised(value: str) -> str:
    """A valid value without its . segments, trailing / and repeated /; . for the root."""
    return posixpath.normpath(value)


def location_paths(root: Path, component: Arch) -> list[str]:
    """The valid values of a component's location, normalised, each once, in order."""
    paths: list[str] = []
    for value in component.location:
        path = None if path_problem(root, value) else normalised(value)
        if path is not None and path not in paths:
            paths.append(path)
    return paths


def contains(location: str, path: str) -> bool:
    """Whether a location path is the path, or a prefix of it that ends where a segment ends."""
    return location == "." or path == location or path.startswith(location + "/")


# --- the components of a spec ---------------------------------------------------------------


@dataclass(frozen=True)
class _Component:
    loaded: LoadedObject
    arch: Arch
    paths: list[str]


def _components(spec: Spec) -> list[_Component]:
    """The loaded components in ID order, each with its location paths."""
    found = [
        _Component(loaded, loaded.obj, location_paths(spec.root, loaded.obj))
        for loaded in spec.objects
        if isinstance(loaded.obj, Arch)
    ]
    return sorted(found, key=lambda component: component.arch.id)


def _segments(path: str) -> int:
    return 0 if path == "." else path.count("/") + 1


def _pairs(table: list[_Component]) -> Iterator[tuple[_Component, str]]:
    """Each component with each of its location paths, in table order."""
    return ((component, path) for component in table for path in component.paths)


def _owner(table: list[_Component], path: str) -> str | None:
    """The component whose containing location path has the most segments; the smallest ID wins
    a tie, and the table is in ID order."""
    holders = [
        (_segments(location), component.arch.id)
        for component, location in _pairs(table)
        if contains(location, path)
    ]
    best = max(holders, key=lambda holder: holder[0], default=None)
    return None if best is None else best[1]


def component_of(spec: Spec, path: str) -> str | None:
    """The ID of the component the root-relative POSIX path belongs to, or None."""
    return _owner(_components(spec), path)


# --- the rules ------------------------------------------------------------------------------


def _error(rule: str, message: str, loaded: LoadedObject) -> Finding:
    return Finding(rule, RULE_SEVERITY[rule], message, loaded.location, loaded.obj.id)


def _values(spec: Spec) -> Iterator[tuple[LoadedObject, str]]:
    """Each loaded component with each value of its location, as written."""
    for loaded in spec.objects:
        if isinstance(loaded.obj, Arch):
            yield from ((loaded, value) for value in loaded.obj.location)


def check_location_paths(spec: Spec) -> Iterator[Finding]:
    """Every location value is a relative path that stays under the project root."""
    for loaded, value in _values(spec):
        message = path_problem(spec.root, value)
        if message:
            yield _error("location-path", message, loaded)


def check_location_overlap(spec: Spec) -> Iterator[Finding]:
    """No location path lies in two components; the later one in ID order is reported."""
    first: dict[str, str] = {}
    for component, path in _pairs(_components(spec)):
        holder = first.setdefault(path, component.arch.id)
        if holder != component.arch.id:
            message = f"location path '{path}' is also in the location of {holder}"
            yield _error("location-overlap", message, component.loaded)


def check_uses_self(spec: Spec) -> Iterator[Finding]:
    """A component does not name itself in uses."""
    for loaded in spec.objects:
        if isinstance(loaded.obj, Arch) and loaded.obj.id in loaded.obj.uses:
            yield _error("uses-self", f"{loaded.obj.id} names itself in uses", loaded)


def _home(table: list[_Component], spec: Spec, marker: Marker) -> _Component | None:
    """The component of the design unit an implements marker names, when it has location paths."""
    unit = spec.first(marker.target) if marker.verb == IMPLEMENTS else None
    if not isinstance(unit, LoadedObject) or not isinstance(unit.obj, Design):
        return None
    for component in table:
        if component.arch.id == unit.obj.part_of and component.paths:
            return component
    return None


def _relative(spec: Spec, path: Path) -> str | None:
    try:
        return path.relative_to(spec.root).as_posix()
    except ValueError:
        return None


def _outside_message(marker: Marker, home: _Component, owner: str | None) -> str:
    message = (
        f"{IMPLEMENTS} '{marker.target}', a unit of {home.arch.id}, in a file outside "
        f"{home.arch.id}'s location: {', '.join(home.paths)}"
    )
    return message if owner is None else f"{message}; the file belongs to {owner}"


def check_code_outside_component(spec: Spec) -> Iterator[Finding]:
    """An implements marker stands in a file that its unit's component does not own."""
    table = _components(spec)
    for marker in spec.markers:
        home = _home(table, spec, marker)
        file = _relative(spec, marker.location.path) if home else None
        if home is None or file is None:
            continue
        owner = _owner(table, file)
        if owner != home.arch.id:
            message = _outside_message(marker, home, owner)
            rule = "code-outside-component"
            yield Finding(rule, RULE_SEVERITY[rule], message, marker.location)
