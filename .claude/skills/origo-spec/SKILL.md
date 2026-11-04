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

- `spec/CLAUDE.md` (placement, IDs, attributes, link table)
- The existing objects around the change, and `spec/questions.yaml`

## Workflow

1. Find the home file from the placement table. A new feature means a new `features/<feature id>.yaml`.
2. Pick the ID: the type's prefix plus a semantic name. Check it is unique with `grep -rn "id: <ID>" spec`.
3. Fill in the fields:
   - title
   - description; for a req, one testable statement
   - links per the link table
   - acceptance: at least one Given/When/Then for features, stories and reqs
   - failure cases wherever errors are possible
4. Provenance:
   - Set `source` only when the content comes from a quote, from `origo_goal.md §N`, or from `Marcin, <date>, <context>`.
   - Set `proposed_by_ai` on every object you write except `open_question`, whose status is `open` or `resolved`.
   - A change of meaning to an approved object resets it to `proposed_by_ai`. A typo fix keeps the status and is reported.
5. Validate. Until the PostToolUse validation hook exists, that means the commands in `spec/CLAUDE.md`; after that the hook runs on its own.
6. If the change adds a requirement or touches an approved object, dispatch `spec-reviewer` and fix its blockers.
7. Show a change table (ID, change, status, source) and point to `/origo-approve`.

## Do not

- Invent sources.
- Edit `implemented_by`; that belongs to `origo-implement`.
- Set `approved`.

Spec links: FEAT_SPEC_MODEL, REQ_PROVENANCE
