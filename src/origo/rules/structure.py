"""Structural rules: unique IDs and file placement."""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from origo.findings import RULE_SEVERITY, Finding, Location
from origo.model import ObjectType
from origo.store import LeftOut, LoadedObject, Spec, is_design_file_name, is_present

# --- unique IDs -----------------------------------------------------------------------------


def _relative(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def check_unique_ids(spec: Spec) -> Iterator[Finding]:
    """Each occurrence of an ID after the first, at its own location."""
    first: dict[str, Location] = {}
    for oid, _, where in spec.occurrences():
        if oid not in first:
            first[oid] = where
            continue
        origin = first[oid]
        at = _relative(origin.path, spec.root) + (f":{origin.line}" if origin.line else "")
        yield Finding(
            "duplicate-id",
            RULE_SEVERITY["duplicate-id"],
            f"duplicate ID; first at {at}",
            where,
            oid,
        )


# --- file placement -------------------------------------------------------------------------

_FIXED_HOME = {
    ObjectType.VISION: "vision.md",
    ObjectType.ROLE: "roles.yaml",
    ObjectType.SCREEN: "screens.yaml",
    ObjectType.OPEN_QUESTION: "questions.yaml",
}
_STORY_FILE_TYPES = {ObjectType.STORY, ObjectType.REQ, ObjectType.TEST, ObjectType.OPEN_QUESTION}


def _a(noun: str) -> str:
    """The noun with its indefinite article."""
    return f"{'an' if noun[0] in 'aeiou' else 'a'} {noun}"


@dataclass(frozen=True)
class _Item:
    id: str
    type: ObjectType
    location: Location
    parent: str | None
    verifies: tuple[str, ...]
    part_of: str | None = None

    @property
    def link(self) -> str | None:
        """The first link that leads to a home: a req's parent, a test's first target, a
        design's component."""
        if self.type is ObjectType.REQ:
            return self.parent
        if self.type is ObjectType.DESIGN:
            return self.part_of
        return self.verifies[0] if self.type is ObjectType.TEST and self.verifies else None


def _item_of(entry: LoadedObject | LeftOut) -> _Item:
    if isinstance(entry, LeftOut):
        loc = entry.location
        return _Item(entry.id, entry.type, loc, entry.parent, entry.verifies, entry.part_of)
    obj = entry.obj
    parent = getattr(obj, "parent", None)
    verifies = tuple(getattr(obj, "verifies", None) or ())
    part_of = getattr(obj, "part_of", None)
    return _Item(obj.id, ObjectType(obj.type), entry.location, parent, verifies, part_of)


class _Placement:
    def __init__(self, spec: Spec) -> None:
        self.spec = spec
        self.misplaced = {m.path for m in spec.misplaced_files}
        entries: list[LoadedObject | LeftOut] = [*spec.objects, *spec.left_out]
        everything = [_item_of(e) for e in entries]
        self.everything = everything
        self.items = sorted(
            (i for i in everything if i.location.path not in self.misplaced),
            key=lambda i: (i.location.path.as_posix(), i.location.line or 0),
        )
        self.bad: set[str] = set()  # IDs of stories with a file-placement error
        self.found: list[Finding] = []

    def error(self, message: str, where: Location, oid: str | None = None) -> None:
        rule = "file-placement"
        self.found.append(Finding(rule, RULE_SEVERITY[rule], message, where, oid))

    def rel(self, path: Path) -> str:
        return _relative(path, self.spec.spec_dir)

    def named(self, home: str) -> str:
        """A spec home as the project root names it, such as spec/roles.yaml."""
        return f"{self.spec.spec_dir.name}/{home}"

    def design_home(self, name: str) -> str:
        """A home in the design directory as the project root names it; "" is the directory."""
        home = _relative(self.spec.design_dir, self.spec.root)
        return f"{home}/{name}"

    def in_design_file(self, path: Path) -> bool:
        """architecture.yaml or a design file, the listed files of the design directory."""
        directory = self.spec.design_dir
        if path == directory / "architecture.yaml":
            return True
        return path.parent == directory and is_design_file_name(path.name)

    def in_story_file(self, path: Path) -> bool:
        rel = self.rel(path)
        return rel.startswith("stories/") and rel.count("/") == 1 and rel.endswith(".yaml")

    def story_of(self, oid: str | None) -> str | None:
        """The story a req's parent chain, or a link to a story, reaches."""
        seen: set[str] = set()
        while oid is not None and oid not in seen:
            seen.add(oid)
            entry = self.spec.first(oid)
            if entry is None:
                return None
            item = _item_of(entry)
            if item.type is ObjectType.STORY:
                return oid
            if item.type is not ObjectType.REQ:
                return None
            oid = item.parent
        return None

    def component(self, oid: str | None) -> str | None:
        """The ID when it names a component, loaded or left out."""
        entry = self.spec.first(oid) if oid else None
        return oid if entry is not None and _item_of(entry).type is ObjectType.ARCH else None

    def home(self, kind: ObjectType | None, oid: str | None, link: str | None) -> str | None:
        """The home of an object, named from the project root."""
        if kind is None:
            return None
        if kind in _FIXED_HOME:
            return self.named(_FIXED_HOME[kind])
        if kind is ObjectType.ARCH:
            return self.design_home("architecture.yaml")
        if kind is ObjectType.DESIGN:
            arch_id = self.component(link)
            return self.design_home(f"{arch_id}.yaml" if arch_id else "")
        sid = oid if kind is ObjectType.STORY else self.story_of(link)
        return self.story_home(sid)

    def story_home(self, sid: str | None) -> str:
        return self.named(f"stories/{sid}.yaml" if sid else "stories/")

    def run(self) -> list[Finding]:
        self.misplaced_files()
        for item in self.items:
            self.check_home(item)
        self.story_files()
        self.design_files()
        for item in self.items:
            if self.in_story_file(item.location.path):
                self.check_chain(item)
        return self.found

    # a file the layout does not assign

    def misplaced_files(self) -> None:
        for m in self.spec.misplaced_files:
            home = self.home(m.first_type, m.first_id, m.first_link)
            text = "the file is not a place for spec objects"
            self.error(
                f"{text}; its first object belongs in {home}" if home else text, Location(m.path)
            )
        for item in self.everything:
            if item.type is ObjectType.STORY and item.location.path in self.misplaced:
                self.bad.add(item.id)

    # an object in a file of the wrong kind

    def fits(self, item: _Item) -> bool:
        path = item.location.path
        if item.type in _STORY_FILE_TYPES and self.in_story_file(path):
            return True
        if item.type in _FIXED_HOME:
            return _FIXED_HOME[item.type] == self.rel(path)
        if item.type is ObjectType.ARCH:
            return path == self.spec.design_dir / "architecture.yaml"
        if item.type is ObjectType.DESIGN and self.in_design_file(path):
            arch_id = self.component(item.part_of)
            return arch_id is None or path == self.spec.design_dir / f"{arch_id}.yaml"
        return False

    def check_home(self, item: _Item) -> None:
        if self.fits(item):
            return
        home = self.home(item.type, item.id, item.link)
        self.error(f"{_a(item.type.value)} belongs in {home}", item.location, item.id)
        if item.type is ObjectType.STORY:
            self.bad.add(item.id)

    # one story per story file

    def story_files(self) -> None:
        directory = self.spec.spec_dir / "stories"
        try:
            paths = sorted(directory.glob("*.yaml")) if directory.is_dir() else []
        except OSError:  # the loader already reported the directory
            return
        for path in paths:
            if not path.name.startswith(".") and is_present(path):
                self.check_story_file(path)

    def check_story_file(self, path: Path) -> None:
        stories = [i for i in self.items if i.location.path == path and i.type is ObjectType.STORY]
        if not stories:
            if path not in self.spec.unread_files:
                self.error("the story file holds no story", Location(path))
            return
        chosen = next((s for s in stories if s.id == path.stem), stories[0])
        for story in stories:
            if story is chosen and story.id == path.stem:
                continue
            self.error(f"a story belongs in {self.story_home(story.id)}", story.location, story.id)
            self.bad.add(story.id)

    # a design file holds a design unit

    def design_files(self) -> None:
        directory = self.spec.design_dir
        try:
            paths = sorted(directory.iterdir()) if directory.is_dir() else []
        except OSError:  # the loader already reported the directory
            return
        for path in paths:
            if is_design_file_name(path.name) and is_present(path):
                self.check_design_file(path)

    def check_design_file(self, path: Path) -> None:
        designs = [i for i in self.items if i.location.path == path and i.type is ObjectType.DESIGN]
        if designs or path in self.spec.unread_files or path in self.spec.shapeless_files:
            return
        self.error("the design file holds no design unit", Location(path))

    # a req or test in the file of its story

    def check_chain(self, item: _Item) -> None:
        if item.type is ObjectType.REQ:
            self.check_req(item)
        elif item.type is ObjectType.TEST:
            self.check_test(item)

    def check_req(self, req: _Item) -> None:
        sid = self.story_of(req.parent)
        if sid is not None and sid not in self.bad:
            self.require_file(req, sid)

    def check_test(self, test: _Item) -> None:
        for target in test.verifies:
            entry = self.spec.first(target)
            if entry is not None and _item_of(entry).location.path == test.location.path:
                return
        stories = [s for t in test.verifies if (s := self.story_of(t)) is not None]
        if stories and not self.bad & set(stories):
            self.require_file(test, stories[0])

    def require_file(self, item: _Item, sid: str) -> None:
        entry = self.spec.first(sid)
        if entry is not None and _item_of(entry).location.path != item.location.path:
            home = self.story_home(sid)
            self.error(f"{_a(item.type.value)} belongs in {home}", item.location, item.id)


def check_file_placement(spec: Spec) -> Iterator[Finding]:
    """Every object in the file its type belongs in, one story per story file."""
    yield from _Placement(spec).run()
