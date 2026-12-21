"""The core model: whether one spec object is well formed.

Pydantic checks one object here; relations between objects are checked by the rules.
"""

import re
from collections.abc import Mapping
from enum import StrEnum
from typing import Annotated, Any, ClassVar, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictInt,
    StrictStr,
    TypeAdapter,
    ValidationInfo,
    field_validator,
    model_validator,
)


class ObjectType(StrEnum):
    VISION = "vision"
    ROLE = "role"
    STORY = "story"
    SCREEN = "screen"
    REQ = "req"
    TEST = "test"
    OPEN_QUESTION = "open_question"
    ARCH = "arch"
    DESIGN = "design"


class SectionKind(StrEnum):
    OUTCOME = "outcome"
    OUT_OF_SCOPE = "out_of_scope"
    CONTEXT = "context"


class Status(StrEnum):
    DRAFT = "draft"
    PROPOSED_BY_AI = "proposed_by_ai"
    APPROVED = "approved"
    SUSPECT = "suspect"


class QuestionStatus(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"


class Criticality(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Significance(StrEnum):
    MUST = "must"
    SHOULD = "should"
    COULD = "could"


ID_PATTERN = r"^(VISION|ROLE|STORY|SCREEN|REQ|TEST|OQ|ARCH|DESIGN)_[A-Z0-9]+(_[A-Z0-9]+)*$"
ID_PREFIX: dict[ObjectType, str] = {
    ObjectType.VISION: "VISION",
    ObjectType.ROLE: "ROLE",
    ObjectType.STORY: "STORY",
    ObjectType.SCREEN: "SCREEN",
    ObjectType.REQ: "REQ",
    ObjectType.TEST: "TEST",
    ObjectType.OPEN_QUESTION: "OQ",
    ObjectType.ARCH: "ARCH",
    ObjectType.DESIGN: "DESIGN",
}
# The link table's field names and incoming titles; implemented_by holds code references, not links.
INCOMING_TITLES: dict[str, str] = {
    "parent": "children",
    "actor": "actor_of",
    "uses_screen": "used_by",
    "verifies": "verified_by",
    "affects": "affected_by",
    "vision": "realized_by",
    "satisfies": "satisfied_by",
    "part_of": "units",
    "uses": "used_by_components",
}
LINK_FIELDS = tuple(INCOMING_TITLES)
LINK_TARGETS: dict[tuple[str, ObjectType], frozenset[ObjectType]] = {
    ("vision", ObjectType.STORY): frozenset({ObjectType.VISION}),
    ("parent", ObjectType.REQ): frozenset({ObjectType.STORY, ObjectType.REQ}),
    ("actor", ObjectType.STORY): frozenset({ObjectType.ROLE}),
    ("uses_screen", ObjectType.STORY): frozenset({ObjectType.SCREEN}),
    ("verifies", ObjectType.TEST): frozenset({ObjectType.STORY, ObjectType.REQ}),
    ("affects", ObjectType.OPEN_QUESTION): frozenset(ObjectType),
    ("satisfies", ObjectType.ARCH): frozenset({ObjectType.REQ}),
    ("part_of", ObjectType.DESIGN): frozenset({ObjectType.ARCH}),
    ("uses", ObjectType.ARCH): frozenset({ObjectType.ARCH}),
}
# The marker table, defined once: the verb of a code marker, the types of the objects it may name,
# and the key under which an object lists the places that carry the marker.
IMPLEMENTS = "implements"
VERIFIES = "verifies"
MARKER_TARGETS: dict[str, frozenset[ObjectType]] = {
    IMPLEMENTS: frozenset({ObjectType.DESIGN}),
    VERIFIES: frozenset({ObjectType.STORY, ObjectType.REQ, ObjectType.ARCH, ObjectType.DESIGN}),
}
MARKER_FIELDS: dict[str, str] = {IMPLEMENTS: "implemented_in", VERIFIES: "verified_in"}
_ID_RE = re.compile(ID_PATTERN)


def _check_link(value: str) -> str:
    if _ID_RE.fullmatch(value) is None:
        raise ValueError(f"must match the ID pattern {ID_PATTERN}")
    return value


def _as_list(value: Any) -> Any:
    return value if isinstance(value, list) else [value]


def _is_blank(value: Any) -> bool:
    if isinstance(value, str):
        return not value.strip()
    return value is None or (isinstance(value, list) and not value)


Id = Annotated[StrictStr, AfterValidator(_check_link)]
IdList = Annotated[list[Id], BeforeValidator(_as_list)]
TextList = Annotated[list[StrictStr], BeforeValidator(_as_list)]


def _source_rule(value: str | None, info: ValidationInfo) -> str | None:
    if value is None and info.data.get("status") is Status.DRAFT:
        raise ValueError("source is required when status is draft")
    return value


Source = Annotated[StrictStr | None, AfterValidator(_source_rule)]


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def _drop_blank(cls, data: Any) -> Any:
        """A defined attribute that is null, empty or blank counts as missing."""
        if not isinstance(data, dict):
            return data
        return {k: v for k, v in data.items() if not (k in cls.model_fields and _is_blank(v))}


class _Base(_Frozen):
    PREFIX: ClassVar[str]
    id: StrictStr

    @field_validator("id")
    @classmethod
    def _check_id(cls, value: str) -> str:
        if not value.startswith(cls.PREFIX + "_"):
            raise ValueError(f"must start with prefix {cls.PREFIX}_")
        if _ID_RE.fullmatch(value) is None:
            raise ValueError(f"must match the pattern {ID_PATTERN}")
        return value


class Acceptance(_Frozen):
    given: StrictStr
    when: StrictStr
    then: StrictStr


class SectionMeta(_Base):
    PREFIX = ID_PREFIX[ObjectType.VISION]
    kind: SectionKind
    status: Status
    source: Source = Field(default=None, validate_default=True)


class _Titled(_Base):
    title: StrictStr


class VisionSection(_Titled):
    PREFIX = ID_PREFIX[ObjectType.VISION]
    type: Literal["vision"]
    title: Annotated[StrictStr, Field(min_length=1)]
    kind: SectionKind
    status: Status
    source: Source = Field(default=None, validate_default=True)
    body: StrictStr = ""


class _Content(_Titled):
    description: StrictStr | None = None
    status: Status
    source: Source = Field(default=None, validate_default=True)
    acceptance: list[Acceptance] = Field(default_factory=list)
    failure_cases: list[StrictStr] = Field(default_factory=list)


class _Rated(_Content):
    criticality: Criticality | None = None


class _Linked(_Base):
    implemented_by: TextList = Field(default_factory=list)


class Role(_Rated):
    PREFIX = ID_PREFIX[ObjectType.ROLE]
    type: Literal["role"]


class Screen(_Rated):
    PREFIX = ID_PREFIX[ObjectType.SCREEN]
    type: Literal["screen"]


class Story(_Content, _Linked):
    PREFIX = ID_PREFIX[ObjectType.STORY]
    type: Literal["story"]
    actor: IdList = Field(default_factory=list)
    want: StrictStr | None = None
    so_that: StrictStr | None = None
    significance: Significance | None = None
    uses_screen: IdList = Field(default_factory=list)
    vision: IdList = Field(min_length=1)


class Req(_Rated, _Linked):
    PREFIX = ID_PREFIX[ObjectType.REQ]
    type: Literal["req"]
    parent: Id


class Test(_Rated, _Linked):
    __test__ = False  # not a pytest class, although test modules import it
    PREFIX = ID_PREFIX[ObjectType.TEST]
    type: Literal["test"]
    verifies: IdList = Field(min_length=1)


class Arch(_Content):
    PREFIX = ID_PREFIX[ObjectType.ARCH]
    type: Literal["arch"]
    satisfies: IdList = Field(min_length=1)
    uses: IdList = Field(default_factory=list)
    location: TextList = Field(default_factory=list)


class Design(_Content):
    PREFIX = ID_PREFIX[ObjectType.DESIGN]
    type: Literal["design"]
    part_of: Id


def _resolution_rule(value: str | None, info: ValidationInfo) -> str | None:
    if value is None and info.data.get("status") is QuestionStatus.RESOLVED:
        raise ValueError("resolution is required when status is resolved")
    return value


class OpenQuestion(_Titled):
    PREFIX = ID_PREFIX[ObjectType.OPEN_QUESTION]
    type: Literal["open_question"]
    description: StrictStr | None = None
    status: QuestionStatus
    source: StrictStr | None = None
    resolution: Annotated[StrictStr | None, AfterValidator(_resolution_rule)] = Field(
        default=None, validate_default=True
    )
    alternatives: list[StrictStr] = Field(default_factory=list)
    rationale: StrictStr | None = None
    affects: IdList = Field(default_factory=list)


SpecObject = Annotated[
    VisionSection | Role | Story | Screen | Req | Test | OpenQuestion | Arch | Design,
    Field(discriminator="type"),
]
MODEL_BY_TYPE: dict[ObjectType, type[BaseModel]] = {
    ObjectType.VISION: VisionSection,
    ObjectType.ROLE: Role,
    ObjectType.STORY: Story,
    ObjectType.SCREEN: Screen,
    ObjectType.REQ: Req,
    ObjectType.TEST: Test,
    ObjectType.OPEN_QUESTION: OpenQuestion,
    ObjectType.ARCH: Arch,
    ObjectType.DESIGN: Design,
}
_SPEC_OBJECT = TypeAdapter[SpecObject](SpecObject)


def _check_version(value: int) -> int:
    if value != 0:
        raise ValueError("unsupported schema_version, the supported version is 0")
    return value


class ProjectMeta(_Frozen):
    name: StrictStr
    schema_version: Annotated[StrictInt, AfterValidator(_check_version)]
    language: StrictStr


def parse_object(data: Mapping[str, Any]) -> SpecObject:
    """Validate one raw object as its own type; raises ValidationError."""
    return _SPEC_OBJECT.validate_python(dict(data))


def links_of(obj: SpecObject) -> list[tuple[str, str]]:
    """The (field, target ID) pairs of the object's link fields, in LINK_FIELDS order."""
    pairs: list[tuple[str, str]] = []
    for field in LINK_FIELDS:
        value = getattr(obj, field, None)
        targets = [value] if isinstance(value, str) else (value or [])
        pairs += [(field, target) for target in targets]
    return pairs
