"""Meta-tests: spec and tests stay linked in both directions (no markers, see tests/CLAUDE.md)."""

from markers import collect_verified_ids
from support.specs import REPO, own_spec_ids, own_spec_items

from origo.rules import RULES


def verified() -> dict[str, list[str]]:
    return collect_verified_ids(REPO / "tests", REPO)


def test_verifies_markers_name_existing_reqs_or_stories():
    known = own_spec_ids()
    bad = {
        oid: tests
        for oid, tests in verified().items()
        if oid not in known or not oid.startswith(("REQ_", "STORY_"))
    }
    assert bad == {}


def test_implemented_reqs_have_verifying_tests():
    marked = verified()
    missing = [
        item["id"]
        for item in own_spec_items()
        if item.get("type") == "req" and item.get("implemented_by") and item["id"] not in marked
    ]
    assert missing == []


def test_rules_trace_to_existing_reqs():
    known = own_spec_ids()
    assert [r.id for r in RULES if r.req not in known] == []
