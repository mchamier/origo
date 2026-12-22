---
name: origo-design
description: Use when an approved component needs design units, or when a story adds behaviour that an approved component's units must cover.
---
# Draft the design units of one approved component

## Goal

The design units (`design`) of one approved component, drafted as `proposed_by_ai` in `docs/design/<ARCH id>.yaml`, so that `origo-implement` can turn each approved unit into tested, marked code.

## Completion

- Every part of the behaviour the component carries for the input requirements falls to exactly one unit, with its failure cases, except a part that waits on an open question (Workflow step 5).
- Every choice the units rest on comes from an approved requirement, the component, the code or a resolved question; each answer Marcin gave is a resolved question whose `affects` names the component and the units it binds.
- `uv run origo validate [SPEC_DIR]` reports 0 errors.
- The report: a change table (ID, change, status, source); the modules each unit covers, when code exists; the requirements left out and why; the approved units that returned to `proposed_by_ai`; the parts that wait on open questions; the decisions that add behaviour no requirement states; the hand-over: `origo-review` (a new unit is tier 2), then `/origo-approve`.

## Stop / Ask

Stop and write nothing when:

- the input ID is no component: no object, or one that is not an `arch`. Name `origo-architect` first.
- the component is not `approved`: offer `/origo-approve` for it.
- a requirement to cover is not in the component's `satisfies`: the component must take it on first, through `origo-architect`.

Otherwise:

- A requirement in `satisfies` that is not `approved` is left out unless Marcin asks to include it while it is pending, and the report lists it.
- Ask only what the requirements, the component, the code and the recorded questions leave open: the conventions the units share, such as the shape of the data that passes between them and how they report errors. One question at a time, each with two or three options, their trade-offs and a recommendation. The operations each unit offers follow from the requirements: they are proposed, and `origo-review` checks them.
- Ask before renaming or removing a unit: markers in the code may name it.

## Inspect

Read each once:

1. `uv run origo show <ARCH> [SPEC_DIR]` and `uv run origo tree <ARCH> [SPEC_DIR]`: its `satisfies`, `location` and `uses`, its existing units, the requirements and stories above it.
2. `uv run origo context <story> [SPEC_DIR]` for each story its input requirements serve: the requirements' acceptance and failure cases, the components they use.
3. `uv run origo architecture [SPEC_DIR]`: the components that use this one call its interface; those it uses offer theirs.
4. `uv run origo list --type open_question [SPEC_DIR]`: every recorded question. A resolved one is a decision to use, not to ask again; `origo context` lists only the questions whose `affects` names a listed item.
5. When the paths in `location` exist: the code there (`git ls-files <path>`), its modules, their functions, the errors they raise and their imports.

## Workflow

1. Input: one `ARCH` ID, and optionally the requirements to cover now; else every approved requirement in its `satisfies`. Check Stop / Ask.
2. For each requirement, find the part of its behaviour this component carries: the component's description says which; another component whose `satisfies` names it (in `origo context`, Inspect 2) carries the rest.
3. Cut the component into units. A unit is a cohesive piece an agent implements in one task: a module or a few related functions, never one function. Where code exists, each module under `location` is a unit, a module with no behaviour of its own (an `__init__.py`, a table of names) joins the unit it serves, and new behaviour goes to the unit whose module it extends; a new unit only for a new responsibility. An existing unit that takes on behaviour grows; an approved one returns to `proposed_by_ai`, and the report says so.
4. List the gaps: each choice the units need that no requirement, code or resolved question settles. What the code does settles the choice: its functions, their arguments, results and errors are facts, not questions.
5. Ask the gaps (Stop / Ask). Record each answer through `origo-decide` as `origo-architect` does: a resolved question in `spec/questions.yaml`, one decision per question, `source: "Marcin, <date>, <context>"` naming as AI proposal the parts the AI wrote; "take your recommendation" is Marcin's decision, and the source says he accepted it. `affects` names the component; a unit joins it in step 7, once written (a missing target gives `link-target`). A gap Marcin leaves undecided becomes an `open` question, and the units that rest on it wait for its answer. A decision that adds observable behaviour no requirement states (a refusal, a limit) is reported for that requirement, which changes through `origo-spec`.
6. Write each new unit through `origo-spec` into `docs/design/<ARCH id>.yaml`, a YAML list, with ID, title and description per `origo-name`:
   - `id: DESIGN_<responsibility>`, `type: design`, `status: proposed_by_ai`, `part_of: <ARCH id>`, one ID, never a list; `source` only for Marcin's words.
   - `title`: its responsibility.
   - `description`: what it owns; its interface: what other units and components call, with arguments, results and errors; and the behaviour its code must have. It may name in prose the requirements it serves; it links to none and names no path, as the code points to it through markers.
   - `failure_cases`: on every unit, the inputs and states it refuses and how it reports them.
   - `acceptance`: given, when, then, where the unit has observable behaviour of its own, which its tests check.
7. Add each unit's ID to the `affects` of the questions that bind it.
8. `uv run origo validate [SPEC_DIR]` by hand, also where the edit hook ran; fix every error.
9. Report (Completion).

## Do not

- Change the component: its `satisfies`, `description`, `location` and `uses` belong to `origo-architect`.
- Write code or markers.
- Set `approved`, or leave a changed unit `approved`.
- Give a unit `satisfies`, `location`, `implemented_by` or `criticality`: each is a `schema` error.
- Write a unit that is one function, or split one responsibility over two units.
- Choose a data shape or an error policy that no code, requirement or decision settles, or resolve a question nobody answered: it stays `open`.

Spec links: STORY_RECORD_DESIGN, OQ_RECORD_DESIGN_EDGE_CASES
