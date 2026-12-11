"""Report Claude Code token use per session and subagent (stdlib only).

Reads the transcripts under ~/.claude/projects/<slug>/ and prints, for one
session, a weighted cost line for the main thread and for each subagent, plus
the files that were read most.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

WEIGHTS: dict[str, float] = {
    "input_tokens": 1.0,
    "cache_creation_input_tokens": 2.0,
    "cache_read_input_tokens": 0.1,
    "output_tokens": 5.0,
}
CONTEXT_FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


@dataclass
class Usage:
    calls: int = 0
    input_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0
    output_tokens: int = 0
    max_context: int = 0
    efforts: Counter[str] = field(default_factory=Counter)
    contexts: list[int] = field(default_factory=list)

    def weighted(self) -> float:
        return sum(getattr(self, name) * weight for name, weight in WEIGHTS.items())

    def median_context(self) -> int:
        return int(statistics.median(self.contexts)) if self.contexts else 0

    def add(self, usage: dict[str, Any], effort: str | None) -> None:
        self.calls += 1
        for name in WEIGHTS:
            setattr(self, name, getattr(self, name) + int(usage.get(name) or 0))
        context = sum(int(usage.get(name) or 0) for name in CONTEXT_FIELDS)
        self.contexts.append(context)
        self.max_context = max(self.max_context, context)
        if effort:
            self.efforts[effort] += 1


@dataclass
class Row:
    name: str
    model: str
    usage: Usage


def _parsed(line: str) -> Any:
    try:
        return json.loads(line)
    except json.JSONDecodeError:
        return None


def records(path: Path) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf-8", errors="replace") as handle:
        yield from (item for item in map(_parsed, handle) if isinstance(item, dict))


def _counted(record: dict[str, Any]) -> dict[str, Any] | None:
    """The message of a record that counts as an API call, else None."""
    if record.get("type") != "assistant":
        return None
    message = record.get("message")
    if not isinstance(message, dict) or message.get("model") == "<synthetic>":
        return None
    return message if isinstance(message.get("usage"), dict) else None


def _scan(path: Path) -> tuple[Usage, Counter[str]]:
    usage, models, seen = Usage(), Counter[str](), set[str]()
    for record in records(path):
        message = _counted(record)
        if message is None or message.get("id") in seen:
            continue
        seen.add(message.get("id"))
        usage.add(message["usage"], record.get("effort"))
        models[str(message.get("model") or "-")] += 1
    return usage, models


def scan(path: Path) -> Usage:
    return _scan(path)[0]


def _meta(path: Path) -> dict[str, Any]:
    meta_path = path.with_name(path.stem + ".meta.json")
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return meta if isinstance(meta, dict) else {}


def _top_model(models: Counter[str]) -> str:
    return models.most_common(1)[0][0] if models else "-"


def subagent_paths(project_dir: Path, session_id: str) -> list[Path]:
    return sorted((project_dir / session_id / "subagents").glob("agent-*.jsonl"))


def session_rows(project_dir: Path, session_id: str) -> list[Row]:
    usage, models = _scan(project_dir / f"{session_id}.jsonl")
    subs: list[Row] = []
    for path in subagent_paths(project_dir, session_id):
        sub_usage, sub_models = _scan(path)
        meta = _meta(path)
        name = str(meta.get("description") or path.stem)
        model = str(meta.get("model") or _top_model(sub_models))
        subs.append(Row(name, model, sub_usage))
    subs.sort(key=lambda row: row.usage.weighted(), reverse=True)
    return [Row("main", _top_model(models), usage), *subs]


def _blocks(path: Path) -> Iterator[dict[str, Any]]:
    for record in records(path):
        content = (record.get("message") or {}).get("content")
        if isinstance(content, list):
            yield from (block for block in content if isinstance(block, dict))


def top_reads(paths: Iterable[Path], n: int) -> list[tuple[str, int, int]]:
    read_files: dict[str, str] = {}
    sizes: Counter[str] = Counter()
    counts: Counter[str] = Counter()
    for block in (b for path in paths for b in _blocks(path)):
        if block.get("type") == "tool_use" and block.get("name") == "Read":
            read_files[block["id"]] = str(block.get("input", {}).get("file_path", "?"))
            continue
        if block.get("type") == "tool_result" and block.get("tool_use_id") in read_files:
            target = read_files[block["tool_use_id"]]
            sizes[target] += len(json.dumps(block.get("content")))
            counts[target] += 1
    ranked = sorted(sizes, key=lambda p: sizes[p], reverse=True)
    return [(p, sizes[p], counts[p]) for p in ranked[:n]]


def default_project_dir(cwd: Path) -> Path:
    return Path.home() / ".claude/projects" / re.sub(r"[^A-Za-z0-9]", "-", str(cwd))


def _format_row(row: Row) -> str:
    usage = row.usage
    effort = usage.efforts.most_common(1)[0][0] if usage.efforts else "-"
    return (
        f"{usage.weighted() / 1e6:.2f}M calls={usage.calls} "
        f"medctx={usage.median_context()} maxctx={usage.max_context} "
        f"effort={effort} {row.model} {row.name}"
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Token use per session and subagent.")
    parser.add_argument("--project-dir", type=Path, default=None)
    parser.add_argument("--session", default=None)
    parser.add_argument("--top", type=int, default=10)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    project_dir: Path = args.project_dir or default_project_dir(Path.cwd())
    sessions = sorted(project_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    if not sessions:
        print(f"no transcripts in {project_dir}", file=sys.stderr)
        return 1
    session_id = args.session or sessions[-1].stem
    rows = session_rows(project_dir, session_id)
    for row in rows:
        print(_format_row(row))
    main_cost = rows[0].usage.weighted() / 1e6
    sub_cost = sum(r.usage.weighted() for r in rows[1:]) / 1e6
    print(
        f"total {main_cost + sub_cost:.2f}M: main {main_cost:.2f}M, "
        f"subagents {sub_cost:.2f}M ({len(rows) - 1})"
    )
    print("top reads:")
    paths = [project_dir / f"{session_id}.jsonl", *subagent_paths(project_dir, session_id)]
    for file_path, size, reads in top_reads(paths, args.top):
        print(f"{size / 1000:.0f}KB x{reads} {file_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
