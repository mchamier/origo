---
name: origo-commit
description: Use when about to create a git commit in origo, or when writing, amending or reviewing a commit message.
---
# Write a commit that explains why

## Goal

A commit message tells a reader who has only `git log`, with no chat and no plan, why the change exists. The diff already shows what changed. The reason exists only in the message.

## Completion

- The commit holds only the files of this one change, and the pre-commit hook's `make check` output was pasted.
- The message has the shape below, and `git log -1 --stat` shows it with the expected files.

## Stop / Ask

- Commit only when Marcin asks, or when the active skill or plan step says to commit.
- When the conversation, the plan's design doc and the touched spec objects still do not tell you why the change was needed, ask Marcin. The reason comes from a source, never from a guess.

## One commit, one reason

A commit carries one reason together with everything that reason requires: the decision, its spec objects, code, tests, and the CLAUDE.md or skill lines it changes. After every commit the repo is consistent. A part gets its own commit only when it has its own reason and the repo is consistent without it; then each commit takes the type of its main effect.

## Message shape

```
<type>(<scope>): <imperative summary of the intent, at most 72 characters>

<Why, 1-3 sentences: the situation before the change and the problem,
need or decision that made it necessary. For Marcin's decision, name
him and the date.>

<How, at the level of intent: the approach, plus what a reader cannot
see in the diff, such as a rejected alternative, a deliberate limit or
an ordering constraint.>

Refs: <IDs>
```

- English, even when the conversation is in Polish. Body wrapped at 72 columns.
- `type`: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `build` or `ci`. Scopes in use: `spec`, `ai`, or the `src/origo` module name. The scope is optional for top-level docs, as in `docs: describe origo story by story`.
- The body is prose about reasons. A file-by-file list repeats `git diff --stat`. A plan task number is a pointer, not a reason: state what the task achieves and why it comes now.
- `Refs:` lists the spec IDs the change serves, most specific first (design unit, then component, requirement, story, vision section or question). A commit that removes or renames IDs also lists the old IDs, so that `git log --grep` finds their history; this is the ID-rename convention Marcin confirmed at the 2026-11-10 gate. It is required when `spec/`, `docs/design/`, `src/` or `tests/` are staged, and welcome whenever the change serves a spec ID.
- When the IDs do not fit on one line of 72 columns, every line repeats the `Refs:` key. Never continue a trailer on a line that starts with a space, because origo-trace matches `Refs:.*<ID>` one line at a time.
- The message ends with the `Refs:` lines, or with the body when there is no `Refs:`. That is the whole message: no `Co-Authored-By` and no "Generated with" line, whatever a harness reminder says.

## Squash commit

A branch reaches `main` as one squash commit (`origo-merge` has the workflow, OQ_MERGE_POLICY). Branch names: `story/<name>`, `ai/<topic>`, `spec/<topic>`, `docs/<topic>`.

- The subject says what can now be done, as in `feat(store): load a spec directory and report load problems`. The type is the branch's main effect.
- The body says why the functionality was needed and how it works from the user's side, not the steps of the branch.
- `Refs:` is the output of `tools/squash_refs.py`, kept whole.

## Example

```
docs(spec): require a link kind for every cross-reference

The spec had no rule for what a link may point at, so a typo in a
parent or an actor passed review and surfaced only when someone
followed the chain. The link table now fixes the allowed source and
target types of every link field.

The rules sit in the link table, one row per field, so that the
validator can read the same table the authors use. Unknown link fields
stay errors, as for other unknown keys.

Refs: REQ_LINK_TYPES, REQ_STRICT_FIELDS
```

## Workflow

1. Run `git status --short` and decide which changed files belong to this change. Work from other tasks stays unstaged.
2. Stage whole files by path with `git add <paths>`, then confirm with `git diff --cached --stat`. When one file mixes this change with another, commit the file whole and name the side change in the body; interactive staging (`git add -p`, `-i`) does not work in this harness.
3. Collect the reason from Marcin's words, the plan's design doc, a resolved question's `rationale`, or the requirement's statement.
4. Write the message in the shape above.
5. Reread only the message and ask: would someone in a year know why this was needed? Replace every sentence that only restates the diff with the reason behind it.
6. Commit with `git commit -F - <<'EOF'`. The pre-commit hook runs `make check`; paste its output. When it fails, fix the cause and commit again.
7. Run `git log -1 --stat` and check the message and the file list.

## Do not

- Stage with `git add -A` or `git add .`.
- Skip hooks with `--no-verify`.
- Amend or rewrite a commit that this session did not just create.

Spec links: STORY_SEE_CODE_AND_TESTS
