"""Tests for tools/token_report.py, using small fixture transcripts."""

import json
from collections import Counter
from pathlib import Path
from typing import Any

from token_report import Usage, default_project_dir, main, scan, session_rows, top_reads


def write_jsonl(path: Path, items: list[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [i if isinstance(i, str) else json.dumps(i) for i in items]
    path.write_text("\n".join(lines) + "\n")


def assistant(
    mid: str, usage: tuple[int, int, int, int] | None, model: str = "opus", effort: str = "high"
) -> dict[str, Any]:
    message: dict[str, Any] = {"id": mid, "model": model}
    if usage is not None:
        keys = (
            "input_tokens",
            "cache_creation_input_tokens",
            "cache_read_input_tokens",
            "output_tokens",
        )
        message["usage"] = dict(zip(keys, usage, strict=True))
    return {"type": "assistant", "effort": effort, "message": message}


def make_session(root: Path) -> None:
    write_jsonl(root / "s1.jsonl", [assistant("m1", (1, 10, 100, 5))])
    sub = root / "s1" / "subagents"
    write_jsonl(sub / "agent-a.jsonl", [assistant("a1", (1, 1, 1, 1), "sonnet")])
    (sub / "agent-a.meta.json").write_text(
        json.dumps({"description": "Review X", "model": "sonnet"})
    )
    write_jsonl(sub / "agent-b.jsonl", [assistant("b1", (5, 50, 500, 50))])


def test_scan_dedupes_message_ids_and_skips_noise(tmp_path: Path) -> None:
    path = tmp_path / "t.jsonl"
    write_jsonl(
        path,
        [
            assistant("m1", (1, 10, 100, 5)),
            assistant("m1", (1, 10, 100, 5)),
            assistant("m2", (2, 0, 200, 7)),
            {"type": "user", "message": {}},
            assistant("m4", None),
            assistant("m3", (0, 0, 999, 0), model="<synthetic>"),
            "{",
        ],
    )
    usage = scan(path)
    assert usage.calls == 2
    assert usage.cache_read_input_tokens == 300
    assert usage.output_tokens == 12
    assert usage.max_context == 202
    assert usage.median_context() == 156
    assert usage.efforts == Counter({"high": 2})


def test_weighted_applies_weights() -> None:
    usage = Usage(
        input_tokens=10,
        cache_creation_input_tokens=100,
        cache_read_input_tokens=1000,
        output_tokens=10,
    )
    assert usage.weighted() == 360.0


def test_session_rows_name_subagents(tmp_path: Path) -> None:
    make_session(tmp_path)
    rows = session_rows(tmp_path, "s1")
    assert rows[0].name == "main"
    assert {r.name for r in rows[1:]} == {"Review X", "agent-b"}
    assert rows[1].usage.weighted() >= rows[2].usage.weighted()
    review = next(r for r in rows if r.name == "Review X")
    assert review.model == "sonnet"


def read_pair(uid: str, path: str, size: int) -> list[dict[str, Any]]:
    use = {"type": "tool_use", "id": uid, "name": "Read", "input": {"file_path": path}}
    result = {"type": "tool_result", "tool_use_id": uid, "content": "x" * size}
    return [
        {"type": "assistant", "message": {"id": uid, "content": [use]}},
        {"type": "user", "message": {"content": [result]}},
    ]


def test_top_reads_sums_bytes_per_file(tmp_path: Path) -> None:
    path = tmp_path / "t.jsonl"
    write_jsonl(
        path,
        read_pair("u1", "/r/a.md", 1000)
        + read_pair("u2", "/r/a.md", 1000)
        + read_pair("u3", "/r/b.md", 10),
    )
    result = top_reads([path], 10)
    assert [(p, n) for p, _, n in result] == [("/r/a.md", 2), ("/r/b.md", 1)]
    assert result[0][1] >= 2000


def test_main_prints_rows_and_total(tmp_path: Path, capsys: Any) -> None:
    make_session(tmp_path)
    assert main(["--project-dir", str(tmp_path), "--session", "s1"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert any(line.endswith(" main") for line in lines)
    assert any(line.startswith("total ") for line in lines)


def test_main_without_transcripts(tmp_path: Path, capsys: Any) -> None:
    assert main(["--project-dir", str(tmp_path)]) == 1
    assert "no transcripts in" in capsys.readouterr().err


def test_default_project_dir_slug() -> None:
    expected = Path.home() / ".claude/projects/-home-m-ws-my-app"
    assert default_project_dir(Path("/home/m/ws/my.app")) == expected
