---
name: origo-decide
description: Use when a design question comes up, when Marcin makes or changes a decision about origo, or when an answer is unknown and must be recorded.
---
# Record questions and decisions

## Goal

Keep every open question and every decision as an `open_question` object, so nothing lives only in chat.

## Completion

- The question exists in the spec, `open` or `resolved`, and the commit references it and what it affects.

## Stop / Ask

- When nobody has decided yet, record the question as `open` and stop there; never resolve it on your own authority. Only Marcin's explicit decision resolves a question.

## Inspect

- `spec/questions.yaml` and the `open_question` objects in `spec/stories/`
- The objects the question would affect

## Workflow

1. Search the existing questions first. Record one decision per question, its ID and texts per `origo-name`, named after what it decides. A point that belongs to an existing question extends it and keeps its ID: an open one in place; a resolved one through a new resolution when the point adds to what was decided, or through step 4 when it replaces it.
2. For an unknown or undecided question, add a `status: open` question. Its title is the question. The description holds the context plus your recommendation, if any. `affects` lists the objects it blocks.
3. When Marcin decides, set `resolved` with `resolution`, `alternatives`, `rationale`, `affects` and `source: "Marcin, <YYYY-MM-DD>, <context>"`. Only Marcin's explicit decision resolves a question. Then apply the consequences to the objects it affects through `origo-spec`.
4. When a decision changes, move the old resolution into `alternatives` as "<old resolution>, because <old rationale> (decided <who>, <date>, <context>; superseded <date>)". Then apply the consequences through `origo-spec`.
5. Commit per `origo-commit`, with `Refs:` set to the question ID and the affected IDs.

## Do not

- Resolve a question from your own recommendation.
- Delete a resolved question; supersede it.
- Rename a resolved question. It keeps its ID.
- Bundle unrelated decisions into one question, under a shared topic or named after the review or gate that settled them.

Spec links: REQ_QUESTION_LIFECYCLE, STORY_UNKNOWN_BECOMES_QUESTION
