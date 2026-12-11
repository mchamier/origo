"""Query commands: print one object, its tree, a story's slice or a filtered list.

The functions are read-only. They take a loaded `Spec` and raise `QueryError` for a bad ID.
"""

from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML

from origo.findings import Finding, Severity
from origo.model import (
    OpenQuestion,
    Req,
    SpecObject,
    Story,
    Test,
    VisionSection,
    links_of,
)
from origo.store import Spec

_FILE_RULES = ("yaml-syntax", "file-shape", "encoding")
_HOMES = {"VISION": "vision.md", "ROLE": "roles.yaml", "SCREEN": "screens.yaml"}


class QueryError(Exception):
    """A query that names an unknown ID or an ID of the wrong type."""


def _text(obj: SpecObject, level: int = 0, star: bool = False) -> str:
    line = f"{'  ' * level}{obj.id} ({obj.type}, {obj.status}) {obj.title}"
    return line + " *" if star else line


def _dump(data: Any) -> str:
    yaml = YAML()
    yaml.default_flow_style = False
    buffer = StringIO()
    yaml.dump(data, buffer)
    return buffer.getvalue().rstrip("\n")


def _mapping(obj: SpecObject) -> dict[str, Any]:
    if isinstance(obj, VisionSection):
        data = obj.model_dump(mode="json")
        keys = ["id", "type", "kind", "status"]
        keys += ["source"] if data.get("source") is not None else []
        return {k: data[k] for k in [*keys, "title", "body"]}
    data = obj.model_dump(mode="json", exclude_none=True)
    return {k: v for k, v in data.items() if v != []}


@dataclass(frozen=True)
class _View:
    objs: dict[str, SpecObject]
    sections: tuple[str, ...]  # vision.md order

    @classmethod
    def of(cls, spec: Spec) -> "_View":
        objs = {oid: loaded.obj for oid, loaded in spec.index().items()}
        sections = tuple(o.obj.id for o in spec.objects if isinstance(o.obj, VisionSection))
        return cls(objs, sections)

    def get(self, oid: str) -> SpecObject:
        if oid not in self.objs:
            raise QueryError(f"unknown ID: {oid}")
        return self.objs[oid]

    def tests_of(self, oid: str) -> list[str]:
        return sorted(o.id for o in self.objs.values() if isinstance(o, Test) and oid in o.verifies)

    def reqs_under(self, oid: str) -> list[str]:
        return sorted(o.id for o in self.objs.values() if isinstance(o, Req) and o.parent == oid)

    def story_of(self, oid: str) -> str | None:
        seen: set[str] = set()
        while oid in self.objs and oid not in seen:
            seen.add(oid)
            obj = self.objs[oid]
            if isinstance(obj, Story):
                return oid
            if not isinstance(obj, Req):
                return None
            oid = obj.parent
        return None

    def stories_of(self, obj: SpecObject) -> list[str]:
        if isinstance(obj, Test):
            found = {self.story_of(target) for target in obj.verifies}
            return sorted(s for s in found if s is not None)
        story = self.story_of(obj.id)
        return [story] if story else []

    def cited_sections(self, story: Story) -> list[str]:
        return [s for s in self.sections if s in story.vision]

    def subtree(self, oid: str, level: int, mark: str, out: list[str], seen: set[str]) -> None:
        out.append(_text(self.objs[oid], level, oid == mark))
        for test in self.tests_of(oid):
            out.append(_text(self.objs[test], level + 1, test == mark))
        for child in self.reqs_under(oid):
            if child not in seen:
                seen.add(child)
                self.subtree(child, level + 1, mark, out, seen)

    def story_tree(self, sid: str, mark: str, header: bool = True, level: int = 0) -> list[str]:
        story = self.objs[sid]
        out: list[str] = []
        if header and isinstance(story, Story):
            out = [_text(self.objs[s], 0, s == mark) for s in self.cited_sections(story)]
        self.subtree(sid, level, mark, out, {sid})
        return out

    def linked(self, obj: SpecObject) -> list[str]:
        ids = {t for _, t in links_of(obj) if t in self.objs}
        ids |= {o.id for o in self.objs.values() if obj.id in {t for _, t in links_of(o)}}
        return sorted(ids - {obj.id})


def show_object(spec: Spec, oid: str) -> str:
    """The object as one YAML mapping."""
    return _dump(_mapping(_View.of(spec).get(oid)))


def tree_lines(spec: Spec, oid: str) -> list[str]:
    """The lines of the tree around one object."""
    view = _View.of(spec)
    obj = view.get(oid)
    if isinstance(obj, VisionSection):
        citing = sorted(
            o.id for o in view.objs.values() if isinstance(o, Story) and oid in o.vision
        )
        out = [_text(obj, 0, True)]
        for sid in citing:
            out += view.story_tree(sid, oid, header=False, level=1)
        return out
    if isinstance(obj, Story | Req | Test):
        stories = view.stories_of(obj)
        if not stories:
            return [_text(obj, 0, True)]
        return [line for sid in stories for line in view.story_tree(sid, oid)]
    return [_text(obj, 0, True)] + [_text(view.objs[t], 1) for t in view.linked(obj)]


def _descendants(view: _View, sid: str) -> list[str]:
    found: set[str] = set()
    stack = [sid]
    while stack:
        fresh = [c for c in view.reqs_under(stack.pop()) if c not in found]
        found.update(fresh)
        stack.extend(fresh)
    return sorted(found)


def context_items(spec: Spec, story_id: str) -> list[dict[str, Any]]:
    """The mappings of a story's slice, in the order of REQ_QUERY_CONTEXT."""
    view = _View.of(spec)
    story = view.get(story_id)
    if not isinstance(story, Story):
        raise QueryError(f"not a story: {story_id}")
    people = sorted({*story.actor, *story.uses_screen} & view.objs.keys())
    reqs = _descendants(view, story_id)
    wanted = {story_id, *reqs}
    tests = sorted(
        o.id for o in view.objs.values() if isinstance(o, Test) and wanted & {*o.verifies}
    )
    ids = [*view.cited_sections(story), story_id, *people, *reqs, *tests]
    asked = sorted(
        o.id for o in view.objs.values() if isinstance(o, OpenQuestion) and {*ids} & {*o.affects}
    )
    return [_mapping(view.objs[i]) for i in [*ids, *asked]]


def dump_context(items: list[dict[str, Any]]) -> str:
    """The items as one YAML list."""
    return _dump(items)


def list_lines(spec: Spec, type_: str | None, status: str | None, affects: str | None) -> list[str]:
    """The lines of the objects that match every given filter, in ID order."""
    view = _View.of(spec)
    if affects is not None:
        view.get(affects)
    kept = [
        o
        for o in view.objs.values()
        if (type_ is None or o.type == type_)
        and (status is None or str(o.status) == status)
        and (affects is None or (isinstance(o, OpenQuestion) and affects in o.affects))
    ]
    return [_text(o) for o in sorted(kept, key=lambda o: o.id)]


def expand_printed(spec: Spec, ids: set[str]) -> set[str]:
    """The printed IDs plus those that would have been printed had every item loaded."""
    objs = _View.of(spec).objs
    grown = set(ids)
    for oid in ids & objs.keys():
        grown |= {t for _, t in links_of(objs[oid]) if t not in objs}
    grown |= {i.id for i in spec.left_out if i.parent in ids or ids & set(i.verifies)}
    return grown


def _ranges(spec: Spec, ids: set[str]) -> list[tuple[Path, int, float]]:
    rows = spec.occurrences()
    lines: dict[Path, list[int]] = {}
    for _, _, where in rows:
        lines.setdefault(where.path, []).append(where.line or 0)
    out: list[tuple[Path, int, float]] = []
    for oid, _, where in rows:
        later = [n for n in lines[where.path] if n > (where.line or 0)]
        if oid in ids:
            out.append((where.path, where.line or 0, min(later, default=float("inf"))))
    return out


def _holding_files(spec: Spec, ids: set[str]) -> set[Path]:
    files = {where.path for oid, _, where in spec.occurrences() if oid in ids}
    files.update(home for oid in ids if (home := _home_file(spec, oid)) is not None)
    return files


def _home_file(spec: Spec, oid: str) -> Path | None:
    prefix = oid.split("_", 1)[0]
    if prefix == "STORY":
        return spec.spec_dir / "stories" / f"{oid}.yaml"
    return spec.spec_dir / _HOMES[prefix] if prefix in _HOMES else None


def blocking_findings(
    spec: Spec, findings: list[Finding], ids: set[str], requested: str | None
) -> list[Finding]:
    """The errors that touch the slice: they name or lie in a printed object, or break its file."""
    ranges = _ranges(spec, ids)
    holders = _holding_files(spec, ids | ({requested} if requested else set()))

    def inside(finding: Finding) -> bool:
        line = finding.location.line
        return line is not None and any(
            p == finding.location.path and start <= line < end for p, start, end in ranges
        )

    return [
        f
        for f in findings
        if f.severity is Severity.ERROR
        and (
            f.object_id in ids
            or inside(f)
            or (f.rule in _FILE_RULES and f.location.path in holders)
        )
    ]
