"""Rules: checks on the relations between objects, each tied to the requirement it enforces."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from origo.findings import Finding
from origo.rules.links import check_implemented_by, check_link_targets, check_parent_acyclic
from origo.rules.markers import check_code_ahead_of_design, check_marker_targets
from origo.rules.source import (
    check_code_outside_component,
    check_location_overlap,
    check_location_paths,
    check_uses_self,
)
from origo.rules.structure import check_file_placement, check_unique_ids
from origo.store import Spec


@dataclass(frozen=True)
class Rule:
    id: str
    req: str
    check: Callable[[Spec], Iterable[Finding]]


RULES: tuple[Rule, ...] = (
    Rule("duplicate-id", "REQ_RULE_UNIQUE_IDS", check_unique_ids),
    Rule("file-placement", "REQ_RULE_FILE_PLACEMENT", check_file_placement),
    Rule("link-target", "REQ_RULE_LINK_TARGETS", check_link_targets),
    Rule("parent-cycle", "REQ_RULE_PARENT_ACYCLIC", check_parent_acyclic),
    Rule("implemented-by", "REQ_RULE_IMPLEMENTED_BY_EXISTS", check_implemented_by),
    Rule("marker-target", "REQ_RULE_MARKER_TARGETS", check_marker_targets),
    Rule("code-ahead-of-design", "REQ_RULE_CODE_AHEAD_OF_DESIGN", check_code_ahead_of_design),
    Rule("location-path", "REQ_RULE_LOCATION_PATHS", check_location_paths),
    Rule("location-overlap", "REQ_RULE_LOCATION_OVERLAP", check_location_overlap),
    Rule("uses-self", "REQ_RULE_USES_SELF", check_uses_self),
    Rule("code-outside-component", "REQ_RULE_CODE_OUTSIDE_COMPONENT", check_code_outside_component),
)
