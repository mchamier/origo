"""Tests that build the compiled project with Sphinx, in a subprocess."""

import json

import pytest
from support.browse import (
    MINIMAL_ACTOR,
    need_block,
    site_text,
    sphinx_build,
    table_rows,
    write_browse,
)
from support.specs import ARCH_FILE, DESIGNED, MINIMAL, REPO, arch, req, story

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


@pytest.mark.verifies(
    "STORY_BROWSE_SPEC",
    "REQ_COMPILE_NEEDS_JSON",
    "REQ_SPHINX_CONFIG_FROM_MODEL",
    "REQ_DESIGN_LINKS",
)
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
    booking = blocks["ARCH_BOOKING"]
    assert "ARCH_BOOKING" in _line(blocks["ARCH_CALENDAR"], "used_by_components: ")
    assert "ARCH_CALENDAR" in _line(booking, "uses: ")
    assert "src" in _line(booking, "location: ")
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
    assert not (tmp_path / "html/architecture.html").exists()


@pytest.mark.verifies("REQ_COMPILE_ARCHITECTURE_PAGE")
def test_browse_site_has_the_architecture_page(browse_site):
    _, _, _, _, project = browse_site
    rows = table_rows(project.parent / "html", "architecture.html", "Components")
    by_id = {row[0]: row for row in rows[1:]}
    assert by_id["ARCH_BOOKING"][4:] == ["src", "ARCH_CALENDAR", ""]
    assert by_id["ARCH_CALENDAR"][4:] == ["", "", "ARCH_BOOKING"]


PAGE_SPEC = {
    **DESIGNED,
    "stories/STORY_B.yaml": story("STORY_B") + req("REQ_B", "STORY_B"),
    ARCH_FILE: arch("ARCH_A", "[REQ_A]", location="[src/a]", uses="[ARCH_B]")
    + arch("ARCH_B", "[REQ_B]", location="[src/b.py]"),
    "questions.yaml": (
        "- id: OQ_A\n  type: open_question\n  title: Which one\n  status: open\n"
        "  affects: [ARCH_B]\n"
    ),
}


@pytest.mark.verifies("REQ_COMPILE_ARCHITECTURE_PAGE", "REQ_DOCS_BUILD_CLEAN")
def test_architecture_page_builds(make_spec, tmp_path):
    docs, html = tmp_path / "docs", tmp_path / "html"
    assert main(["compile", str(make_spec(PAGE_SPEC)), "-o", str(docs)]) == 0
    result = sphinx_build(docs, html)
    assert result.returncode == 0, result.stderr
    header = ["ID", "Title", "Status", "Satisfies", "Location", "Uses", "Used By Components"]
    assert table_rows(html, "architecture.html", "Components") == [
        header,
        ["ARCH_A", "T", "approved", "REQ_A", "src/a", "ARCH_B", ""],
        ["ARCH_B", "T", "approved", "REQ_B", "src/b.py", "", "ARCH_A"],
    ]
    assert table_rows(html, "architecture.html", "Questions that bind the components") == [
        ["ID", "Title", "Status", "Affects"],
        ["OQ_A", "Which one", "open", "ARCH_B"],
    ]
    text = site_text(html)
    assert "ARCH_B" in _line(need_block(text, "ARCH_A"), "uses: ")
    assert "ARCH_A" in _line(need_block(text, "ARCH_B"), "used_by_components: ")
    assert main(["compile", str(make_spec(MINIMAL)), "-o", str(docs)]) == 0
    again = sphinx_build(docs, tmp_path / "again")
    assert again.returncode == 0, again.stderr
    assert not (tmp_path / "again/architecture.html").exists()


@pytest.mark.verifies("REQ_COMPILE_NEEDS_JSON", "REQ_COMPILE_ARCHITECTURE_PAGE")
def test_two_location_values_and_the_order_of_the_table(make_spec, tmp_path):
    files = {
        **DESIGNED,
        "stories/STORY_B.yaml": story("STORY_B") + req("REQ_B", "STORY_B"),
        ARCH_FILE: arch("ARCH_A", "[REQ_A]", location="[src/a, src/b.py]", uses="[ARCH_AB]")
        + arch("ARCH_AB", "[REQ_B]")
        + arch("ARCH_A_B", "[REQ_B]"),
    }
    docs, html = tmp_path / "docs", tmp_path / "html"
    assert main(["compile", str(make_spec(files)), "-o", str(docs)]) == 0
    result = sphinx_build(docs, html)
    assert result.returncode == 0, result.stderr
    needs = json.loads((docs / "needs.json").read_text(encoding="utf-8"))["versions"]["0"]["needs"]
    assert needs["ARCH_A"]["location"] == ["src/a", "src/b.py"]
    assert needs["ARCH_A"]["uses"] == ["ARCH_AB"]
    rows = table_rows(html, "architecture.html", "Components")
    assert [r[0] for r in rows[1:]] == ["ARCH_A", "ARCH_A_B", "ARCH_AB"]


@pytest.mark.verifies("REQ_COMPILE_ARCHITECTURE_PAGE", "REQ_DOCS_BUILD_CLEAN")
def test_empty_questions_and_literal_location(make_spec, tmp_path):
    files = {**DESIGNED, ARCH_FILE: arch("ARCH_A", "[REQ_A]", location='["`x`", "|x|"]')}
    docs, html = tmp_path / "docs", tmp_path / "html"
    assert main(["compile", str(make_spec(files)), "-o", str(docs)]) == 0
    result = sphinx_build(docs, html)
    assert result.returncode == 0, result.stderr
    text = site_text(html, "architecture.html")
    assert "No open question binds a component." in text
    assert "Questions that bind the components" not in text
    (row,) = table_rows(html, "architecture.html", "Components")[1:]
    assert "`x`" in row[4] and "|x|" in row[4]


@pytest.mark.verifies("REQ_DOCS_BUILD_CLEAN")
def test_own_spec_builds(tmp_path):
    assert main(["compile", str(REPO / "spec"), "-o", str(tmp_path / "docs")]) == 0
    result = sphinx_build(tmp_path / "docs", tmp_path / "html")
    assert result.returncode == 0, result.stderr
