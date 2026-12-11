import json

import pytest
from support.specs import MINIMAL, req, story

from origo import __version__
from origo.cli import main


def test_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out == f"origo {__version__}\n"


@pytest.mark.verifies("REQ_VALIDATE_CLI")
def test_cli_validate_exit_codes(make_spec, capsys):
    assert main(["validate", str(make_spec(MINIMAL))]) == 0
    assert capsys.readouterr().out.endswith("0 error(s), 0 warning(s)\n")
    assert main(["validate", str(make_spec({**MINIMAL, "roles.yaml": "id: X\n"}))]) == 1


@pytest.mark.verifies("REQ_VALIDATE_CLI")
def test_cli_json_is_one_object(make_spec, capsys):
    files = {**MINIMAL, "roles.yaml": "id: X\n", "notes.yaml": "- note: x\n"}
    assert main(["validate", str(make_spec(files)), "--format", "json"]) == 1
    out = capsys.readouterr().out
    data = json.loads(out)
    assert (data["errors"], data["warnings"], len(data["findings"])) == (1, 1, 2)
    assert "error(s)" not in out


@pytest.mark.verifies("REQ_VALIDATE_CLI")
def test_cli_reports_every_error_in_one_run(make_spec, capsys):
    files = {
        **MINIMAL,
        "roles.yaml": "id: X\n",
        "stories/STORY_B.yaml": story("STORY_B") + req("REQ_A", "STORY_B"),
    }
    assert main(["validate", str(make_spec(files))]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert sum("error [file-shape]" in line for line in lines) == 1
    assert sum("error [duplicate-id]" in line for line in lines) == 1
    assert lines[-1] == "2 error(s), 0 warning(s)"


@pytest.mark.verifies("REQ_VALIDATE_CLI")
def test_cli_unknown_format_prints_usage(make_spec, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["validate", str(make_spec(MINIMAL)), "--format", "xml"])
    captured = capsys.readouterr()
    assert exc.value.code == 2 and captured.err.startswith("usage:") and captured.out == ""


@pytest.mark.verifies("REQ_VALIDATE_CLI")
def test_cli_without_a_subcommand_is_a_usage_error(capsys):
    with pytest.raises(SystemExit) as exc:
        main([])
    captured = capsys.readouterr()
    assert exc.value.code == 2 and captured.err.startswith("usage:") and captured.out == ""


@pytest.mark.verifies("REQ_VALIDATE_CLI", "STORY_VALIDATE_CHANGE")
def test_cli_warning_only_exits_0(make_spec, capsys):
    question = "- id: OQ_A\n  type: open_question\n  title: A\n  status: open\n"
    files = {**MINIMAL, "notes.yaml": "- x\n", "questions.yaml": question}
    assert main(["validate", str(make_spec(files))]) == 0
    assert capsys.readouterr().out.endswith("0 error(s), 1 warning(s)\n")


@pytest.mark.verifies("REQ_VALIDATE_CLI", "REQ_FINDING_FORMAT")
def test_cli_paths_are_relative_to_the_project_root(make_spec, tmp_path, monkeypatch, capsys):
    spec_dir = make_spec({**MINIMAL, "roles.yaml": "id: X\n"})
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    for cwd, arg in ((elsewhere, str(spec_dir)), (tmp_path, "project/spec")):
        monkeypatch.chdir(cwd)
        assert main(["validate", arg]) == 1
        assert capsys.readouterr().out.startswith("spec/roles.yaml: error [file-shape] ")


@pytest.mark.verifies("REQ_VALIDATE_CLI", "REQ_FINDING_FORMAT")
def test_cli_sorts_findings(make_spec, capsys):
    files = {
        **MINIMAL,
        "roles.yaml": "- just text\n",
        "vision.md": MINIMAL["vision.md"] + "<!-- Origo\n",
        "stories/STORY_X.yaml": story("STORY_X"),
        "drafts/STORY_X.yaml": story("STORY_X"),
    }
    assert main(["validate", str(make_spec(files))]) == 1
    lines = capsys.readouterr().out.splitlines()
    starts = [
        "spec/drafts/STORY_X.yaml: error [file-placement]",
        "spec/drafts/STORY_X.yaml:1: error [duplicate-id] STORY_X: ",
        "spec/roles.yaml:1: error [file-shape]",
        "spec/vision.md:8: error [vision-block]",
    ]
    assert all(line.startswith(start) for line, start in zip(lines[:-1], starts, strict=True))
    assert lines[-1] == "4 error(s), 0 warning(s)"


@pytest.mark.verifies("STORY_STORE_TYPED_SPEC", "REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_VALIDATE_CLI")
def test_unparsable_story_file_gives_only_yaml_syntax(make_spec, capsys):
    files = {**MINIMAL, "stories/STORY_B.yaml": "- id: [unclosed\n"}
    assert main(["validate", str(make_spec(files))]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 2
    assert lines[0].startswith("spec/stories/STORY_B.yaml:2: error [yaml-syntax]")
    assert lines[1] == "1 error(s), 0 warning(s)"
