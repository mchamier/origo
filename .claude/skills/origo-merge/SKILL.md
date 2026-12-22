---
name: origo-merge
description: Use when a story or topic branch is finished and goes into main, or when Marcin asks to merge a branch.
---
# Squash a finished branch into main

## Goal

`main` reads as the functionality as it was added: one squash commit per branch (OQ_MERGE_POLICY). The branch's working commits stay under an `archive/` tag.

## Completion

- `main` holds one new commit with the shape of origo-commit "Squash commit", and the pre-commit hook's `make check` output was pasted.
- CLAUDE.md files, `README.md` and the skills describe the branch's commands, layout and conventions as they are after the squash.
- The branch is tagged `archive/<branch>` and deleted. `git log -1 --stat` was checked.

## Stop / Ask

- Merge only when Marcin asks.
- Stop when the working tree is not clean, when `make check` fails, or when the final branch review is missing or has open findings.
- When `tools/squash_refs.py` prints nothing and the squash touches `spec/`, `docs/design/`, `src/` or `tests/`, ask Marcin for the IDs.

## Workflow

1. Run `git status` and confirm a clean tree.
2. On the branch, run `git merge-base --is-ancestor main <branch> || git merge main`.
3. Docs check: read `git diff --stat main...<branch>` and the commit subjects of `git log main..<branch>`. For every command, Make target, CLI option, layout, convention, skill, agent or hook the branch adds or changes, check that all CLAUDE.md files, `README.md` and the skills that mention it describe it as it now is. Fix the gaps on the branch in their own commit, `docs:` for `README.md` and `chore(ai):` for AI files (convention 10).
4. Run `make check`.
5. On the branch, run `uv run python tools/squash_refs.py main <branch>` and keep its stdout. It keeps only the IDs that the commit-msg check accepts on the squash and names the others on stderr: IDs the branch created and removed, and IDs of retired prefixes (OQ_MERGE_POLICY).
6. Run `git switch main && git merge --squash <branch>`.
7. Write the message per origo-commit "Squash commit", ending with the lines from step 5. Commit with `git commit -F -`; the pre-commit hook runs `make check` on the squashed result. Paste its output.
8. Run `git tag archive/<branch> <branch>`, then `git branch -D <branch>`. `-D` is needed because a squash leaves the branch unmerged in git's eyes.
9. Run `git log -1 --stat`.

Pushing `main` is Marcin's step.

## Do not

- Push, or push tags.
- Rebase or squash on the branch itself.
- Delete a branch without its archive tag.

Spec links: STORY_SEE_CODE_AND_TESTS
