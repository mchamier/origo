# origo

## What

origo is an AI spec framework. A non-technical author describes an app in conversation; origo turns it into a Markdown vision plus typed, linked, validated YAML stories and requirements that compile to Sphinx-Needs and feed coding agents per story, with traceability and drift detection. origo is developed with origo: its own requirements, decisions and open questions live in its spec format.

## Where

- `spec/`: origo's own spec, the source of truth for what origo must do.
- `spec/vision.md`: the vision, a Markdown document whose sections carry `<!-- origo … -->` YAML blocks; stories live in `spec/stories/`.
- `origo_goal.md`: original vision (Polish), historical source cited by `source` fields.
- `src/origo/`: the Python package (uv project, src layout).
- `tests/`: pytest tests.
- `tools/`: scripts for the git hooks and contributors: the `Refs:` check, squash `Refs:` and token reports.
- `experiments/`: throwaway spike material, such as `interview-spike-01`; only the skills a spike yields are kept.
- `docs/design/`: where origo reads a project's components and design units, `architecture.yaml` and `<ARCH id>.yaml`, with its spec (the parent of SPEC_DIR); origo's own spec has none yet.
- `build/`: output of `make docs`, the generated Sphinx-Needs project and site (git-ignored).
- `.superpowers/reviews/`: review records that `origo-approve` checks (git-ignored)
- `docs/plans/`: plans and plan-time design notes, local and ignored by git (OQ_PLANS_LOCATION); brainstorming designs go here too, not to `docs/superpowers/specs/`. A plan is an index `<date>-<topic>-plan.md` with one brief per task in `<date>-<topic>/task-<n>.md`, and changes are appended as amendments (OQ_PLAN_SHAPE). Plans reference spec IDs and are never the source of truth. `make check` still checks the local files' size and model lines. Before checking out a commit older than the one that untracked them, back up `docs/plans/`: git would overwrite and then delete them.

## Commands

- `uv run origo validate [--format text|json] [SPEC_DIR]`: check a spec directory and print its findings. It also reads the `origo: implements` and `origo: verifies` markers in the files git lists under the project root and checks their IDs (`origo: implements DESIGN_…`, `origo: verifies REQ_…`).
- `uv run origo show ID [SPEC_DIR]`, `uv run origo tree ID [SPEC_DIR]`, `uv run origo context STORY_EXAMPLE [SPEC_DIR]`, `uv run origo architecture [SPEC_DIR]`, `uv run origo list [--type T] [--status S] [--affects ID] [SPEC_DIR]`: print one object, the tree around it, a story's slice (its components and the components they use included), the overview of the components with their `uses` both ways and the questions that bind them, or a filtered list instead of reading whole spec files. `show` and `context` add `implemented_in` and `verified_in`, the `path:line` locations that markers link to, and `tree` prints them under their objects.
- `make check`: lint, type check, tests and `origo validate` on `spec/`; must pass before every commit.
- `make docs`: `origo compile [SPEC_DIR] [-o OUT_DIR]` writes the spec as a Sphinx-Needs project (with an Architecture page when the spec has a component) into `build/docs`, then `sphinx-build -W` builds the site into `build/html`; open `build/html/index.html`.
- `make fmt`: format and auto-fix lint findings.
- `make lint`, `make typecheck`, `make test`, `make validate`: the individual gates.
- `uv run python tools/token_report.py`: token use of the newest session, per main thread and subagent; `--session ID`, `--top N`.
- `uv run python tools/squash_refs.py <base> <branch>`: the `Refs:` lines for a squash commit, run on `<branch>`; IDs the commit-msg check would refuse are left out and named on stderr.

## Models and effort

| Task | Model | Effort |
|---|---|---|
| Mechanical step: set statuses, copy sections, render a view | a script, no agent | none |
| Repository search or listing | Haiku (Explore) | none |
| Implementing an exact brief whose text or code is given; a single reviewer, a re-review, a preflight scan or a builder check | Sonnet | medium (Sonnet's default) |
| A multi-file change that needs judgment, or debugging | Sonnet, or Opus after two failed fix rounds | high |
| Design, writing a spec or a plan, the three personas of `origo-review`, the final branch review | Opus | xhigh |

- `.claude/settings.json` makes `high` the default effort for Opus in this project.
- Opus defaults to `high` through `.claude/settings.json`, Sonnet runs at its default `medium`; measured 2026-12-08.
- Marcin raises a session to `/effort xhigh` for brainstorming and design, and sets `/effort high` again when that work is done.
- Every dispatch names `model` explicitly. Pass `effort: "xhigh"` where the table says so, and omit `effort` otherwise.
- A plan's index ends each task line with `model: <M>, effort: <E>`, and each brief starts with `Model:` and `Effort:` lines. The SessionStart hook prints the next task line, so Marcin sees which model to start the main session on. `tests/test_ai_tooling.py` checks this for plans from 2026-12-08 on.

## Sessions

One session covers one plan task or one approval gate, then `/clear`. The SDD ledger and the SessionStart hook carry the state.

## Ground rules

1. `spec/` is the source of truth for what origo must do. `origo_goal.md` is the historical source that `source` fields cite. Plans live in `docs/plans/`, outside git, reference spec IDs, and are never the source of truth.
2. Spec before code. Use `origo-spec` and `origo-decide`. Objects written by Claude are `proposed_by_ai`. Only Marcin approves, via `/origo-approve`, after an `origo-review` at the tier the change needs. Work flows vision → stories → requirements → components → design units → code; `origo-architect` and `origo-design` draft the two design layers.
3. Code that implements an approved design unit carries `origo: implements DESIGN_…`, and tests carry `verifies` at their level (`@pytest.mark.verifies` in Python): the design unit for a unit test, the component across components, the requirement or story for acceptance. New code gets no `implemented_by`; the existing values stay (`origo-implement`, OQ_CODE_THROUGH_DESIGN, OQ_RETIRE_IMPLEMENTED_BY).
4. Decisions are `open_question` objects with `resolution`, `alternatives`, `rationale` and `affects`, one decision per question.
5. Commits follow Conventional Commits, in English, one Kind per branch commit, and their body explains why the change was made (`origo-commit`). A commit that touches spec, docs/design, src or tests ends with `Refs: <IDs>` (enforced by `.githooks/commit-msg`). Commits carry no co-author trailer. Every change reaches `main` as one squash commit of a `story/`, `ai/`, `spec/` or `docs/` branch, typed by the branch's main effect (`origo-merge`, OQ_MERGE_POLICY).
6. `make check` passes before every commit, and green is claimed only together with the command output.
7. Write the failing test first. Keep functions to about 40 lines or less, at most 4 local helpers, and nesting depth of at most 2.
8. origo uses no proprietary third-party IP. The claude-orchestrator architecture is Marcin's own. The repo has a GitHub remote; only `main` goes there, and Marcin pushes it himself. `git push` and `gh` stay denied in `.claude/settings.json`; `archive/` tags stay local.
9. Everything in the repo is in English. Names and texts state what a thing requires, does or decides, not the plan, branch, task or review they came from (`origo-name`, OQ_NAMING).
10. When a command, layout, convention, skill, agent or hook changes, update CLAUDE.md, `README.md` and the affected skills in the same commit; `origo-merge` checks them again before the squash. `tests/test_ai_tooling.py` guards the index.

## Skills

Project skills live in `.claude/skills/`. Each skill does one job, and skills work together by naming each other, as `origo-approve` hands edits to `origo-spec`. Generic process comes from superpowers (`superpowers:brainstorming`, `superpowers:writing-plans`, `superpowers:subagent-driven-development`, `superpowers:executing-plans`, `superpowers:test-driven-development`, `superpowers:verification-before-completion`, `superpowers:requesting-code-review`); the origo skills add only origo conventions.

| Skill | Use when |
|---|---|
| `origo-spec` | Adding, changing, renaming or removing spec objects |
| `origo-decide` | Recording an open question or one of Marcin's decisions |
| `origo-architect` | Drafting the components of approved requirements and the cross-cutting decisions that bind them |
| `origo-design` | Drafting the design units of one approved component |
| `origo-name` | Choosing an ID, a title or a name, or writing a description, so it states what the thing requires, does or decides |
| `origo-approve` | Marcin reviews and approves `proposed_by_ai` objects (user-only: `/origo-approve`) |
| `origo-review` | Before asking Marcin to approve: reviews proposed objects by risk (three personas for new stories, requirements and outcomes), read-only |
| `origo-interview` | Interviewing a non-technical author and writing an example spec (user-only: `/origo-interview`) |
| `origo-implement` | Implementing an approved design unit with tests and markers |
| `origo-trace` | Showing parents, children, code, tests, commits and questions for an ID |
| `origo-commit` | Creating a commit or writing a commit message |
| `origo-merge` | Squash-merging a finished story or topic branch into main |

## Agents

| Agent | Use when |
|---|---|
| `spec-reviewer` | After spec changes and before `/origo-approve`: read-only semantic review; `origo-review` runs it once per persona or as the single reviewer |
| `trace-auditor` | After implementing requirements or before closing a milestone: read-only audit of the code and tests behind each requirement or design unit |

## Hooks

| Hook | What it does |
|---|---|
| `.claude/hooks/session_context.py` | SessionStart: prints every active plan and its next step (done and superseded plans are skipped), objects in `spec/` and `docs/design/` and `spec/vision.md` sections awaiting approval, open questions |
| `.claude/hooks/validate_spec.py` | PreToolUse, PostToolUse and PostToolUseFailure: after every agent change under `spec/` or `docs/design/`, by a file tool or a shell command, runs `origo validate`, sends all findings back when one is an error, and says when validation did not complete |
| `.githooks/commit-msg` | Requires `Refs:` lines naming existing or removed IDs when spec, docs/design, src or tests are staged |
| `.githooks/pre-commit` | Runs `make check` before every commit |

The git hooks run only in a clone that has run `git config core.hooksPath .githooks` (README, Setup).

## Keep this file true

Convention 10 applies to this file: when a command, layout, convention, skill, agent or hook changes, update it in the same commit. `tests/test_ai_tooling.py` guards the index.
