"""Fixtures shared by the tests."""

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from support.specs import DEFAULT_PROJECT


@pytest.fixture
def make_spec(tmp_path: Path) -> Callable[..., Path]:
    """Write a spec directory under tmp_path and return its path."""

    def make(files: dict[str, str], project: str | None = DEFAULT_PROJECT) -> Path:
        spec_dir = tmp_path / "project" / "spec"
        shutil.rmtree(spec_dir.parent, ignore_errors=True)  # a test may build several specs
        spec_dir.mkdir(parents=True)
        named = dict(files)
        if project is not None:
            named["project.yaml"] = project
        for name, text in named.items():
            path = spec_dir / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))
        return spec_dir

    return make
