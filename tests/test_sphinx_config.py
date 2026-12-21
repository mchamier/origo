"""Tests for the Sphinx-Needs configuration derived from the model."""

import pytest

from origo.model import (
    ID_PATTERN,
    ID_PREFIX,
    MARKER_FIELDS,
    ObjectType,
    QuestionStatus,
    Status,
)
from origo.sphinx_config import needs_config, option_types

OPTIONS = {
    "source",
    "criticality",
    "significance",
    "kind",
    "want",
    "so_that",
    "implemented_by",
    "location",
}
MARKER_OPTIONS = {"implemented_in", "verified_in"}
OPTIONS = OPTIONS | MARKER_OPTIONS


@pytest.mark.verifies("REQ_SPHINX_CONFIG_FROM_MODEL")
def test_needs_config_derives_from_model():
    config = needs_config()
    assert set(config) == {"needs_types", "needs_links", "needs_fields", "needs_id_regex"}
    pairs = {(t["directive"], t["prefix"]) for t in config["needs_types"]}
    assert pairs == {(t.value, ID_PREFIX[t] + "_") for t in ObjectType}
    assert len(pairs) == 9
    assert config["needs_links"] == {
        "parent": {"outgoing": "parent", "incoming": "children"},
        "actor": {"outgoing": "actor", "incoming": "actor_of"},
        "uses_screen": {"outgoing": "uses_screen", "incoming": "used_by"},
        "verifies": {"outgoing": "verifies", "incoming": "verified_by"},
        "affects": {"outgoing": "affects", "incoming": "affected_by"},
        "vision": {"outgoing": "vision", "incoming": "realized_by"},
        "satisfies": {"outgoing": "satisfies", "incoming": "satisfied_by"},
        "part_of": {"outgoing": "part_of", "incoming": "units"},
        "uses": {"outgoing": "uses", "incoming": "used_by_components"},
    }
    assert "implemented_by" not in config["needs_links"]
    fields = dict(config["needs_fields"])
    enum = fields.pop("status")["schema"]["enum"]
    assert len(enum) == 6
    assert set(enum) == {s.value for s in Status} | {s.value for s in QuestionStatus}
    assert set(fields) == OPTIONS
    array = {"type": "array", "items": {"type": "string"}}
    assert fields.pop("implemented_by") == {"schema": array}
    assert fields.pop("location") == {"schema": array}
    assert fields.pop("implemented_in") == {"schema": array}
    assert fields.pop("verified_in") == {"schema": array}
    assert all(spec == {"schema": {"type": "string"}} for spec in fields.values())
    assert config["needs_id_regex"] == ID_PATTERN


@pytest.mark.verifies("REQ_SPHINX_CONFIG_FROM_MODEL")
def test_marker_fields_are_arrays():
    config = needs_config()
    array = {"schema": {"type": "array", "items": {"type": "string"}}}
    for name in MARKER_FIELDS.values():
        assert config["needs_fields"][name] == array
        assert name not in config["needs_links"]
        assert name not in option_types()
