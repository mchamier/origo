"""Query commands: print one object, its tree, a story's slice or a filtered list.

The functions are read-only. They take a loaded `Spec` and raise `QueryError` for a bad ID.
"""

from collections.abc import Collection
from dataclasses import dataclass, replace
from io import StringIO
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML

from origo.code_markers import locations_by_id
from origo.findings import Finding, Severity
from origo.model import (
    MARKER_FIELDS,
    Arch,
    Design,
    ObjectType,
    OpenQuestion,
    Req,
    SpecObject,
    Story,
    Test,
    VisionSection,
    links_of,
)
from origo.store import LeftOut, LoadedObject, Spec

_FILE_RULES = ("yaml-syntax", "file-shape", "encoding")
_NO_DESIGN_PREFIXES = ("ROLE", "SCREEN", "OQ")  # a tree for these loads no design file
_HOMES = {"VISION": "vision.md", "ROLE": "roles.yaml", "SCREEN": "screens.yaml"}
_ARCHITECTURE = "architecture.yaml"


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


def _mapping(obj: SpecObject, marked: dict[str, dict[str, list[str]]]) -> dict[str, Any]:
    if isinstance(obj, VisionSection):
        data = obj.model_dump(mode="json")
        keys = ["id", "type", "kind", "status"]
        keys += ["source"] if data.get("source") is not None else []
        return {k: data[k] for k in [*keys, "title", "body"]}
    data = obj.model_dump(mode="json", exclude_none=True)
    return {k: v for k, v in data.items() if v != []} | marked.get(obj.id, {})


@dataclass(frozen=True)
class _View:
    objs: dict[str, SpecObject]
    sections: tuple[str, ...]  # vision.md order
    marked: dict[str, dict[str, list[str]]]  # ID -> computed key -> locations

    @classmethod
    def of(cls, spec: Spec) -> "_View":
        objs = {oid: loaded.obj for oid, loaded in spec.index().items()}
        sections = tuple(o.obj.id for o in spec.objects if isinstance(o.obj, VisionSection))
        types = {oid: ObjectType(obj.type) for oid, obj in objs.items()}
        return cls(objs, sections, locations_by_id(spec.markers, spec.root, types))

    def locations(self, oid: str, level: int) -> list[str]:
        """An object's location lines, one level under it: implements, then verifies."""
        verbs = {key: verb for verb, key in MARKER_FIELDS.items()}
        indent = "  " * (level + 1)
        return [
            f"{indent}{where} ({verbs[key]})"
            for key, wheres in self.marked.get(oid, {}).items()
            for where in wheres
        ]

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

    def components_of(self, req_id: str) -> list[str]:
        return sorted(
            o.id for o in self.objs.values() if isinstance(o, Arch) and req_id in o.satisfies
        )

    def users_of(self, arch_id: str) -> list[str]:
        """The components whose uses names this one, in ID order."""
        return sorted(o.id for o in self.objs.values() if isinstance(o, Arch) and arch_id in o.uses)

    def used_by(self, comps: list[str]) -> list[str]:
        """The loaded components that the uses of these components name, without these."""
        named = {u for c in comps for u in getattr(self.objs[c], "uses", [])}
        return sorted(u for u in named - set(comps) if isinstance(self.objs.get(u), Arch))

    def units_of(self, arch_id: str) -> list[str]:
        return sorted(
            o.id for o in self.objs.values() if isinstance(o, Design) and o.part_of == arch_id
        )

    def stories_of(self, obj: SpecObject) -> list[str]:
        if isinstance(obj, Design) and isinstance(self.objs.get(obj.part_of), Arch):
            obj = self.objs[obj.part_of]
        targets: list[str] = []
        if isinstance(obj, Arch):
            targets = [t for t in obj.satisfies if isinstance(self.objs.get(t), Req)]
        elif isinstance(obj, Test):
            targets = list(obj.verifies)
        if targets:
            found = {self.story_of(target) for target in targets}
            return sorted(s for s in found if s is not None)
        if isinstance(obj, Arch | Design):
            return []
        story = self.story_of(obj.id)
        return [story] if story else []

    def cited_sections(self, story: Story) -> list[str]:
        return [s for s in self.sections if s in story.vision]

    def subtree(self, oid: str, level: int, mark: str, out: list[str], seen: set[str]) -> None:
        out.append(_text(self.objs[oid], level, oid == mark))
        for test in self.tests_of(oid):
            out.append(_text(self.objs[test], level + 1, test == mark))
        out += self.locations(oid, level)
        if isinstance(self.objs[oid], Req):
            for comp in self.components_of(oid):
                out.append(_text(self.objs[comp], level + 1, comp == mark))
                out += self.locations(comp, level + 1)
                for unit in self.units_of(comp):
                    out.append(_text(self.objs[unit], level + 2, unit == mark))
                    out += self.locations(unit, level + 2)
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
    view = _View.of(spec)
    return _dump(_mapping(view.get(oid), view.marked))


def tree_lines(spec: Spec, oid: str) -> list[str]:
    """The lines of the tree around one object."""
    view = _View.of(spec)
    obj = view.get(oid)
    if isinstance(obj, VisionSection):
        citing = sorted(
            o.id for o in view.objs.values() if isinstance(o, Story) and oid in o.vision
        )
        out = [_text(obj, 0, True)]
        bare = replace(view, marked={})
        for sid in citing:
            out += bare.story_tree(sid, oid, header=False, level=1)
        return out
    if isinstance(obj, Story | Req | Test | Arch | Design):
        stories = view.stories_of(obj)
        if not stories:
            return [_text(obj, 0, True), *view.locations(oid, 0)]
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
    comps = sorted({c for r in reqs for c in view.components_of(r)})
    used = view.used_by(comps)
    units = sorted({u for c in comps for u in view.units_of(c)})
    ids = [*view.cited_sections(story), story_id, *people, *reqs, *comps, *used, *units, *tests]
    asked = sorted(
        o.id for o in view.objs.values() if isinstance(o, OpenQuestion) and {*ids} & {*o.affects}
    )
    return [_mapping(view.objs[i], view.marked) for i in [*ids, *asked]]


def _component_questions(view: _View) -> list[OpenQuestion]:
    comps = {oid for oid, obj in view.objs.items() if isinstance(obj, Arch)}
    return sorted(
        (o for o in view.objs.values() if isinstance(o, OpenQuestion) and comps & {*o.affects}),
        key=lambda o: o.id,
    )


def component_questions(spec: Spec) -> list[OpenQuestion]:
    """Every loaded open question, open or resolved, whose affects names a loaded component."""
    return _component_questions(_View.of(spec))


def architecture_items(spec: Spec) -> list[dict[str, Any]]:
    """The mappings of REQ_QUERY_ARCHITECTURE: the components, then the questions that bind them."""
    view = _View.of(spec)
    items: list[dict[str, Any]] = []
    for oid in sorted(o for o, obj in view.objs.items() if isinstance(obj, Arch)):
        users = view.users_of(oid)
        items.append(
            _mapping(view.objs[oid], view.marked) | ({"used_by_components": users} if users else {})
        )
    return items + [_mapping(q, view.marked) for q in _component_questions(view)]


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


def _reached(item: LeftOut, ids: set[str]) -> bool:
    return bool(
        item.parent in ids
        or ids & {*item.verifies, *item.satisfies}
        or (item.part_of is not None and item.part_of in ids)
    )


def expand_printed(spec: Spec, ids: set[str], uses_of: Collection[str] = ()) -> set[str]:
    """The printed IDs plus those that would have been printed had every item loaded.

    A `uses` link counts only from a component in `uses_of`."""
    objs = _View.of(spec).objs
    grown = set(ids)
    for oid in ids & objs.keys():
        grown |= {
            t
            for field, t in links_of(objs[oid])
            if t not in objs and (field != "uses" or oid in uses_of)
        }
    grown |= {i.id for i in spec.left_out if _reached(i, ids)}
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


def _satisfies(spec: Spec, oid: str) -> tuple[str, ...]:
    found = spec.first(oid)
    obj = found.obj if isinstance(found, LoadedObject) else found
    return tuple(obj.satisfies) if isinstance(obj, Arch | LeftOut) else ()


def _design_files(spec: Spec, ids: set[str], requested: str | None) -> set[Path]:
    """The files that hold the components of a printed requirement and the units of a component
    that is the requested ID or satisfies a printed requirement, not those of a used component."""
    files = {
        spec.design_dir / f"{oid}.yaml"
        for oid in ids
        if oid.startswith("ARCH_") and (oid == requested or ids & {*_satisfies(spec, oid)})
    }
    if any(oid.startswith("REQ_") for oid in ids):
        files.add(spec.design_dir / _ARCHITECTURE)
    return files


def _holding_files(
    spec: Spec, ids: set[str], requested: str | None, with_design: bool, whole: bool
) -> set[Path]:
    files = {where.path for oid, _, where in spec.occurrences() if oid in ids}
    files.update(home for oid in ids if (home := _home_file(spec, oid)) is not None)
    files |= {spec.design_dir / _ARCHITECTURE} if whole else set()
    return files | (_design_files(spec, ids, requested) if with_design else set())


def _home_file(spec: Spec, oid: str) -> Path | None:
    prefix = oid.split("_", 1)[0]
    if prefix == "STORY":
        return spec.spec_dir / "stories" / f"{oid}.yaml"
    if prefix == "ARCH":
        return spec.design_dir / _ARCHITECTURE
    return spec.spec_dir / _HOMES[prefix] if prefix in _HOMES else None


def blocking_findings(
    spec: Spec,
    findings: list[Finding],
    ids: set[str],
    requested: str | None,
    with_design: bool = False,
    whole_architecture: bool = False,
) -> list[Finding]:
    """The errors that touch the slice: they name or lie in a printed object, or break its file."""
    ranges = _ranges(spec, ids)
    wanted = ids | ({requested} if requested else set())
    holders = _holding_files(spec, wanted, requested, with_design, whole_architecture)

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


def tree_prints_design(oid: str) -> bool:
    """Whether the tree around this ID can print components, so their files count."""
    return oid.split("_", 1)[0] not in _NO_DESIGN_PREFIXES
