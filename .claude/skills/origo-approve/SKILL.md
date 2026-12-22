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
- Stop when an object in scope has no review record under `.superpowers/reviews/` that covers it now, at the object's tier (see the Review record step of `origo-review`); run `origo-review` first.
- Ask Marcin which IDs to approve. Never infer consent.

## Inspect

- The `proposed_by_ai` sections and objects of `spec/` and `docs/design/`, optionally limited by the argument (an ID, a section ID or a story)
- Their sources and the open findings of their `origo-review`

## Workflow

1. Validate with `uv run origo validate spec`; the validation hook also checks every agent change under `spec/` or `docs/design/`. If there are errors, stop and fix them with `origo-spec` first.
2. Collect the `proposed_by_ai` sections of `spec/vision.md` and objects, optionally limited by an argument (an ID, a section ID or a story ID). Add the `proposed_by_ai` objects of `docs/design/architecture.yaml` and the design files. Collect in this order: vision sections, stories, the rest of `spec/`, then components, then design units. A design unit whose component is still `proposed_by_ai` is shown after that component; approving the unit alone is Marcin's choice, never inferred.
3. Check that every collected object has a review record that covers it now, at the object's tier (see the Review record step of `origo-review`; a record still at `pending` is missing; for tier 3, the record that the checks passed). Otherwise run `origo-review` now, have the AI-written text fixed through `origo-spec`, and bring Marcin the decisions it lists before you show the objects.
4. Show the sections first, then the stories, then the rest of `spec/`, then the components, then the design units, each with its open review findings and the decisions that need Marcin marked:
   - sections table: ID, heading, kind, status, source or "AI proposal", and the text (or the diff, for a changed section)
   - stories table: ID, title, actor, significance, want, so_that, vision, the acceptance (Given/When/Then), the failure cases, and the source or "AI proposal". Mark a missing `want`, `so_that`, `actor` or `significance` as a gap. A gap does not block approval; it is shown so that Marcin decides with it in view.
   - the rest of `spec/` as a readable table: ID, type, title, statement, acceptance, and the source or "AI proposal". No YAML.
   - components table: ID, title, `satisfies`, `location`, `uses`, description, and the source or "AI proposal"
   - design units table: ID, title, `part_of`, description, failure cases, acceptance, and the source or "AI proposal"
5. Ask Marcin which IDs to approve, in batches the question tool can show (at most 4 options per question and 4 questions per call), or accept his typed answer, such as "all sections except VISION_THING_EXAMPLE". An ID he does not choose stays `proposed_by_ai`; only an explicit rejection rejects it.
6. Apply exactly what he chose:
   - approved: set `approved`
   - edits: make them through `origo-spec`, then show again
   - rejected: delete, or turn into an open question. A section that is kept is recorded with `origo-decide` as an open question whose `affects` names the section and the stories that cite it.
   - a story that cites a rejected section moves to an `outcome` section that Marcin chooses. The re-link is an edit through `origo-spec` and is shown again; an approved story that is re-linked returns to `proposed_by_ai`. When no other outcome fits, keep the section as `proposed_by_ai` until the open question is resolved. Never leave a story with an empty or dangling `vision`.
   - a rejected object with child requirements or tests: re-parent its children or reject them with it. Never leave a dangling `parent` or `verifies` link.
   - a rejected component with design units: reject its units with it, or move them to another component through `origo-spec`; drop it from other components' `uses`; its `<ARCH id>.yaml` goes when its last unit goes. Never leave a dangling `part_of` or `uses`.
   - at later gates, show a kept rejected section next to its open question.
7. Commit `docs(spec): approve <n> objects` with `Refs:`, per `origo-commit`.

## Do not

- Approve anything Marcin did not explicitly choose.
- Show raw YAML to the approver.

Spec links: REQ_PROVENANCE, STORY_DESCRIBE_APP, STORY_APPROVE_PROPOSALS, STORY_REVIEW_PROPOSALS
