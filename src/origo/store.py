"""The store: spec files in, objects with locations and findings out.

It never raises on user data. A file or object that cannot be read becomes a finding, and the
rest of the spec still loads.
"""

import os
import re
import warnings
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any, NamedTuple

from pydantic import ValidationError
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError
from ruamel.yaml.events import (
    AliasEvent,
    DocumentStartEvent,
    Event,
    MappingEndEvent,
    MappingStartEvent,
    ScalarEvent,
    SequenceEndEvent,
    SequenceStartEvent,
)

from origo.code_markers import Marker, scan_markers
from origo.findings import RULE_SEVERITY, Finding, Location
from origo.model import (
    ID_PATTERN,
    ID_PREFIX,
    ObjectType,
    ProjectMeta,
    SectionMeta,
    SpecObject,
    parse_object,
)

# --- the result of a load -------------------------------------------------------------------


@dataclass(frozen=True)
class LoadedObject:
    obj: SpecObject
    location: Location


@dataclass(frozen=True)
class LeftOut:
    """An item or block that was left out for a finding but still counts as existing."""

    id: str
    type: ObjectType
    location: Location
    parent: str | None = None
    verifies: tuple[str, ...] = ()
    satisfies: tuple[str, ...] = ()
    part_of: str | None = None


@dataclass(frozen=True)
class MisplacedFile:
    """A typed unlisted file, a .yml file directly in stories/, or a typed file of the design
    directory that is not named for its component (an untyped one is only "not a spec file")."""

    path: Path
    first_type: ObjectType | None = None
    first_id: str | None = None
    first_link: str | None = None


_LISTED = ("project.yaml", "vision.md", "roles.yaml", "screens.yaml", "questions.yaml")


@dataclass(frozen=True)
class Spec:
    root: Path
    spec_dir: Path
    project: ProjectMeta | None
    objects: tuple[LoadedObject, ...]
    left_out: tuple[LeftOut, ...] = ()
    misplaced_files: tuple[MisplacedFile, ...] = ()
    # Every file with a yaml-syntax or encoding finding, so that rules can tell a story file that
    # was not read from one that holds no story. It does not resolve links into vision.md:
    # sections of a vision.md whose block has yaml-syntax are absent, and a story citing such a
    # section still gets link-target.
    unread_files: tuple[Path, ...] = ()
    # Listed files whose top level is not a list: the file-shape finding stands for them.
    shapeless_files: tuple[Path, ...] = ()
    # The markers of the project's code (REQ_MARKER_SCAN_SCOPE), sorted, none outside a repository.
    markers: tuple[Marker, ...] = ()

    @property
    def design_dir(self) -> Path:
        """docs/design/ under the project root, which holds the components and design units."""
        return design_dir_of(self.root)

    def index(self) -> dict[str, LoadedObject]:
        """The loaded objects by ID, keeping the first occurrence of each."""
        found: dict[str, LoadedObject] = {}
        for loaded in self.objects:
            found.setdefault(loaded.obj.id, loaded)
        return found

    def occurrences(self) -> list[tuple[str, ObjectType, Location]]:
        """Loaded and left-out items together, in load order."""
        return [(oid, kind, where) for oid, kind, where, _ in self._ordered]

    def first(self, oid: str) -> LoadedObject | LeftOut | None:
        """The first occurrence of an ID in load order, loaded or left out."""
        for found, _, _, entry in self._ordered:
            if found == oid:
                return entry
        return None

    @cached_property
    def _ordered(self) -> list[tuple[str, ObjectType, Location, LoadedObject | LeftOut]]:
        rows: list[tuple[str, ObjectType, Location, LoadedObject | LeftOut]] = [
            (o.obj.id, ObjectType(o.obj.type), o.location, o) for o in self.objects
        ]
        rows += [(lo.id, lo.type, lo.location, lo) for lo in self.left_out]
        return sorted(rows, key=lambda row: (self._file_key(row[2].path), row[2].line or 0))

    def _file_key(self, path: Path) -> tuple[int, str]:
        """Load order: listed spec, architecture, design files, unlisted spec, unlisted design."""
        base = len(_LISTED)
        if path.is_relative_to(self.design_dir):
            rel = path.relative_to(self.design_dir).as_posix()
            if rel == "architecture.yaml":
                return (base + 1, "")
            return (base + (2 if is_design_file_name(rel) else 4), rel)
        rel = path.relative_to(self.spec_dir).as_posix()
        if rel in _LISTED:
            return (_LISTED.index(rel), "")
        listed_story = rel.startswith("stories/") and rel.count("/") == 1 and rel.endswith(".yaml")
        return (base if listed_story else base + 3, rel)


# --- reading YAML ---------------------------------------------------------------------------

_ID_RE = re.compile(ID_PATTERN)
_TYPE_BY_PREFIX = {prefix: kind for kind, prefix in ID_PREFIX.items()}


def is_design_file_name(name: str) -> bool:
    """A file name that makes a design file: an ARCH ID and .yaml, directly in docs/design/."""
    stem = name.removesuffix(".yaml")
    return stem != name and stem.startswith("ARCH_") and _ID_RE.fullmatch(stem) is not None


class _Problem(NamedTuple):
    line: int | None  # 0-based, inside the text that was read
    message: str


def _yaml() -> YAML:
    return YAML(typ="rt")


def _problem_of(err: Exception) -> _Problem:
    mark = getattr(err, "problem_mark", None)
    text = getattr(err, "problem", None) or (str(err).splitlines() or ["invalid YAML"])[0]
    return _Problem(None if mark is None else mark.line, str(text))


def _track(event: Event, stack: list[bool | None]) -> bool:
    """Whether the event is a mapping key. The stack holds the open collections."""
    if isinstance(event, SequenceEndEvent | MappingEndEvent):
        if stack:
            stack.pop()
        return False
    if not isinstance(event, ScalarEvent | AliasEvent | SequenceStartEvent | MappingStartEvent):
        return False
    key = False
    if stack and stack[-1] is not None:
        key = stack[-1]
        stack[-1] = not key
    if isinstance(event, SequenceStartEvent):
        stack.append(None)
    elif isinstance(event, MappingStartEvent):
        stack.append(True)
    return key


def _feature(event: Event, is_key: bool, documents: int) -> str | None:
    if isinstance(event, DocumentStartEvent):
        if event.version is not None or event.tags:
            return "a directive"
        return "a second document" if documents > 1 else None
    if isinstance(event, AliasEvent):
        return "an alias"
    if getattr(event, "anchor", None):
        return "an anchor"
    if getattr(event, "tag", None):
        return "a tag"
    if is_key and isinstance(event, ScalarEvent) and event.value == "<<" and event.style is None:
        return "a merge key"
    return None


def _feature_line(event: Event, text: str) -> int:
    line = event.start_mark.line
    if isinstance(event, DocumentStartEvent) and (event.version is not None or event.tags):
        # the event sits at the "---", the directive is the first "%" line above it
        directive = next(
            (i for i, r in enumerate(text.split("\n")[:line]) if r.startswith("%")), None
        )
        if directive is not None:
            return directive
    return int(line)


def _forbidden(text: str) -> _Problem | None:
    """The first directive, anchor, alias, merge key, tag or second document."""
    documents = 0
    stack: list[bool | None] = []
    for event in _yaml().parse(text):
        if isinstance(event, DocumentStartEvent):
            documents += 1
        feature = _feature(event, _track(event, stack), documents)
        if feature is not None:
            return _Problem(_feature_line(event, text), f"{feature} is not allowed in spec YAML")
    return None


def _read_yaml(text: str) -> tuple[Any, _Problem | None]:
    """The first document with line information, or the one problem that stops it."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter(
                "ignore"
            )  # a reused anchor warns, and anchors are rejected anyway
            docs = list(_yaml().load_all(text))
        problem = _forbidden(text)
    except (YAMLError, ValueError, TypeError, RecursionError) as err:
        return None, _problem_of(err)
    if problem is not None:
        return None, problem
    return (docs[0] if docs else None), None


def _plain(value: Any) -> Any:
    """Plain dicts, lists and scalars, without ruamel's line and style wrappers."""
    if isinstance(value, Mapping):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    if isinstance(value, bool):
        return bool(value)
    for kind in (str, int, float):
        if isinstance(value, kind):
            return kind(value)
    return value


# --- identifying items ----------------------------------------------------------------------


def _valid_id(value: Any) -> str | None:
    if isinstance(value, str) and _ID_RE.fullmatch(value):
        return str(value)
    return None


def design_dir_of(root: Path) -> Path:
    """docs/design/ under a project root: where components and design units live."""
    return root / "docs" / "design"


def _valid_ids(value: Any) -> list[str]:
    values = value if isinstance(value, list) else [value]
    return [found for v in values if (found := _valid_id(v)) is not None]


def _placement_type(item: Mapping[Any, Any]) -> ObjectType | None:
    """The declared type when it is an object type, else the type the ID prefix names."""
    declared = item.get("type")
    if isinstance(declared, str) and declared in set(ObjectType):
        return ObjectType(declared)
    oid = _valid_id(item.get("id"))
    return None if oid is None else _TYPE_BY_PREFIX[oid.split("_", 1)[0]]


def _left_out(
    item: Mapping[Any, Any], location: Location, kind: ObjectType | None = None
) -> LeftOut | None:
    oid, kind = _valid_id(item.get("id")), kind or _placement_type(item)
    if oid is None or kind is None:
        return None
    return LeftOut(
        oid,
        kind,
        location,
        _valid_id(item.get("parent")),
        tuple(_valid_ids(item.get("verifies"))),
        tuple(_valid_ids(item.get("satisfies"))),
        _valid_id(item.get("part_of")),
    )


def _first_link(kind: ObjectType, item: Mapping[Any, Any]) -> str | None:
    if kind is ObjectType.REQ:
        return _valid_id(item.get("parent"))
    if kind is ObjectType.DESIGN:
        return _valid_id(item.get("part_of"))
    if kind is ObjectType.TEST:
        return next(iter(_valid_ids(item.get("verifies"))), None)
    return None


def _misplaced(path: Path, items: list[tuple[Any, int]]) -> MisplacedFile:
    for item, _ in items:
        kind = _placement_type(item)
        if kind is not None:
            return MisplacedFile(path, kind, _valid_id(item.get("id")), _first_link(kind, item))
    return MisplacedFile(path)


def _lc(node: Any) -> Any:
    """The line and column record that ruamel keeps on a parsed list or mapping."""
    return node.lc


def _items_of(data: Any) -> list[tuple[Any, int]]:
    """The mapping items of an unlisted file with their start lines, or none."""
    if isinstance(data, Mapping):
        return [(data, _lc(data).line + 1)]
    if not isinstance(data, list):
        return []
    return [
        (item, _lc(data).item(i)[0] + 1) for i, item in enumerate(data) if isinstance(item, Mapping)
    ]


def _describe(err: ValidationError) -> str:
    parts = []
    for e in err.errors():
        where = ".".join(str(p) for p in e["loc"])
        parts.append(f"{where}: {e['msg']}" if where else str(e["msg"]))
    return "; ".join(parts)


def _project_message(err: ValidationError) -> str:
    text = _describe(err)
    if any(e["loc"][:1] == ("schema_version",) for e in err.errors()) and "0" not in text:
        text += " (the supported schema_version is 0)"
    return text


def _key_line(data: Any, err: ValidationError) -> int | None:
    """The 0-based line of the first rejected key that the mapping holds."""
    for e in err.errors():
        key = e["loc"][0] if e["loc"] else None
        if key in data:
            return int(data.lc.key(key)[0])
    return None


# --- vision.md ------------------------------------------------------------------------------

WS = " \t"
NBSP = " "
OPENER = "<!-- origo"
_FENCE_RE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)$")
_HEADING_RE = re.compile(r" {0,3}(#{1,6})(?:[ \t]+(.*))?$")
_CLOSING_HASHES = re.compile(r"(?:^|[ \t]+)#+$")


class _Heading(NamedTuple):
    level: int
    title: str
    line: int  # 0-based index into the lines


class _Block(NamedTuple):
    opener: int
    closer: int
    heading: _Heading | None  # None: not the first block under a heading
    flagged: bool


def _split_lines(text: str) -> list[str]:
    parts = re.split(r"\r\n|\r|\n", text)
    if parts and parts[-1] == "":
        parts.pop()
    return parts


def _heading(line: str, index: int) -> _Heading | None:
    match = _HEADING_RE.match(line)
    if match is None:
        return None
    title = _CLOSING_HASHES.sub("", (match.group(2) or "").strip(WS)).strip(WS)
    return _Heading(len(match.group(1)), title, index)


def _fence_closer(line: str) -> re.Pattern[str] | None:
    """The pattern of the line that closes the fence this line opens, or None."""
    match = _FENCE_RE.match(line)
    if match is None or (match.group(1)[0] == "`" and "`" in match.group(2)):
        return None
    run = match.group(1)
    return re.compile(rf" {{0,3}}{re.escape(run[0])}{{{len(run)},}}[ \t]*$")


def _near_miss(line: str) -> bool:
    """A comment opener that reads like "<!-- origo" but is not exactly it."""
    lead = line.lstrip(WS + NBSP)
    if not lead.startswith("<!--"):
        return False
    return lead[4:].lstrip(WS + NBSP)[:5].lower() == "origo"


class _Scan:
    """One pass over the lines of vision.md: headings, blocks and what is wrong with them."""

    def __init__(self, lines: list[str]) -> None:
        self.lines = lines
        self.problems: dict[int, str] = {}  # vision-block messages by line index, first wins
        self.headings: list[_Heading] = []
        self.blocks: list[_Block] = []
        self.pending: _Heading | None = None  # the heading still waiting for its block

    def run(self) -> None:
        i = 0
        while i < len(self.lines):
            i = self._step(i)

    def _flag(self, index: int, message: str) -> None:
        self.problems.setdefault(index, message)

    def _step(self, i: int) -> int:
        line = self.lines[i]
        text = line.strip(WS)
        if (closer := _fence_closer(line)) is not None:
            self.pending = None
            return self._skip_fence(i, closer)
        if text == OPENER:
            return self._block(i)
        near = _near_miss(line)
        if near:
            self._flag(i, "near-miss opener: a block opens with exactly '<!-- origo'")
        if near or line.lstrip(WS).startswith("<!--"):
            self.pending = None
            return self._skip_comment(i)
        heading = _heading(line, i)
        if heading is not None:
            self.headings.append(heading)
            self.pending = heading
        elif text:
            self.pending = None
        return i + 1

    def _skip_fence(self, start: int, closer: re.Pattern[str]) -> int:
        hides = False
        for j in range(start + 1, len(self.lines)):
            if closer.match(self.lines[j]):
                return j + 1
            hides = hides or self.lines[j].strip(WS) == OPENER
        if hides:
            self._flag(start, "a fence that is never closed hides a '<!-- origo' line")
        return len(self.lines)

    def _skip_comment(self, start: int) -> int:
        hides, j = False, start
        while j < len(self.lines):
            hides = hides or (j > start and self.lines[j].strip(WS) == OPENER)
            if "-->" in self.lines[j]:
                break
            j += 1
        if hides:
            self._flag(start, "an HTML comment hides a '<!-- origo' line")
        return min(j + 1, len(self.lines))

    def _block(self, i: int) -> int:
        lines = self.lines
        j, arrow = i + 1, None
        while j < len(lines) and lines[j].strip(WS) not in ("-->", OPENER):
            arrow = j if arrow is None and "-->" in lines[j] else arrow
            j += 1
        heading, self.pending = self.pending, None
        if j >= len(lines) or lines[j].strip(WS) == OPENER:
            self._flag(i, "block is not closed: it needs a line that is exactly '-->'")
            return i + 1
        if heading is None:
            self._flag(i, "block is not the first non-blank line under a heading")
        elif arrow is not None:
            self._flag(arrow, "line contains '-->' but is not the block's closing line")
        self.blocks.append(_Block(i, j, heading, heading is None or arrow is not None))
        return j + 1

    def body(self, block: _Block, heading: _Heading) -> str:
        keyed = {b.heading.line for b in self.blocks if b.heading is not None}
        stop = next(
            (
                h.line
                for h in self.headings
                if h.line > block.closer and (h.level <= heading.level or h.line in keyed)
            ),
            len(self.lines),
        )
        cut = [(b.opener, b.closer) for b in self.blocks if b.heading is None]
        rows = [
            self.lines[k]
            for k in range(block.closer + 1, stop)
            if not any(first <= k <= last for first, last in cut)
        ]
        while rows and not rows[0].strip(WS):
            rows.pop(0)
        while rows and not rows[-1].strip(WS):
            rows.pop()
        return "\n".join(rows)


# --- the loader -----------------------------------------------------------------------------


class _Load:
    def __init__(self, spec_dir: Path) -> None:
        self.spec_dir = spec_dir
        self.findings: list[Finding] = []
        self.project: ProjectMeta | None = None
        self.objects: list[LoadedObject] = []
        self.left_out: list[LeftOut] = []
        self.misplaced: list[MisplacedFile] = []
        self.unread: list[Path] = []
        self.shapeless: list[Path] = []
        self.design_dir = design_dir_of(spec_dir.parent)
        self.design_files: list[Path] = []
        self.listings: dict[Path, list[Path]] = {}
        self.markers: tuple[Marker, ...] = ()

    def spec(self) -> Spec:
        return Spec(
            self.spec_dir.parent,
            self.spec_dir,
            self.project,
            tuple(self.objects),
            tuple(self.left_out),
            tuple(self.misplaced),
            tuple(self.unread),
            tuple(self.shapeless),
            self.markers,
        )

    def add(
        self, rule: str, message: str, path: Path, line: int | None = None, oid: str | None = None
    ) -> None:
        finding = Finding(rule, RULE_SEVERITY[rule], message, Location(path, line), oid)
        self.findings.append(finding)

    def run(self) -> None:
        self.load_project()
        self.load_vision()
        for name in ("roles.yaml", "screens.yaml", "questions.yaml"):
            self.load_object_file(self.spec_dir / name)
        for path in self.story_files():
            self.load_object_file(path)
        self.load_design()
        self.load_unlisted()

    def scan_code(self) -> None:
        """Read the markers of the project's code, unless there is no project to read them for."""
        if not is_present(self.spec_dir / "project.yaml"):
            return
        root = self.spec_dir.parent
        self.markers, problem = scan_markers(root, (self.spec_dir, self.design_dir))
        if problem is not None:
            self.add("marker-scan", problem, root)

    # reading

    def mark_unread(self, path: Path) -> None:
        if path not in self.unread:
            self.unread.append(path)

    def read_text(self, path: Path) -> str | None:
        try:
            text = path.read_bytes().decode("utf-8-sig")
        except UnicodeDecodeError:
            self.add("encoding", "the file is not valid UTF-8", path)
        except OSError as err:
            self.add("encoding", f"cannot be read: {err.strerror or err}", path)
        else:
            return text
        self.mark_unread(path)
        return None

    def read_yaml_file(self, path: Path) -> tuple[Any, str | None]:
        """The data of a YAML file and None, or None and the rule that rejected the file."""
        text = self.read_text(path)
        if text is None:
            return None, "encoding"
        data, problem = _read_yaml(text)
        if problem is None:
            return data, None
        line = None if problem.line is None else problem.line + 1
        self.add("yaml-syntax", problem.message, path, line)
        self.mark_unread(path)
        return None, "yaml-syntax"

    # project.yaml

    def load_project(self) -> None:
        path = self.spec_dir / "project.yaml"
        if not is_present(path):
            self.add("missing-project", "project.yaml is missing", path)
            return
        data, failure = self.read_yaml_file(path)
        if failure is not None:
            return
        try:
            self.project = ProjectMeta.model_validate(_plain(data))
        except ValidationError as err:
            self.add("schema", _project_message(err), path)

    # listed object files

    def listing(self, directory: Path) -> list[Path]:
        """The entries of a directory; one encoding finding and nothing when it cannot be listed."""
        if directory not in self.listings:
            try:
                self.listings[directory] = list(directory.iterdir())
            except OSError as err:
                self.add("encoding", f"cannot be read: {err.strerror or err}", directory)
                self.listings[directory] = []
        return self.listings[directory]

    def story_files(self) -> list[Path]:
        stories = self.spec_dir / "stories"
        if not _is_dir(stories):
            return []
        found = [p for p in self.listing(stories) if p.name.endswith(".yaml") and is_present(p)]
        return sorted((p for p in found if not p.name.startswith(".")), key=lambda p: p.name)

    def load_object_file(self, path: Path) -> None:
        if not is_present(path):
            return
        data, failure = self.read_yaml_file(path)
        if failure is not None or data is None:
            return
        if not isinstance(data, list):
            self.add("file-shape", "the top level must be a list of objects", path)
            self.shapeless.append(path)
            return
        for i, item in enumerate(data):
            self.load_item(path, item, _lc(data).item(i)[0] + 1)

    def load_item(self, path: Path, item: Any, line: int) -> None:
        if not isinstance(item, Mapping):
            self.add("file-shape", "the item is not a mapping", path, line)
            return
        plain = _plain(item)
        try:
            obj = parse_object(plain)
        except ValidationError as err:
            self.reject(err, plain, Location(path, line), line)
            return
        self.objects.append(LoadedObject(obj, Location(path, line)))

    def reject(
        self,
        err: ValidationError,
        plain: Mapping[Any, Any],
        where: Location,
        line: int,
        kind: ObjectType | None = None,
    ) -> None:
        """A schema finding at `line`, and the item kept as left out, located at `where`."""
        self.add("schema", _describe(err), where.path, line, _valid_id(plain.get("id")))
        left_out = _left_out(plain, where, kind)
        if left_out is not None:
            self.left_out.append(left_out)

    # vision.md

    def load_vision(self) -> None:
        path = self.spec_dir / "vision.md"
        text = self.read_text(path) if is_present(path) else None
        if text is None:
            return
        scan = _Scan(_split_lines(text))
        scan.run()
        for index, message in sorted(scan.problems.items()):
            self.add("vision-block", message, path, index + 1)
        for block in scan.blocks:
            if block.heading is not None and not block.flagged:
                self.load_section(path, scan, block, block.heading)

    def load_section(self, path: Path, scan: _Scan, block: _Block, heading: _Heading) -> None:
        first = block.opener + 2  # the 1-based line of the block's first YAML line
        where = Location(path, heading.line + 1)
        data, problem = _read_yaml("\n".join(scan.lines[block.opener + 1 : block.closer]))
        if problem is not None:
            self.add("yaml-syntax", problem.message, path, first + (problem.line or 0))
            self.mark_unread(path)
        elif not isinstance(data, Mapping):
            self.add("schema", "a block must hold a YAML mapping", path, where.line)
        else:
            self.build_section(scan, block, heading, data, where)

    def build_section(
        self, scan: _Scan, block: _Block, heading: _Heading, data: Any, where: Location
    ) -> None:
        plain = _plain(data)
        try:
            SectionMeta.model_validate(plain)
        except ValidationError as err:
            key_line = _key_line(data, err)
            line = heading.line + 1 if key_line is None else block.opener + 2 + key_line
            self.reject(err, plain, where, line, ObjectType.VISION)
            return
        whole = {
            **plain,
            "type": "vision",
            "title": heading.title,
            "body": scan.body(block, heading),
        }
        try:
            self.objects.append(LoadedObject(parse_object(whole), where))
        except ValidationError as err:
            self.reject(err, plain, where, heading.line + 1, ObjectType.VISION)

    # the design directory

    def load_design(self) -> None:
        """architecture.yaml, then the design files by name; nothing when docs/design is absent."""
        if not _is_dir(self.design_dir):
            if os.path.lexists(self.design_dir):
                message = "the design directory is not a directory"
                self.add("unexpected-file", message, self.design_dir)
            return
        self.load_object_file(self.design_dir / "architecture.yaml")
        named = [p for p in self.listing(self.design_dir) if is_design_file_name(p.name)]
        self.design_files = sorted((p for p in named if is_present(p)), key=lambda p: p.name)
        for path in self.design_files:
            self.load_object_file(path)

    # unlisted files

    def load_unlisted(self) -> None:
        listed = {self.spec_dir / name for name in _LISTED} | set(self.story_files())
        self.judge_unlisted(self.spec_dir, listed)
        if _is_dir(self.design_dir):
            listed = {self.design_dir / "architecture.yaml", *self.design_files}
            self.judge_unlisted(self.design_dir, listed)

    def judge_unlisted(self, root: Path, listed: set[Path]) -> None:
        """The unlisted YAML files under the spec or the design directory, sorted by path."""
        skip = self.design_dir if root == self.spec_dir else None
        files = [p for p in _yaml_files(root, skip) if p not in listed]
        files.sort(key=lambda p: p.relative_to(root).as_posix())
        typed_roots: set[Path | None] = set()
        for path in files:
            if self.load_unlisted_file(path, root):
                typed_roots.add(self.foreign_root(path, root))
        for directory in self.foreign_dirs(root):
            if directory not in typed_roots:
                self.add("unexpected-file", "the directory holds no spec objects", directory)

    def load_unlisted_file(self, path: Path, root: Path) -> bool:
        """Read one unlisted file; True when it is typed."""
        data, failure = self.read_yaml_file(path)
        if failure == "encoding":
            return False
        items = _items_of(data)
        typed = any("type" in item for item, _ in items)
        story_yml = root == self.spec_dir and path.parent == root / "stories"
        if typed or (story_yml and path.suffix == ".yml"):
            self.misplaced.append(_misplaced(path, items))
            self.left_out += [
                lo for item, line in items if (lo := _left_out(item, Location(path, line)))
            ]
        elif failure is None and path.parent == root:
            self.add("unexpected-file", "not a spec file", path)
        return typed

    def foreign_root(self, path: Path, root: Path) -> Path | None:
        """The topmost foreign directory above the file, or None when the file sits in a root."""
        parts = path.relative_to(root).parts
        depth = 2 if root == self.spec_dir and parts[0] == "stories" else 1
        return root.joinpath(*parts[:depth]) if len(parts) > depth else None

    def foreign_dirs(self, root: Path) -> list[Path]:
        stories = root / "stories"
        in_spec = root == self.spec_dir
        parents = [root, stories] if in_spec and _is_dir(stories) else [root]
        skip = {stories, self.design_dir} if in_spec else set()
        found = [d for p in parents for d in self.listing(p) if _is_dir(d) and d not in skip]
        return sorted(d for d in found if not d.name.startswith("."))


def is_present(path: Path) -> bool:
    """A file, or a symlink that may dangle: reading it then reports a finding."""
    try:
        return path.is_file() or path.is_symlink()
    except OSError:
        return True  # unreadable: the reader opens it and reports why


def _is_dir(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError:
        return False


def _yaml_files(root: Path, skip: Path | None = None) -> Iterable[Path]:
    """Every YAML file under the directory at any depth, skipping dot-names and one directory."""
    for dirpath, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".") and Path(dirpath, d) != skip]
        wanted = (n for n in names if n.endswith((".yaml", ".yml")) and not n.startswith("."))
        yield from (Path(dirpath) / name for name in wanted)


def load_spec(spec_dir: Path) -> tuple[Spec, list[Finding]]:
    """Load a spec directory. Every problem in it becomes a finding."""
    try:
        spec_dir = spec_dir.resolve()
    except (OSError, RuntimeError):  # a symlink loop
        spec_dir = spec_dir.absolute()
    load = _Load(spec_dir)
    if _is_dir(spec_dir):
        load.run()
        load.scan_code()
    else:
        load.add("missing-spec-dir", "the spec directory does not exist", spec_dir)
    return load.spec(), load.findings
