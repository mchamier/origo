---
name: origo-implement
description: Use when implementing or changing origo code for an approved requirement, or when executing a plan task that touches src/ or tests/.
---
# Implement one approved requirement

## Goal

Turn one approved requirement into tested code that is linked back to the spec.

## Completion

- Every acceptance criterion and failure case has a passing test marked `verifies`.
- The requirement's `implemented_by` names the code, in the same commit.
- `make check` output was pasted and the commit carries `Refs:`.

## Stop / Ask

- Stop when the requirement is not `approved`; offer `/origo-approve`.
- Stop when the requirement is ambiguous; use `origo-decide`.

## Inspect

- The requirement, its parents and its open questions (`origo-trace`)
- The story it sits under and `spec/vision.md`. A coding agent works from one story, that is the vision plus the story file; this skill still implements one requirement of that story at a time.
- `src/origo/CLAUDE.md` and `tests/CLAUDE.md`

## Workflow

1. Run `origo-trace` on the requirement.
2. Follow superpowers:test-driven-development. Write one failing test per acceptance criterion and per failure case, each marked `verifies`, and see each one fail.
3. Write the minimal code per `src/origo/CLAUDE.md`, and name modules, functions, tests, fixtures, rule names, finding messages and commands per `origo-name`.
4. Add the code path to the requirement's `implemented_by`, in the same commit.
5. Run `make check` (superpowers:verification-before-completion) and paste the output.
6. Commit per `origo-commit`, with `Refs:`.
7. Dispatch the `trace-auditor` agent with two or more requirements, or at a milestone close.

## Do not

- Implement a requirement that is not `approved`.
- Add behaviour beyond the requirement's statement.
- Set `approved`; only Marcin does, via `/origo-approve`.
- Change a requirement's meaning; that goes through `origo-spec`.

Spec links: REQ_RULE_IMPLEMENTED_BY_EXISTS
