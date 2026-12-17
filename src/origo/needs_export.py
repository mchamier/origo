"""The needs.json export of a spec (REQ_COMPILE_NEEDS_JSON, REQ_DOCS_BUILD_CLEAN).

Checked at plan time (2026-12-10): `needimport` reads the envelope through `ub_needs_exchange`,
that is `current_version`, then `versions.<v>.needs.<id>`; the body field is `content`,
`created` is not required, and a record's `id` equals its key. sphinx-needs does not parse
titles or string options, so they render literally without escaping. Every body part sits in a
literal block, which keeps lines that start with `.. `, `- `, `1. `, `:field:` or `----`, a
trailing `::` and inline markup characters. In the site text each need starts with a header
line `<type>: <title> <ID>`.

Known limits, not tested in M0: a docutils literal block turns a tab into spaces and drops the
indentation that every line of a text shares.
"""

import json
from collections.abc import Mapping
from enum import Enum
from typing import Any

from origo.code_markers import locations_by_id
from origo.model import (
    LINK_FIELDS,
    MARKER_FIELDS,
    ObjectType,
    OpenQuestion,
    SpecObject,
    VisionSection,
)
from origo.sphinx_config import CORE_FIELDS, option_types
from origo.store import Spec


def literal(text: str) -> str:
    """The text as an RST literal block: `::`, a blank line, then each line indented by four."""
    if not text:
        return ""
    lines = (f"    {line}" if line else "" for line in text.split("\n"))
    return "::\n\n" + "\n".join(lines)


def _items(label: str, texts: list[str]) -> list[str]:
    return [f"**{label}**", *(literal(text) for text in texts)] if texts else []


def _parts(obj: Any) -> list[str]:
    parts = [literal(obj.description or "")]
    acceptance = [
        f"given: {a.given}\nwhen: {a.when}\nthen: {a.then}" for a in getattr(obj, "acceptance", [])
    ]
    parts += _items("Acceptance", acceptance)
    parts += _items("Failure cases", list(getattr(obj, "failure_cases", [])))
    if isinstance(obj, OpenQuestion):
        parts += _items("Resolution", [obj.resolution or ""])
        parts += _items("Alternatives", list(obj.alternatives))
        parts += _items("Rationale", [obj.rationale or ""])
    return parts


def render_body(obj: SpecObject) -> str:
    """The need's body: every part of the object as literal blocks under origo's own labels."""
    if isinstance(obj, VisionSection):
        return literal(obj.body)
    return "\n\n".join(part for part in _parts(obj) if part)


def _link_values(obj: SpecObject, field: str) -> list[str]:
    value = getattr(obj, field, None)
    return [value] if isinstance(value, str) else list(value or [])


def _option_value(value: Any, kind: str) -> Any:
    if kind == "array":
        return list(value)
    return value.value if isinstance(value, Enum) else value


def need_of(obj: SpecObject, marked: Mapping[str, list[str]] | None = None) -> dict[str, Any]:
    """One need: core fields, content, the links that hold IDs, the options that are set, and
    the computed marker keys in `marked`."""
    need: dict[str, Any] = {key: str(getattr(obj, key)) for key in CORE_FIELDS}
    need["content"] = render_body(obj)
    for field in LINK_FIELDS:
        if values := _link_values(obj, field):
            need[field] = values
    for name, kind in option_types().items():
        value = getattr(obj, name, None)
        if value is not None and value != [] and value != "":
            need[name] = _option_value(value, kind)
    for key in MARKER_FIELDS.values():
        if marked and marked.get(key):
            need[key] = list(marked[key])
    return need


def to_needs_json(spec: Spec) -> dict[str, Any]:
    """The Sphinx-Needs exchange object: one need per loaded object, in load order."""
    assert spec.project is not None, "compile only a spec with no error finding"
    types = {oid: ObjectType(loaded.obj.type) for oid, loaded in spec.index().items()}
    marked = locations_by_id(spec.markers, spec.root, types)
    needs = {
        loaded.obj.id: need_of(loaded.obj, marked.get(loaded.obj.id)) for loaded in spec.objects
    }
    return {
        "project": spec.project.name,
        "current_version": "0",
        "versions": {"0": {"needs": needs}},
    }


def dumps_needs_json(spec: Spec) -> str:
    return json.dumps(to_needs_json(spec), ensure_ascii=False, indent=2) + "\n"
