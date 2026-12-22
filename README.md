# origo

origo is an AI spec framework: a non-technical author describes an app in conversation, and origo turns that conversation into a Markdown vision plus typed, linked, validated YAML stories and requirements. The spec compiles to Sphinx-Needs documentation. It also feeds coding agents story by story, with traceability and drift detection.

- Original vision (Polish, historical source): [origo_goal.md](origo_goal.md)
- origo's own spec: [spec/](spec/), with the vision in [spec/vision.md](spec/vision.md) and the stories in [spec/stories/](spec/stories/)
- Working conventions for contributors and AI agents: [CLAUDE.md](CLAUDE.md)

## Setup

- `uv sync`: install origo with its dev and docs groups.
- `git config core.hooksPath .githooks`: enable the commit hooks, which run `make check` before every commit and require `Refs:` lines when `spec/`, `docs/design/`, `src/` or `tests/` change.

## Commands

origo is a uv project. `SPEC_DIR` defaults to `spec/`. Every command that takes it also reads `docs/design/` under its parent: `architecture.yaml` (components) and `<ARCH id>.yaml` (design units).

- `uv run origo validate [--format text|json] [SPEC_DIR]`: check a spec directory and report its findings.
- `uv run origo show ID [SPEC_DIR]`, `uv run origo tree ID [SPEC_DIR]`: print one object, or the tree around it.
- `uv run origo context STORY_ID [SPEC_DIR]`: print the slice of the spec a story needs, the components that its components use included.
- `uv run origo architecture [SPEC_DIR]`: print every component with its `uses` both ways and the questions that bind them.
- `uv run origo list [--type T] [--status S] [--affects ID] [SPEC_DIR]`: list objects by type, status and affected ID.
- `uv run origo compile [SPEC_DIR] [-o OUT_DIR]`: write the spec as a Sphinx-Needs project, with an Architecture page when the spec has a component; a compile that creates its output directory writes a `.gitignore` holding `*` into the topmost directory it creates.

## Markers

Code and tests point to what they implement and verify with a marker in a comment: `origo: implements DESIGN_…` or `origo: verifies REQ_…`.

- `implements` names a design unit. `verifies` names a story, requirement, component or design unit.
- Any comment syntax works (`#`, `//`, `/* … */`, `<!-- … -->`). One marker lists several IDs (`origo: verifies REQ_A_EXAMPLE, REQ_B_EXAMPLE`), and several markers may stand on one line.
- In Python, `@pytest.mark.verifies("REQ_…")` counts as a `verifies` marker.
- IDs ending in `_EXAMPLE` are placeholders and are ignored.
- Every command that loads the spec (`validate`, `show`, `tree`, `context`, `list`, `architecture`, `compile`) reads the markers of the files git lists under the project root, tracked and untracked but not ignored, except `spec/` and `docs/design/`. Outside a git repository it reads none and gives no finding.
- `show` and `context` print `implemented_in` and `verified_in` (`path:line`), `tree` prints the locations under their objects, and the site shows them on the needs.
- Findings: `marker-target` (error: the ID does not exist or has a type the verb does not accept), `code-ahead-of-design` (warning: `implements` of a design unit that is not approved), `code-outside-component` (warning: `implements` in a file outside the `location` of its unit's component) and `marker-scan` (warning: git could not list the files).
- Errors on components: `location-path` (a `location` value is empty, absolute, has a `..` segment, holds a backslash, `::`, a glob character (`*`, `?`) or a NUL byte, leaves the project root, or meets a loop of symbolic links), `location-overlap` (a path lies in two components) and `uses-self` (a component uses itself).

## Make targets

- `make check`: lint, type check, tests and `origo validate` on `spec/`; it must pass before every commit.
- `make docs`: compile the spec into `build/docs` and build the site into `build/html`; open `build/html/index.html`.
- `make fmt`: format and auto-fix lint findings.
- `make lint`, `make typecheck`, `make test`, `make validate`: the individual gates.
