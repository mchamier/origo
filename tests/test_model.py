"""Tests for the core model: one object at a time (Task 4)."""

from datetime import date

import pytest
from pydantic import ValidationError
from support.specs import own_spec_items

from origo.model import (
    INCOMING_TITLES,
    LINK_FIELDS,
    LINK_TARGETS,
    MODEL_BY_TYPE,
    Arch,
    Criticality,
    Design,
    ObjectType,
    ProjectMeta,
    QuestionStatus,
    SectionKind,
    SectionMeta,
    Significance,
    Status,
    Story,
    links_of,
    parse_object,
)

BOOKING_STORY = {  # origo_goal.md §7 example as a story: want from the quote, no so_that
    "id": "STORY_BOOK_VISIT",
    "type": "story",
    "title": "Rezerwacja wizyty",
    "actor": "ROLE_CLIENT",
    "want": "sam się zapisać",
    "vision": "VISION_BOOKING",
    "status": "approved",
    "source": "chcę żeby klient mógł sam się zapisać",
    "acceptance": [
        {
            "given": "wolny termin",
            "when": "klient wybiera termin i potwierdza",
            "then": "wizyta jest zapisana i klient dostaje potwierdzenie",
        }
    ],
    "failure_cases": ["termin zajęty w międzyczasie"],
}
BOOKING_SECTION = {"id": "VISION_BOOKING", "kind": "outcome", "status": "proposed_by_ai"}  # a block
BOOKING_REQ = {
    "id": "REQ_A",
    "type": "req",
    "title": "Jeden termin, jedna wizyta",
    "parent": "STORY_BOOK_VISIT",
    "status": "proposed_by_ai",
}
BOOKING_TEST = {
    "id": "TEST_A",
    "type": "test",
    "title": "Dwie rezerwacje jednego terminu",
    "verifies": "REQ_A",
    "status": "proposed_by_ai",
}
MINIMAL = {k: BOOKING_STORY[k] for k in ("id", "type", "title", "status", "vision")}
ROLE = {"id": "ROLE_CLIENT", "type": "role", "title": "Klient", "status": "approved"}
QUESTION = {
    "id": "OQ_LANG",
    "type": "open_question",
    "title": "Which language?",
    "status": "open",
    "affects": "STORY_BOOK_VISIT",
}


PARTS = {
    "title": "T",
    "status": "proposed_by_ai",
    "acceptance": [{"given": "g", "when": "w", "then": "t"}],
    "failure_cases": ["f"],
}
ARCH = {"id": "ARCH_A", "type": "arch", "satisfies": ["REQ_A"], **PARTS}
DESIGN = {"id": "DESIGN_A", "type": "design", "part_of": "ARCH_A", **PARTS}


def locs(exc: pytest.ExceptionInfo[ValidationError]) -> list[tuple[object, ...]]:
    return [e["loc"] for e in exc.value.errors()]


@pytest.mark.verifies("REQ_OBJECT_TYPES", "REQ_LINK_TYPES")
def test_parses_booking_story():
    obj = parse_object(BOOKING_STORY)
    assert isinstance(obj, Story) and obj.actor == ["ROLE_CLIENT"]
    assert obj.vision == ["VISION_BOOKING"]  # the scalar becomes a list
    assert obj.want == "sam się zapisać" and obj.so_that is None and obj.significance is None
    assert obj.acceptance[0].when == "klient wybiera termin i potwierdza"


@pytest.mark.verifies("REQ_OBJECT_TYPES")
def test_story_minimal_parses():
    story = parse_object(MINIMAL)
    assert isinstance(story, Story) and story.want is None and story.actor == []


@pytest.mark.verifies("REQ_OBJECT_TYPES")
def test_model_follows_the_attribute_table():
    assert [list(e) for e in (Status, QuestionStatus, Criticality, Significance, SectionKind)] == [
        ["draft", "proposed_by_ai", "approved", "suspect"],
        ["open", "resolved"],
        ["low", "medium", "high"],
        ["must", "should", "could"],
        ["outcome", "out_of_scope", "context"],
    ]
    assert [t.value for t in ObjectType] == [
        "vision", "role", "story", "screen", "req", "test", "open_question", "arch", "design",
    ]  # fmt: skip
    common = {"id", "type", "title", "description", "status", "source"}
    rated = {"criticality", "acceptance", "failure_cases"}
    link = {"implemented_by"}
    expected = {
        ObjectType.VISION: ({"id", "type", "title", "kind", "status", "source", "body"}, 5),
        ObjectType.ROLE: (common | rated, 4),
        ObjectType.SCREEN: (common | rated, 4),
        ObjectType.STORY: (
            common
            | {"acceptance", "failure_cases", "actor", "want", "so_that", "significance"}
            | {"uses_screen", "vision"}
            | link,
            5,
        ),
        ObjectType.REQ: (common | rated | {"parent"} | link, 5),
        ObjectType.TEST: (common | rated | {"verifies"} | link, 5),
        ObjectType.OPEN_QUESTION: (
            common | {"resolution", "alternatives", "rationale", "affects"},
            4,
        ),
        ObjectType.ARCH: (
            common | {"acceptance", "failure_cases", "satisfies", "uses", "location"},
            5,
        ),
        ObjectType.DESIGN: (common | {"acceptance", "failure_cases", "part_of"}, 5),
    }
    for object_type, (fields, required_count) in expected.items():
        model = MODEL_BY_TYPE[object_type]
        assert set(model.model_fields) == fields, object_type
        required = {n for n, f in model.model_fields.items() if f.is_required()}
        assert len(required) == required_count, (object_type, required)
    assert {n for n, f in Story.model_fields.items() if f.is_required()} == {
        "id", "type", "title", "status", "vision",
    }  # fmt: skip


@pytest.mark.verifies("REQ_OBJECT_TYPES")
@pytest.mark.parametrize(
    "data, key",
    [
        ({**BOOKING_REQ, "status": "done"}, "status"),
        (
            {**BOOKING_REQ, "acceptance": [{"given": "a", "when": "b", "then": "c", "and": "d"}]},
            "and",
        ),
        ({**ROLE, "title": ""}, "title"),
        ({**QUESTION, "criticality": "low"}, "criticality"),
        ({**QUESTION, "acceptance": []}, "acceptance"),
        ({**QUESTION, "failure_cases": ["x"]}, "failure_cases"),
    ],
)
def test_schema_errors_name_the_attribute(data, key):
    with pytest.raises(ValidationError) as exc:
        parse_object(data)
    assert exc.value.errors()[0]["loc"][-1] == key


@pytest.mark.verifies("REQ_OBJECT_TYPES")
def test_missing_type_is_named():
    with pytest.raises(ValidationError, match="'type'"):
        parse_object({k: v for k, v in BOOKING_STORY.items() if k != "type"})


@pytest.mark.verifies("REQ_OBJECT_TYPES", "REQ_STRICT_FIELDS")
def test_bare_values_count_as_missing():
    bare = {**MINIMAL, "actor": None, "failure_cases": None}
    assert parse_object(bare) == parse_object(MINIMAL)
    assert parse_object({**MINIMAL, "want": "  "}).want is None
    for data, key in (
        ({**MINIMAL, "title": "  "}, "title"),
        ({**MINIMAL, "colour": None}, "colour"),
    ):
        with pytest.raises(ValidationError) as exc:
            parse_object(data)
        assert exc.value.errors()[0]["loc"][-1] == key


@pytest.mark.verifies("REQ_STRICT_FIELDS")
@pytest.mark.parametrize("bad", [True, 12, 1.5, date(2026, 11, 13)])
@pytest.mark.parametrize("field", ["title", "want", "failure_cases", "implemented_by", "given"])
def test_text_fields_reject_non_text(field, bad):
    if field == "failure_cases" or field == "implemented_by":
        data = {**BOOKING_STORY, field: [bad]}
    elif field == "given":
        data = {**BOOKING_STORY, "acceptance": [{**BOOKING_STORY["acceptance"][0], "given": bad}]}
    else:
        data = {**BOOKING_STORY, field: bad}
    with pytest.raises(ValidationError) as exc:
        parse_object(data)
    assert field in {loc for loc in exc.value.errors()[0]["loc"]}


@pytest.mark.verifies("REQ_LINK_TYPES")
def test_link_values_accepted():
    assert parse_object({**BOOKING_TEST, "verifies": "STORY_BOOK_VISIT"}).verifies == [
        "STORY_BOOK_VISIT"
    ]
    one = parse_object({**BOOKING_REQ, "implemented_by": "src/origo/model.py"})
    assert one.implemented_by == ["src/origo/model.py"]
    assert parse_object({**BOOKING_REQ, "implemented_by": None}).implemented_by == []


@pytest.mark.verifies("REQ_LINK_TYPES")
@pytest.mark.parametrize(
    "data, field",
    [
        ({k: v for k, v in BOOKING_REQ.items() if k != "parent"}, "parent"),
        ({**BOOKING_REQ, "parent": ["STORY_BOOK_VISIT"]}, "parent"),
        ({**BOOKING_STORY, "vision": "VISION_A, VISION_B"}, "vision"),
    ],
)
def test_link_values_rejected(data, field):
    with pytest.raises(ValidationError) as exc:
        parse_object(data)
    assert field in exc.value.errors()[0]["loc"]


@pytest.mark.verifies("REQ_LINK_TYPES")
def test_scalar_link_fields_become_lists():
    story = parse_object({**BOOKING_STORY, "uses_screen": "SCREEN_CALENDAR"})
    assert story.uses_screen == ["SCREEN_CALENDAR"]
    assert parse_object(BOOKING_TEST).verifies == ["REQ_A"]


@pytest.mark.verifies("REQ_LINK_TYPES")
@pytest.mark.parametrize(
    "data",
    [
        {k: v for k, v in BOOKING_TEST.items() if k != "verifies"},
        {**BOOKING_TEST, "verifies": []},
    ],
)
def test_test_requires_verifies(data):
    with pytest.raises(ValidationError, match="verifies"):
        parse_object(data)


@pytest.mark.verifies("REQ_LINK_TYPES")
@pytest.mark.parametrize("data", [BOOKING_STORY, BOOKING_REQ, BOOKING_TEST])
def test_implemented_by_on_story_req_and_test(data):
    obj = parse_object({**data, "implemented_by": ["src/origo/model.py"]})
    assert obj.implemented_by == ["src/origo/model.py"]


@pytest.mark.verifies("REQ_LINK_TYPES")
def test_links_of_lists_field_and_target_pairs():
    story = parse_object({**BOOKING_STORY, "uses_screen": ["SCREEN_CALENDAR"]})
    assert links_of(story) == [
        ("actor", "ROLE_CLIENT"),
        ("uses_screen", "SCREEN_CALENDAR"),
        ("vision", "VISION_BOOKING"),
    ]
    assert links_of(parse_object(BOOKING_REQ)) == [("parent", "STORY_BOOK_VISIT")]


@pytest.mark.verifies("REQ_OBJECT_TYPES")
def test_significance_values():
    parsed = [
        parse_object({**BOOKING_STORY, "significance": s}).significance
        for s in ("must", "should", "could")
    ]
    assert parsed == list(Significance)
    with pytest.raises(ValidationError, match="significance"):
        parse_object({**BOOKING_STORY, "significance": "wont"})


@pytest.mark.verifies("REQ_OBJECT_TYPES")
def test_significance_only_on_stories():
    with pytest.raises(ValidationError, match="significance"):
        parse_object({**BOOKING_REQ, "significance": "must"})
    with pytest.raises(ValidationError, match="significance"):
        SectionMeta.model_validate({**BOOKING_SECTION, "significance": "must"})


@pytest.mark.verifies("REQ_OBJECT_TYPES", "REQ_LINK_TYPES")
@pytest.mark.parametrize("field, value", [("parent", "VISION_BOOKING"), ("criticality", "medium")])
def test_story_rejects_parent_and_criticality(field, value):
    with pytest.raises(ValidationError, match=field):
        parse_object({**BOOKING_STORY, field: value})


@pytest.mark.verifies("REQ_LINK_TYPES")
@pytest.mark.parametrize(
    "data",
    [{k: v for k, v in BOOKING_STORY.items() if k != "vision"}, {**BOOKING_STORY, "vision": []}],
)
def test_story_requires_vision(data):
    with pytest.raises(ValidationError, match="vision"):
        parse_object(data)


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_STRICT_FIELDS")
@pytest.mark.parametrize(
    "data, key",
    [
        ({**BOOKING_SECTION, "colour": "red"}, "colour"),
        *[
            ({k: v for k, v in BOOKING_SECTION.items() if k != missing}, missing)
            for missing in ("id", "kind", "status")
        ],
        ({**BOOKING_SECTION, "kind": "goal"}, "kind"),
        ({**BOOKING_SECTION, "status": "open"}, "status"),
    ],
)
def test_section_meta_is_strict(data, key):
    with pytest.raises(ValidationError) as exc:
        SectionMeta.model_validate(data)
    assert exc.value.errors()[0]["loc"] == (key,)  # match="id" would hit "validation"


@pytest.mark.verifies("REQ_VISION_SECTIONS")
def test_vision_section_requires_title():
    section = {"type": "vision", "title": "Klient zapisuje się sam", **BOOKING_SECTION}
    assert parse_object(section).title == "Klient zapisuje się sam"
    assert parse_object(section).body == ""
    with pytest.raises(ValidationError, match="title"):
        parse_object({**section, "title": ""})


@pytest.mark.verifies("REQ_PROVENANCE")
def test_section_meta_draft_requires_source():
    assert SectionMeta.model_validate(BOOKING_SECTION).source is None  # AI-originated
    with pytest.raises(ValidationError, match="source"):
        SectionMeta.model_validate({**BOOKING_SECTION, "status": "draft"})
    meta = SectionMeta.model_validate(
        {**BOOKING_SECTION, "status": "draft", "source": "chcę żeby klient mógł sam się zapisać"}
    )
    assert meta.kind is SectionKind.OUTCOME and meta.status is Status.DRAFT


@pytest.mark.verifies("REQ_STRICT_FIELDS")
def test_rejects_unknown_field():
    with pytest.raises(ValidationError, match="acceptence"):
        parse_object({**BOOKING_REQ, "acceptence": []})
    with pytest.raises(ValidationError, match="colour"):
        parse_object({**BOOKING_STORY, "colour": "red"})


@pytest.mark.verifies("REQ_ID_FORMAT")
@pytest.mark.parametrize(
    "parse, data, match",
    [
        (parse_object, {**BOOKING_STORY, "id": "REQ_X"}, "prefix STORY_"),
        (parse_object, {**BOOKING_STORY, "id": "FEAT_003"}, "prefix STORY_"),
        (parse_object, {**BOOKING_STORY, "id": "story_003"}, "prefix STORY_"),
        (parse_object, {**BOOKING_STORY, "id": "STORY-003"}, "prefix STORY_"),
        (parse_object, {**BOOKING_STORY, "id": "STORY_"}, "pattern"),
        (parse_object, {**BOOKING_STORY, "id": "STORY__A"}, "pattern"),
        (parse_object, {**BOOKING_STORY, "id": "STORY_BOOK_VISIT\n"}, "pattern"),
        (SectionMeta.model_validate, {**BOOKING_SECTION, "id": "ROLE_X"}, "prefix VISION_"),
        (parse_object, {**DESIGN, "id": "ARCH_LOADER"}, "DESIGN_"),
        (parse_object, {**ARCH, "id": "DESIGN_X"}, "ARCH_"),
    ],
)
def test_rejects_bad_ids(parse, data, match):
    with pytest.raises(ValidationError, match=match):
        parse(data)


@pytest.mark.verifies("REQ_OBJECT_TYPES")
def test_rejects_unknown_type():
    with pytest.raises(ValidationError, match="feature") as exc:
        parse_object({**BOOKING_STORY, "type": "feature"})
    assert all(t.value in str(exc.value) for t in ObjectType)


@pytest.mark.verifies("REQ_PROVENANCE")
def test_draft_requires_source():
    no_source = {k: v for k, v in BOOKING_STORY.items() if k != "source"}
    with pytest.raises(ValidationError, match="source"):
        parse_object({**no_source, "status": "draft"})
    for status in ("proposed_by_ai", "approved"):  # AI-originated, and that stays visible
        assert parse_object({**no_source, "status": status}).source is None


@pytest.mark.verifies("REQ_PROVENANCE")
def test_blank_source_counts_as_missing():
    draft = {k: v for k, v in BOOKING_STORY.items() if k != "source"}
    draft["status"] = "draft"

    def errors(data):
        with pytest.raises(ValidationError) as exc:
            parse_object(data)
        return [(e["loc"], e["msg"]) for e in exc.value.errors()]

    assert errors({**draft, "source": "   "}) == errors(draft)
    assert parse_object({**BOOKING_STORY, "source": "  "}).source is None


@pytest.mark.verifies("REQ_QUESTION_LIFECYCLE")
def test_question_lifecycle():
    assert parse_object(QUESTION).affects == ["STORY_BOOK_VISIT"]
    with pytest.raises(ValidationError, match="resolution"):
        parse_object({**QUESTION, "status": "resolved"})
    for status in ("approved", "proposed_by_ai"):
        with pytest.raises(ValidationError, match="status"):
            parse_object({**QUESTION, "status": status})


@pytest.mark.verifies("REQ_QUESTION_LIFECYCLE")
def test_resolution_rules():
    for blank in ("", "  ", None):
        with pytest.raises(ValidationError) as exc:
            parse_object({**QUESTION, "status": "resolved", "resolution": blank})
        assert locs(exc) == [("open_question", "resolution")]
    assert parse_object({**QUESTION, "resolution": "Polish"}).resolution == "Polish"


@pytest.mark.verifies("REQ_LINK_TYPES")
def test_link_table_matches_model_fields():
    for object_type, model in MODEL_BY_TYPE.items():
        declared = {field for (field, source) in LINK_TARGETS if source is object_type}
        assert declared == set(model.model_fields) & set(LINK_FIELDS), object_type


@pytest.mark.verifies("REQ_LINK_TYPES", "REQ_DESIGN_LINKS")
def test_link_table_incoming_titles():
    assert INCOMING_TITLES == {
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
    assert tuple(INCOMING_TITLES) == LINK_FIELDS
    assert LINK_FIELDS[-3:] == ("satisfies", "part_of", "uses")
    assert LINK_TARGETS[("uses", ObjectType.ARCH)] == frozenset({ObjectType.ARCH})
    assert LINK_TARGETS[("satisfies", ObjectType.ARCH)] == frozenset({ObjectType.REQ})
    assert LINK_TARGETS[("part_of", ObjectType.DESIGN)] == frozenset({ObjectType.ARCH})
    assert LINK_TARGETS[("verifies", ObjectType.TEST)] == {ObjectType.STORY, ObjectType.REQ}
    assert "implemented_by" not in INCOMING_TITLES


@pytest.mark.verifies("REQ_OBJECT_TYPES")
def test_own_spec_objects_parse():
    for item in own_spec_items():
        parse_object(item)


@pytest.mark.verifies("REQ_SPEC_LAYOUT")
@pytest.mark.parametrize(
    "data, key",
    [
        ({"name": "origo", "schema_version": 1, "language": "en"}, "schema_version"),
        ({"name": "origo", "schema_version": False, "language": "en"}, "schema_version"),
        ({"name": "origo", "schema_version": 0}, "language"),
        ({"name": "origo", "schema_version": 0, "language": "en", "colour": "red"}, "colour"),
        ({"name": "  ", "schema_version": 0, "language": "en"}, "name"),
    ],
)
def test_project_meta_is_strict(data, key):
    meta = ProjectMeta.model_validate({"name": "origo", "schema_version": 0, "language": "en"})
    assert meta.name == "origo" and meta.schema_version == 0 and meta.language == "en"
    with pytest.raises(ValidationError) as exc:
        ProjectMeta.model_validate(data)
    assert exc.value.errors()[0]["loc"] == (key,)


@pytest.mark.verifies("REQ_ARCH_OBJECTS", "REQ_DESIGN_OBJECTS")
def test_arch_and_design_parse():
    arch = parse_object(ARCH)
    assert isinstance(arch, Arch) and arch.satisfies == ["REQ_A"]
    assert arch.acceptance[0].then == "t" and arch.failure_cases == ["f"]
    design = parse_object(DESIGN)
    assert isinstance(design, Design) and design.part_of == "ARCH_A"
    assert design.acceptance[0].when == "w" and design.failure_cases == ["f"]


@pytest.mark.verifies("REQ_ARCH_OBJECTS", "REQ_ARCH_LOCATION", "REQ_OBJECT_TYPES")
@pytest.mark.parametrize(
    "change, key",
    [
        ({"satisfies": None}, "satisfies"),
        ({"satisfies": []}, "satisfies"),
        ({"__drop": "satisfies"}, "satisfies"),
        ({"part_of": "ARCH_B"}, "part_of"),
        ({"location": 3}, "location"),
        ({"location": ["src/a", 42]}, "location"),
        ({"uses": "arch_b"}, "uses"),
        ({"criticality": "high"}, "criticality"),
        ({"implemented_by": ["src/x.py"]}, "implemented_by"),
    ],
)
def test_arch_rejects(change, key):
    drop = change.get("__drop")
    data = {k: v for k, v in ARCH.items() if k != drop} | {
        k: v for k, v in change.items() if k != "__drop"
    }
    with pytest.raises(ValidationError, match=key):
        parse_object(data)


@pytest.mark.verifies("REQ_DESIGN_OBJECTS", "REQ_DESIGN_LINKS", "REQ_ARCH_LOCATION")
@pytest.mark.parametrize(
    "change, key",
    [
        ({"part_of": ["ARCH_A"]}, "part_of"),
        ({"part_of": ["ARCH_A", "ARCH_B"]}, "part_of"),
        ({"part_of": "ARCH_A, ARCH_B"}, "part_of"),
        ({"__drop": "part_of"}, "part_of"),
        ({"satisfies": ["REQ_A"]}, "satisfies"),
        ({"uses": ["ARCH_B"]}, "uses"),
        ({"location": "src"}, "location"),
        ({"implemented_by": ["src/x.py"]}, "implemented_by"),
        ({"criticality": "high"}, "criticality"),
    ],
)
def test_design_rejects(change, key):
    drop = change.get("__drop")
    data = {k: v for k, v in DESIGN.items() if k != drop} | {
        k: v for k, v in change.items() if k != "__drop"
    }
    with pytest.raises(ValidationError, match=key):
        parse_object(data)


@pytest.mark.verifies("REQ_DESIGN_LINKS")
def test_scalar_satisfies_becomes_list():
    assert parse_object({**ARCH, "satisfies": "REQ_A"}).satisfies == ["REQ_A"]


@pytest.mark.verifies("REQ_ARCH_LOCATION")
def test_only_components_have_location():
    for data in (BOOKING_REQ, BOOKING_STORY):
        with pytest.raises(ValidationError, match="location"):
            parse_object({**data, "location": "src"})


@pytest.mark.verifies(
    "REQ_ARCH_LOCATION", "REQ_ARCH_OBJECTS", "REQ_DESIGN_LINKS", "REQ_OBJECT_TYPES"
)
def test_arch_location_and_uses():
    arch = parse_object(ARCH | {"location": "src/a", "uses": "ARCH_B"})
    assert arch.location == ["src/a"] and arch.uses == ["ARCH_B"]
    two = parse_object(ARCH | {"location": ["src/a", "src/b.py"]})
    assert two.location == ["src/a", "src/b.py"]
    assert parse_object(ARCH | {"location": "./src/"}).location == ["./src/"]
    blank = parse_object(ARCH | {"location": [], "uses": None})
    assert blank.location == [] and blank.uses == []
    assert parse_object(ARCH | {"location": None}).location == []
    assert parse_object(ARCH | {"location": "  "}).location == []
    assert parse_object(ARCH | {"location": [" "]}).location == [" "]
    assert parse_object(ARCH).location == []
    assert list(Arch.model_fields)[-3:] == ["satisfies", "uses", "location"]
