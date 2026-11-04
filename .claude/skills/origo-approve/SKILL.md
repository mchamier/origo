---
name: origo-approve
description: Use when Marcin asks to review or approve proposed spec objects.
disable-model-invocation: true
---
# Approve proposed spec objects

## Goal

Give Marcin a readable approval gate for objects with status `proposed_by_ai`. Only his explicit choice makes an object `approved`; you write exactly that choice.

## Completion

- Exactly the objects Marcin chose are `approved`, and the commit records it.

## Stop / Ask

- Stop when validation reports errors; fix them with `origo-spec` first.
- Ask Marcin which IDs to approve. Never infer consent.

## Inspect

- The `proposed_by_ai` objects, optionally limited by the argument (an ID or a feature)
- Their sources and the `spec-reviewer` findings, if any

## Workflow

1. Validate. If there are errors, stop and fix them with `origo-spec` first.
2. Collect the `proposed_by_ai` objects, optionally limited by an argument (an ID or a feature).
3. Show them per feature as a readable table: ID, type, title, statement, acceptance, and the source or "AI proposal". No YAML.
4. Ask Marcin with a multi-select of the IDs to approve.
5. Apply exactly what he chose:
   - approved: set `approved`
   - edits: make them through `origo-spec`, then show again
   - rejected: delete, or turn into an open question
6. Commit `docs(spec): approve <n> objects` with `Refs:`.

## Do not

- Approve anything Marcin did not explicitly choose.
- Show raw YAML to the approver.

Spec links: REQ_PROVENANCE, STORY_DESCRIBE_APP
