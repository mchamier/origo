"""Tests that build the compiled project with Sphinx, in a subprocess."""

import pytest
from support.browse import (
    MINIMAL_ACTOR,
    need_block,
    site_text,
    sphinx_build,
    write_browse,
)
from support.specs import REPO

from origo.cli import main
from origo.docs_project import PROJECT_FILES
from origo.model import INCOMING_TITLES, links_of
from origo.store import load_spec


@pytest.fixture(scope="module")
def browse_site(tmp_path_factory):
    base = tmp_path_factory.mktemp("browse")
    project = base / "project"
    spec_dir = write_browse(project)
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(project)
        status = main(["compile"])
    result = sphinx_build(project / "build/docs", base / "html")
    spec, _ = load_spec(spec_dir)
    return status, result, site_text(base / "html"), spec, project


@pytest.mark.verifies("REQ_COMPILE_PROJECT", "REQ_DOCS_BUILD_CLEAN", "REQ_SPHINX_CONFIG_FROM_MODEL")
def test_default_compile_builds_clean(browse_site):
    status, result, _, _, project = browse_site
    assert status == 0
    assert result.returncode == 0, result.stderr
    assert "deprecated" not in result.stdout + result.stderr
    assert all((project / "build/docs" / name).is_file() for name in PROJECT_FILES)


@pytest.mark.verifies("REQ_DOCS_BUILD_CLEAN")
def test_text_shows_literally(browse_site):
    _, _, text, spec, _ = browse_site
    index = spec.index()
    story, double = index["STORY_BOOKING"].obj, index["REQ_NO_DOUBLE_BOOKING"].obj
    section, question = index["VISION_DEMO"].obj, index["OQ_PAYMENTS"].obj
    expected = [story.title, story.want, double.description, section.body, spec.project.name]
    expected += [section.source, question.title, question.resolution, question.rationale]
    expected += [*double.failure_cases, *question.alternatives]
    expected += [text for a in double.acceptance for text in (a.given, a.when, a.then)]
    for part in expected:
        assert part.rstrip("\n") in text


@pytest.mark.verifies("STORY_BROWSE_SPEC", "REQ_COMPILE_NEEDS_JSON", "REQ_SPHINX_CONFIG_FROM_MODEL")
def test_links_show_at_both_ends(browse_site):
    _, _, text, spec, _ = browse_site
    blocks = {loaded.obj.id: need_block(text, loaded.obj.id) for loaded in spec.objects}
    assert all(blocks.values())
    for loaded in spec.objects:
        for field, target in links_of(loaded.obj):
            source_line = _line(blocks[loaded.obj.id], f"{field}: ")
            target_line = _line(blocks[target], f"{INCOMING_TITLES[field]}: ")
            assert target in source_line, (loaded.obj.id, field)
            assert loaded.obj.id in target_line, (target, field)
    assert "implemented_by: src/booking.py, src/calendar.py::book" in (
        blocks["REQ_NO_DOUBLE_BOOKING"].splitlines()
    )


@pytest.mark.verifies("REQ_COMPILE_DESIGN_NEEDS", "STORY_RECORD_DESIGN", "REQ_DOCS_BUILD_CLEAN")
def test_design_links_on_the_site(browse_site):
    status, result, text, _, _ = browse_site
    assert status == 0
    assert result.returncode == 0, result.stderr
    req = need_block(text, "REQ_NO_DOUBLE_BOOKING")
    component = need_block(text, "ARCH_BOOKING")
    unit = need_block(text, "DESIGN_SLOT_CHECK")
    assert "ARCH_BOOKING" in _line(req, "satisfied_by: ")
    assert "REQ_NO_DOUBLE_BOOKING" in _line(component, "satisfies: ")
    units = _line(component, "units: ")
    assert "DESIGN_CALENDAR_SYNC" in units
    assert "DESIGN_SLOT_CHECK" in units
    assert "ARCH_BOOKING" in _line(unit, "part_of: ")


@pytest.mark.verifies("REQ_COMPILE_MARKER_OPTIONS", "STORY_BROWSE_SPEC", "STORY_MARK_CODE")
def test_marker_options_on_the_site(browse_site):
    status, result, text, _, _ = browse_site
    assert status == 0
    assert result.returncode == 0, result.stderr
    design = need_block(text, "DESIGN_CALENDAR_SYNC").splitlines()
    assert "implemented_in: src/calendar.py:1" in design
    assert "verified_in: tests/test_booking.py:2" in design
    req = need_block(text, "REQ_NO_DOUBLE_BOOKING")
    assert "verified_in: tests/test_booking.py:1" in req.splitlines()
    assert not any(line.startswith("implemented_in:") for line in req.splitlines())
    assert "TEST_DOUBLE_BOOKING" in _line(req, "verified_by: ")


def _line(block: str, prefix: str) -> str:
    return "\n".join(line for line in block.splitlines() if line.startswith(prefix))


@pytest.mark.verifies("REQ_COMPILE_NEEDS_JSON")
def test_four_needs_import_without_warning(make_spec, tmp_path):
    out = tmp_path / "docs"
    assert main(["compile", str(make_spec(MINIMAL_ACTOR)), "-o", str(out)]) == 0
    result = sphinx_build(out, tmp_path / "html")
    assert result.returncode == 0, result.stderr
    text = site_text(tmp_path / "html")
    for nid in ("VISION_X", "ROLE_USER", "STORY_A", "REQ_A"):
        assert need_block(text, nid)


@pytest.mark.verifies("REQ_DOCS_BUILD_CLEAN")
def test_own_spec_builds(tmp_path):
    assert main(["compile", str(REPO / "spec"), "-o", str(tmp_path / "docs")]) == 0
    result = sphinx_build(tmp_path / "docs", tmp_path / "html")
    assert result.returncode == 0, result.stderr
