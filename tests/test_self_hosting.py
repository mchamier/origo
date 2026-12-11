"""origo's own spec passes origo's own checks."""

import pytest
from support.specs import REPO

from origo.findings import Severity
from origo.model import MODEL_BY_TYPE, ObjectType
from origo.validate import run_validation


@pytest.mark.verifies("REQ_VALIDATE_CLI", "STORY_STORE_TYPED_SPEC")
def test_own_spec_has_no_errors():
    spec, findings = run_validation(REPO / "spec")
    assert [f for f in findings if f.severity is Severity.ERROR] == []
    assert spec.objects
    assert all(isinstance(o.obj, MODEL_BY_TYPE[ObjectType(o.obj.type)]) for o in spec.objects)
