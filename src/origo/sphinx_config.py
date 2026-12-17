"""The Sphinx-Needs configuration, derived from the model (REQ_SPHINX_CONFIG_FROM_MODEL).

Checked at plan time (2026-12-10) against the versions that uv.lock pins: sphinx 9.1.1,
sphinx-needs 9.2.0, ub-project 1.2.0 and ub-needs-exchange 1.1.0, none yanked on PyPI.

- sphinx-needs 9.2.0 does not mark `needs_types`, `needs_links`, `needs_fields` and
  `needs_id_regex` as deprecated; the status enum goes in `needs_fields["status"]["schema"]`.
  The deprecated `needs_extra_options`, `needs_extra_links` and `needs_statuses` are never used.
- A need type whose directive is `role` builds clean under `-W`, so the type keeps that
  directive and the generated pages never write `.. role::`.

This module imports only the model.
"""

from typing import Any

from origo.model import (
    ID_PATTERN,
    ID_PREFIX,
    INCOMING_TITLES,
    LINK_FIELDS,
    MARKER_FIELDS,
    MODEL_BY_TYPE,
    ObjectType,
    QuestionStatus,
    Status,
)

CORE_FIELDS = ("id", "type", "title", "status")
BODY_PARTS = (
    "body",
    "description",
    "acceptance",
    "failure_cases",
    "resolution",
    "alternatives",
    "rationale",
)


def option_types() -> dict[str, str]:
    """Each model attribute that is no core field, link or body part, as `string` or `array`."""
    skipped = {*CORE_FIELDS, *LINK_FIELDS, *BODY_PARTS}
    found: dict[str, str] = {}
    fields = (f for t in ObjectType for f in MODEL_BY_TYPE[t].model_fields.items())
    for name, field in fields:
        if name not in skipped and name not in found:
            found[name] = "array" if field.default_factory is list else "string"
    return found


def _option_schema(kind: str) -> dict[str, Any]:
    if kind == "array":
        return {"schema": {"type": "array", "items": {"type": "string"}}}
    return {"schema": {"type": "string"}}


def needs_config() -> dict[str, Any]:
    """The four Sphinx-Needs settings, as plain values that conf.py can hold as literals."""
    statuses = [*(s.value for s in Status), *(s.value for s in QuestionStatus)]
    fields: dict[str, Any] = {"status": {"schema": {"enum": statuses}}}
    fields.update({name: _option_schema(kind) for name, kind in option_types().items()})
    fields.update({name: _option_schema("array") for name in MARKER_FIELDS.values()})
    return {
        "needs_types": [
            {"directive": t.value, "title": t.value, "prefix": ID_PREFIX[t] + "_"}
            for t in ObjectType
        ],
        "needs_links": {f: {"outgoing": f, "incoming": INCOMING_TITLES[f]} for f in LINK_FIELDS},
        "needs_fields": fields,
        "needs_id_regex": ID_PATTERN,
    }
