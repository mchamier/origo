"""Tests for tools/markers.py: which tests carry a verifies marker for an ID."""

import pytest
from markers import collect_verified_ids, main

SOURCE = """
import pytest

@pytest.mark.verifies("REQ_A")
def test_a():
    pass

@pytest.mark.verifies("REQ_A", "REQ_B")
def test_b():
    pass

@pytest.mark.parametrize("x", [1])
def test_unmarked(x):
    pass
"""


@pytest.mark.verifies("STORY_SEE_CODE_AND_TESTS")
def test_collect_verified_ids(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_x.py").write_text(SOURCE)
    assert collect_verified_ids(tmp_path / "tests", tmp_path) == {
        "REQ_A": ["tests/test_x.py::test_a", "tests/test_x.py::test_b"],
        "REQ_B": ["tests/test_x.py::test_b"],
    }


@pytest.mark.verifies("STORY_SEE_CODE_AND_TESTS")
def test_main_prints_the_tests_of_an_id(capsys):
    assert main(["REQ_RULE_PARENT_ACYCLIC", "REQ_NOPE"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert any(
        line.startswith("REQ_RULE_PARENT_ACYCLIC: tests/test_rules_links.py::test_parent_cycle")
        for line in lines
    )
    assert "REQ_NOPE: no test" in lines
