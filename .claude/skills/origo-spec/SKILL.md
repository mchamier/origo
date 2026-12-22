---
name: origo-spec
description: Use when adding, changing, renaming or removing objects in origo's spec/, including writing a new requirement before code.
---
# Change origo's spec

## Goal

Make every spec change follow origo's conventions, so that the validator and the author can trust it.

## Completion

- The change is in the right file, passes validation and carries provenance.
- A change table was shown and Marcin was pointed to `/origo-approve`.

## Stop / Ask

- Stop when the content has no basis you can name. Ask Marcin, or record an open question with `origo-decide`.
- Ask before renaming an ID that other objects link to.

## Inspect

- `spec/CLAUDE.md` (placement, IDs, vision grammar, attributes, link table)
- The existing sections of `spec/vision.md`, the objects around the change, and `spec/questions.yaml`
- For components, `uv run origo architecture`

## Workflow

1. Find the home file from the placement table. A new story means a new `stories/<story id>.yaml`; its requirements, tests and questions go in the same file. Vision sections live in `vision.md`. A component (`arch`) goes in `docs/design/architecture.yaml` and a design unit in `docs/design/<ARCH id>.yaml`, under the project root. A component may name `location` (paths) and `uses` (`ARCH` IDs). The content of components and design units comes from `origo-architect` and `origo-design`; this skill places, names and validates it.
2. Pick the ID with `origo-name`: the type's prefix plus a name for what the object requires, does or decides. Check it is unique with `grep -rn "id: <ID>" spec docs/design`.
3. Fill in the fields:
   - title, per `origo-name`
   - description, per `origo-name`; for a req, one testable statement
   - links per the link table; write `vision` as a flow list, `[A, B]`
   - acceptance: at least one Given/When/Then for stories and reqs
   - failure cases wherever errors are possible
   - section: `kind` per `spec/CLAUDE.md`; an `outcome` states the outcome, who it serves, its boundaries and measurable success measures
   - story: actor, want, so_that and significance; a story cites only `outcome` sections, and when none fits, propose the section first, as `proposed_by_ai`
   - requirements sit under stories, through `parent`
   - leave a field out rather than invent it
   - a renamed object's description ends with "Formerly <old ID>.", and the commit lists the old ID in `Refs:`
4. Provenance:
   - Set `source` only when the content comes from a quote, from `origo_goal.md §N`, or from `Marcin, <date>, <context>`.
   - Set `proposed_by_ai` on every object you write except `open_question`, whose status is `open` or `resolved`.
   - When you add fields to an object whose `source` is the author's, name them in `source`, e.g. `"<quote>; want and so_that: AI proposal"`. Never present an AI-written `so_that` as the author's words; a missing one stays a gap.
   - A change of meaning to an approved object or section resets it to `proposed_by_ai`. A typo fix keeps the status and is reported.
5. Validate. The validation hook runs `origo validate` after every change under `spec/` or `docs/design/`, by a file tool or a shell command, and sends the findings back when one is an error; `uv run origo validate spec` checks by hand.
6. If the change adds or changes a requirement, a story or a vision section, or touches an approved object, dispatch `spec-reviewer` and fix its blockers.
7. Show a change table (ID, change, status, source) and point to `/origo-approve`.

## Do not

- Invent sources.
- Edit `implemented_by`: new code gets none (OQ_RETIRE_IMPLEMENTED_BY), and `origo-implement` keeps the existing paths true when code moves.
- Set `approved`.

Spec links: REQ_SPEC_LAYOUT, REQ_PROVENANCE
