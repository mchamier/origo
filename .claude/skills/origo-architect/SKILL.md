---
name: origo-architect
description: Use when approved requirements need components, or when a story adds requirements that existing components must take on.
---
# Draft the components of approved requirements

## Goal

The components (`arch`) of approved requirements, drafted as `proposed_by_ai` in `docs/design/architecture.yaml`, with the cross-cutting decisions that bind them recorded as resolved questions (OQ_SOURCE_STRUCTURE), so that `origo-design` can cut each approved component into design units.

## Completion

- Every approved input requirement is in the `satisfies` of a component, except one whose components wait on an open question (Workflow step 4).
- Every choice the components rest on comes from an approved requirement, the code or a resolved question; each answer Marcin gave is a resolved question whose `affects` names the components it binds.
- `uv run origo validate [SPEC_DIR]` reports 0 errors.
- The report: a change table (ID, change, status, source); the requirements left out and why; the approved components that returned to `proposed_by_ai`; the requirements and components that wait on open questions; the decisions that add behaviour no requirement states; the hand-over: `origo-review` (a new component is tier 2), then `/origo-approve`.

## Stop / Ask

- Stop when an input ID does not exist, or no input requirement is `approved` and Marcin has not asked to include a pending one; offer `/origo-approve` for the pending ones.
- A requirement that is not `approved` is left out unless Marcin asks to include it while it is pending, and the report lists it.
- Ask only what the approved requirements, the code and the recorded questions leave open: one question at a time, each with two or three options, their trade-offs and a recommendation.
- In a project without code, the stack, the component split, the layering and the error policy are asked, never chosen. The stack comes first, as the others depend on it: its interface, language and storage, one question each.
- Ask before renaming or removing a component: design units and markers may name it.

## Inspect

Read each once:

1. `uv run origo context <story> [SPEC_DIR]`, or `uv run origo show <REQ> [SPEC_DIR]` for each requirement named.
2. `uv run origo architecture [SPEC_DIR]`: the components, their `uses` both ways, the questions that bind them.
3. `uv run origo list --type open_question [SPEC_DIR]`: every recorded question. A resolved one is a decision to use, not to ask again; `origo context` lists only the questions whose `affects` names a listed item.
4. When code exists: the tree under the project root (`git ls-files`), its build files for the stack, and the imports between its modules, as hints for `location` and `uses`. No rule checks `uses` against imports.

## Workflow

1. Input: a story ID or requirement IDs. Take the approved requirements; list the others as left out.
2. Allocate each requirement to every component that carries a part of its behaviour, an existing one before a new one (its `satisfies` grows). A component that carries a part of no requirement is no component: fold it into the one that uses it.
3. List the gaps: each choice the components need that no approved requirement, code or resolved question settles. Where code exists, what it does settles the choice: its stack, its modules and their imports are facts, not questions.
4. Ask the gaps (Stop / Ask). Record each answer through `origo-decide` as a resolved question in `spec/questions.yaml`, one decision per question: `source: "Marcin, <date>, <context>"`, naming as AI proposal the parts the AI wrote, such as the rationale; "take your recommendation" is Marcin's decision, and the source says he accepted it. `affects` names the requirements it binds; a component joins it in step 7, once written (a missing target gives `link-target`). A gap Marcin leaves undecided becomes an `open` question through `origo-decide`, and the components that rest on it wait for its answer. A decision that adds observable behaviour no requirement states (a refusal, a limit) is reported for that requirement, which changes through `origo-spec`.
5. Write each new component through `origo-spec`, with ID, title and description per `origo-name`:
   - `id: ARCH_<responsibility>`, `type: arch`, `status: proposed_by_ai`; `source` only for Marcin's words.
   - `title`: its responsibility.
   - `satisfies`: its requirements from step 2.
   - `description`: what it owns and its interface (what others call, what it gives back, how it reports errors), in prose.
   - `location`: the paths where its code lives or will live; a path may not exist yet; no path in two components.
   - `uses`: the components it depends on.

   A component is one responsibility with its own interface: a package or a few modules, or one module in a small project; never one function or class. No responsibility is owned by two components.
6. An existing component that takes on a requirement: its `satisfies` grows, and no second component is written. An approved one returns to `proposed_by_ai`, and the report says so.
7. Add each component's ID to the `affects` of the questions that bind it.
8. `uv run origo validate [SPEC_DIR]` by hand, also where the edit hook ran; fix every error.
9. Report (Completion).

## Do not

- Write design units (`origo-design`), code or markers.
- Set `approved`, or leave a changed component `approved`.
- Choose a stack, a split, a layering or an error policy that Marcin has not decided, or resolve a question nobody answered: it stays `open`.
- Write a second component for a responsibility an existing one owns.

Spec links: STORY_RECORD_DESIGN, STORY_SOURCE_STRUCTURE
