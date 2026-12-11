"""Link and trace rules: link targets, parent cycles and implemented_by values."""

from collections.abc import Iterator
from pathlib import Path

from origo.findings import RULE_SEVERITY, Finding, Location
from origo.model import LINK_TARGETS, ObjectType, Req, SectionKind, VisionSection, links_of
from origo.store import LeftOut, LoadedObject, Spec

# --- link targets ---------------------------------------------------------------------------


def _error(rule: str, message: str, where: Location, oid: str | None) -> Finding:
    return Finding(rule, RULE_SEVERITY[rule], message, where, oid)


def _target_problem(field: str, source: ObjectType, target: LoadedObject) -> str | None:
    allowed = LINK_TARGETS.get((field, source), frozenset(ObjectType))
    kind = ObjectType(target.obj.type)
    if kind not in allowed:
        names = " or ".join(t.value for t in ObjectType if t in allowed)
        return f"{field} must target {names}"
    if field != "vision":
        return None
    if isinstance(target.obj, VisionSection) and target.obj.kind is not SectionKind.OUTCOME:
        return f"{field} must cite an outcome section"
    return None


def _link_problem(spec: Spec, source: ObjectType, field: str, target: str) -> str | None:
    found = spec.first(target)
    if found is None:
        return f"{field} '{target}' does not exist"
    if isinstance(found, LeftOut):
        return None
    return _target_problem(field, source, found)


def _link_messages(spec: Spec, loaded: LoadedObject) -> Iterator[str]:
    source = ObjectType(loaded.obj.type)
    for field, target in links_of(loaded.obj):
        message = _link_problem(spec, source, field, target)
        if message:
            yield message


def check_link_targets(spec: Spec) -> Iterator[Finding]:
    """Every ID link names an existing object of a type the link table allows."""
    for loaded in spec.objects:
        for message in _link_messages(spec, loaded):
            yield _error("link-target", message, loaded.location, loaded.obj.id)


# --- parent cycles --------------------------------------------------------------------------


def _parent_of(spec: Spec, oid: str) -> str | None:
    entry = spec.first(oid)
    if isinstance(entry, LeftOut):
        return entry.parent if entry.type is ObjectType.REQ else None
    if entry is not None and isinstance(entry.obj, Req):
        return entry.obj.parent
    return None


def _cycle_from(spec: Spec, start: str) -> list[str] | None:
    """The cycle that the parent chain of start runs into, or None when the chain ends."""
    chain: list[str] = []
    oid: str | None = start
    while oid is not None and oid not in chain:
        chain.append(oid)
        oid = _parent_of(spec, oid)
    return None if oid is None else chain[chain.index(oid) :]


def check_parent_acyclic(spec: Spec) -> Iterator[Finding]:
    """Each parent cycle once, on its smallest ID, naming every object on it."""
    reported: set[str] = set()
    for start, _, _ in spec.occurrences():
        cycle = _cycle_from(spec, start)
        if cycle is None or min(cycle) in reported:
            continue
        smallest = min(cycle)
        reported.add(smallest)
        entry = spec.first(smallest)
        if entry is None:  # pragma: no cover - a cycle member always exists
            continue
        where = entry.location
        path = " -> ".join([*cycle, cycle[0]])
        yield _error("parent-cycle", f"parent cycle: {path}", where, smallest)


# --- implemented_by -------------------------------------------------------------------------


def _path_problem(root: Path, value: str) -> str | None:
    name = value.split("::", 1)[0]
    if not name or Path(name).is_absolute():
        return f"implemented_by '{value}' must be a path under the project root"
    try:
        target = (root / name).resolve()
        if not target.is_relative_to(root.resolve()):
            return f"implemented_by '{value}' must be a path under the project root"
        if not target.exists():
            return f"implemented_by path '{name}' does not exist"
    except (OSError, RuntimeError, ValueError):  # a symlink loop, an embedded null byte
        return f"implemented_by path '{name}' cannot be resolved"
    return None


def _reference_messages(spec: Spec, loaded: LoadedObject) -> Iterator[str]:
    for value in getattr(loaded.obj, "implemented_by", None) or []:
        message = _path_problem(spec.root, value)
        if message:
            yield message


def check_implemented_by(spec: Spec) -> Iterator[Finding]:
    """Each implemented_by value names an existing path under the project root."""
    for loaded in spec.objects:
        for message in _reference_messages(spec, loaded):
            yield _error("implemented-by", message, loaded.location, loaded.obj.id)
