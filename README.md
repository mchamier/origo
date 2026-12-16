# origo

origo is an AI spec framework: a non-technical author describes an app in conversation, and origo turns that conversation into a Markdown vision plus typed, linked, validated YAML stories and requirements. The spec compiles to Sphinx-Needs documentation. It also feeds coding agents story by story, with traceability and drift detection.

- Original vision (Polish, historical source): [origo_goal.md](origo_goal.md)
- origo's own spec: [spec/](spec/), with the vision in [spec/vision.md](spec/vision.md) and the stories in [spec/stories/](spec/stories/)
- Working conventions for contributors and AI agents: [CLAUDE.md](CLAUDE.md)

## Setup

- `uv sync`: install origo with its dev and docs groups.
- `git config core.hooksPath .githooks`: enable the commit hooks, which run `make check` before every commit and require `Refs:` lines when `spec/`, `src/` or `tests/` change.

## Commands

origo is a uv project. `SPEC_DIR` defaults to `spec/`. Every command that takes it also reads `docs/design/` under its parent: `architecture.yaml` (components) and `<ARCH id>.yaml` (design units).

- `uv run origo validate [--format text|json] [SPEC_DIR]`: check a spec directory and report its findings.
- `uv run origo show ID [SPEC_DIR]`, `uv run origo tree ID [SPEC_DIR]`: print one object, or the tree around it.
- `uv run origo context STORY_ID [SPEC_DIR]`: print the slice of the spec a story needs.
- `uv run origo list [--type T] [--status S] [--affects ID] [SPEC_DIR]`: list objects by type, status and affected ID.
- `uv run origo compile [SPEC_DIR] [-o OUT_DIR]`: write the spec as a Sphinx-Needs project.

## Make targets

- `make check`: lint, type check, tests and `origo validate` on `spec/`; it must pass before every commit.
- `make docs`: compile the spec into `build/docs` and build the site into `build/html`; open `build/html/index.html`.
- `make fmt`: format and auto-fix lint findings.
- `make lint`, `make typecheck`, `make test`, `make validate`: the individual gates.
