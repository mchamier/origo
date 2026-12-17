"""Marker rules: the objects that code markers name exist, have the right type, and are approved."""

from collections.abc import Iterator

from origo.code_markers import Marker
from origo.findings import RULE_SEVERITY, Finding
from origo.model import IMPLEMENTS, MARKER_TARGETS, Design, ObjectType, Status
from origo.store import LeftOut, Spec


def _finding(rule: str, message: str, marker: Marker) -> Finding:
    return Finding(rule, RULE_SEVERITY[rule], message, marker.location)


def _target_problem(spec: Spec, marker: Marker) -> str | None:
    found = spec.first(marker.target)
    if found is None:
        if spec.unread_files:  # an unparsed spec file may hold the ID
            return None
        return f"{marker.verb} '{marker.target}' does not exist"
    if isinstance(found, LeftOut):
        return None
    allowed = MARKER_TARGETS[marker.verb]
    kind = ObjectType(found.obj.type)
    if kind in allowed:
        return None
    names = [t.value for t in ObjectType if t in allowed]
    listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " or " + names[-1]
    return f"{marker.verb} must target {listed}, not {kind.value} '{marker.target}'"


def check_marker_targets(spec: Spec) -> Iterator[Finding]:
    """Every marker names an existing object of a type its verb accepts."""
    for marker in spec.markers:
        message = _target_problem(spec, marker)
        if message:
            yield _finding("marker-target", message, marker)


def check_code_ahead_of_design(spec: Spec) -> Iterator[Finding]:
    """Code that implements a design unit that is not approved is ahead of its design."""
    for marker in spec.markers:
        if marker.verb != IMPLEMENTS:
            continue
        found = spec.first(marker.target)
        if isinstance(found, LeftOut) or found is None or not isinstance(found.obj, Design):
            continue
        if found.obj.status is not Status.APPROVED:
            message = f"{IMPLEMENTS} '{marker.target}', which is {found.obj.status}, not approved"
            yield _finding("code-ahead-of-design", message, marker)
