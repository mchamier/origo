"""Command-line entry point for origo."""

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from origo import __version__
from origo.docs_project import remove_project, write_project
from origo.findings import Severity, format_json, format_text, has_errors
from origo.model import ObjectType, QuestionStatus, Status
from origo.query import (
    QueryError,
    architecture_items,
    blocking_findings,
    context_items,
    dump_context,
    expand_printed,
    list_lines,
    show_object,
    tree_lines,
    tree_prints_design,
)
from origo.store import Spec
from origo.validate import run_validation


def _validate(spec_dir: Path, output: str) -> int:
    spec, findings = run_validation(spec_dir)
    if output == "json":
        print(format_json(findings, spec.root))
    else:
        if findings:
            print(format_text(findings, spec.root))
        errors = sum(f.severity is Severity.ERROR for f in findings)
        print(f"{errors} error(s), {len(findings) - errors} warning(s)")
    return 1 if has_errors(findings) else 0


def _compile(spec_dir: Path, out_dir: Path) -> int:
    spec, findings = run_validation(spec_dir)
    if findings:
        print(format_text(findings, spec.root))
    if has_errors(findings):
        remove_project(out_dir)
        return 1
    write_project(spec, out_dir)
    return 0


Render = Callable[[Spec], tuple[str, set[str]]]


def _first_words(lines: list[str]) -> set[str]:
    return {line.split()[0] for line in lines}


def _query(
    spec_dir: Path,
    requested: str | None,
    render: Render,
    with_design: bool = False,
    whole_architecture: bool = False,
) -> int:
    spec, findings = run_validation(spec_dir)
    problem = ""
    try:
        text, printed = render(spec)
    except QueryError as exc:
        text, printed, problem = "", {requested} if requested else set(), str(exc)
    blocking = blocking_findings(
        spec, findings, printed, requested, with_design and not problem, whole_architecture
    )
    if blocking:
        print(format_text(blocking, spec.root), file=sys.stderr)
        return 1
    if problem:
        print(problem, file=sys.stderr)
        return 1
    if text:
        print(text)
    errors = sum(f.severity is Severity.ERROR for f in findings)
    if errors:
        print(f"{errors} error(s) elsewhere; run origo validate", file=sys.stderr)
    return 0


def _render_show(oid: str) -> Render:
    return lambda spec: (show_object(spec, oid), {oid})


def _render_tree(oid: str) -> Render:
    def render(spec: Spec) -> tuple[str, set[str]]:
        lines = tree_lines(spec, oid)
        return "\n".join(lines), expand_printed(spec, _first_words(lines))

    return render


def _render_context(oid: str) -> Render:
    def render(spec: Spec) -> tuple[str, set[str]]:
        items = context_items(spec, oid)
        ids = {item["id"] for item in items}
        arch = [item for item in items if item["type"] == ObjectType.ARCH]
        own = {item["id"] for item in arch if ids & {*item["satisfies"]}}
        used = {item["id"] for item in arch} - own
        return dump_context(items), expand_printed(spec, ids - used, uses_of=own) | used

    return render


def _render_architecture(spec: Spec) -> tuple[str, set[str]]:
    items = architecture_items(spec)
    left_out = {lo.id for lo in spec.left_out if lo.type is ObjectType.ARCH}
    return dump_context(items), {item["id"] for item in items} | left_out


def _render_list(args: argparse.Namespace) -> Render:
    def render(spec: Spec) -> tuple[str, set[str]]:
        lines = list_lines(spec, args.type, args.status, args.affects)
        return "\n".join(lines), _first_words(lines)

    return render


def _add_query_commands(commands: Any) -> None:
    for name, what in (("show", "ID"), ("tree", "ID"), ("context", "STORY_ID")):
        sub = commands.add_parser(name, help=f"{name} by {what}")
        sub.add_argument("oid", metavar=what)
        sub.add_argument("spec_dir", nargs="?", default="spec", type=Path, metavar="SPEC_DIR")
    whole = commands.add_parser("architecture", help="print the components and their questions")
    whole.add_argument("spec_dir", nargs="?", default="spec", type=Path, metavar="SPEC_DIR")
    found = commands.add_parser("list", help="list objects by type, status and affects")
    found.add_argument("--type", choices=[t.value for t in ObjectType])
    statuses = dict.fromkeys([*(s.value for s in Status), *(s.value for s in QuestionStatus)])
    found.add_argument("--status", choices=list(statuses))
    found.add_argument("--affects", metavar="ID")
    found.add_argument("spec_dir", nargs="?", default="spec", type=Path, metavar="SPEC_DIR")


def _with_design(args: argparse.Namespace) -> bool:
    """Whether the command prints components: context does, and tree unless for ROLE, SCREEN, OQ."""
    if args.command == "tree":
        return tree_prints_design(args.oid)
    return bool(args.command == "context")


def _dispatch(args: argparse.Namespace) -> int:
    if args.command == "validate":
        return _validate(args.spec_dir, args.output)
    if args.command == "compile":
        return _compile(args.spec_dir, args.out_dir)
    if args.command == "list":
        return _query(args.spec_dir, args.affects, _render_list(args))
    if args.command == "architecture":
        return _query(args.spec_dir, None, _render_architecture, whole_architecture=True)
    renders = {"show": _render_show, "tree": _render_tree, "context": _render_context}
    if args.command in renders:
        return _query(args.spec_dir, args.oid, renders[args.command](args.oid), _with_design(args))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="origo", description="origo: AI spec framework")
    parser.add_argument("--version", action="version", version=f"origo {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="check a spec directory")
    validate.add_argument("spec_dir", nargs="?", default="spec", type=Path, metavar="SPEC_DIR")
    validate.add_argument("--format", choices=("text", "json"), default="text", dest="output")
    compile_ = commands.add_parser("compile", help="write the spec as a Sphinx-Needs project")
    compile_.add_argument("spec_dir", nargs="?", default="spec", type=Path, metavar="SPEC_DIR")
    compile_.add_argument("-o", "--out-dir", default="build/docs", type=Path, metavar="OUT_DIR")
    _add_query_commands(commands)
    return _dispatch(parser.parse_args(argv))


def run() -> None:
    raise SystemExit(main())
