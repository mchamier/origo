# spec/ format cheat sheet

origo's own spec: a Markdown vision plus YAML stories and requirements. The model lives in `src/origo/` and is the authority. Use `origo-spec` to change anything here and `origo-decide` for questions.

## Placement

| File | Holds |
|---|---|
| `project.yaml` | A mapping with exactly `name`, `schema_version` (the integer `0`) and `language`, not objects; anything else is a `schema` error |
| `vision.md` | `vision` sections; the only non-YAML file the loader reads |
| `roles.yaml` | `role` |
| `screens.yaml` | `screen` |
| `questions.yaml` | `open_question` |
| `stories/<story id>.yaml` | Exactly one `story` whose `id` equals the file stem. Also `req` objects whose `parent` chain reaches that story, `test` objects with at least one `verifies` target in the same file, and `open_question` objects. |
| `docs/design/architecture.yaml` | `arch` objects (the components), under the project root, the parent of `spec/` (REQ_DESIGN_DIRECTORY) |
| `docs/design/<ARCH id>.yaml` | `design` objects whose `part_of` is that component; the file name is an ID with the prefix `ARCH` |

- Only `project.yaml` is required.
- Load order (REQ_DESIGN_LOAD_ORDER): `project`, `vision.md`, `roles`, `screens`, `questions`, then `stories/*` sorted by name, then `docs/design/architecture.yaml` and the design files sorted by name, then the unlisted YAML files of `spec/` sorted by path, then those of `docs/design/`; within a file, objects load in the order they appear.
- The design directory is `docs/design/` under the project root, a fixed path. Without it the spec has no components and no design units, and that is no finding; a regular file or a broken link there gives one `unexpected-file` warning. Every command that takes SPEC_DIR reads it, and its findings name paths from the project root. When it lies inside SPEC_DIR (SPEC_DIR `docs`), it is read once, as the design directory. Its other YAML files are unlisted and judged as those in `spec/` are, with `docs/design/` as the root and no `stories/` level (REQ_DESIGN_UNLISTED_FILES).
- Object files are YAML lists of mappings; a listed object file whose top level is a mapping or a scalar is a `file-shape` error. A spec file that is not valid UTF-8, or cannot be opened (a broken link), is an `encoding` error that names the file, and the file counts for nothing.
- Spec YAML is YAML 1.2, one document per file or block, with no directives, anchors, aliases, merge keys or tags. A file that does not parse gives one `yaml-syntax` error at the line where parsing stopped, and its forbidden features are not examined; a duplicate key is at its second occurrence. A file that parses but uses a forbidden feature gives it at the feature's first line.
- A file with a `yaml-syntax` finding adds no objects. A list item that is not a mapping is a `file-shape` error, and the other items still load. A list item or block left out for any finding still counts under its ID for duplicate IDs, placement and link targets when it parsed as a mapping and its `id` matches the ID pattern, the items of a typed unlisted file included, so one typo gives one finding. For placement it counts under its declared type when that is one of the nine, else under the type its ID prefix names. A parent chain through a left-out req follows its `parent` when that parsed as an ID, and stops without a finding at one whose `parent` is not a valid ID (REQ_LOAD_ERRORS_AS_FINDINGS).
- Every non-YAML file except `vision.md`, such as this one, is ignored, and so is every file or directory whose name starts with a dot, at any depth.
- Any other YAML file under `spec/`, at any depth, is unlisted if the table does not name it. An unlisted file that does not parse is a `yaml-syntax` error.
- `file-placement` errors (REQ_RULE_FILE_PLACEMENT): an unlisted file whose top level is a mapping with a `type` key, or in which any list item is such a mapping (one error per file, naming the home of its first item that counts under one of the nine types (declared, else by ID prefix): `spec/roles.yaml`, `spec/screens.yaml`, `spec/questions.yaml`, `spec/stories/<id>.yaml` for a story, for a req the story file its `parent` chain reaches and for a test the one its first `verifies` target's chain reaches, when known, or else `spec/stories/`; `docs/design/architecture.yaml` for an arch; `docs/design/<ARCH id>.yaml` for a design whose `part_of` names an arch, loaded or left out, else `docs/design/`; no home when no item has one of the nine types; every home is named from the project root, REQ_RULE_DESIGN_PLACEMENT), a `.yml` file directly in `stories/`, a story file whose name is not its story's ID, and an object in a file the table does not assign it to. A design file that holds no design unit is an error too; a design whose `part_of` names no arch gives no placement finding inside `architecture.yaml` or a design file, its `link-target` finding standing alone. A req or test whose chain reaches no story (a missing target, a wrong-type target or a cycle) gives no `file-placement` finding; its `link-target` or `parent-cycle` finding stands alone.
- `unexpected-file` warnings: any other unlisted file directly in `spec/`, and a subdirectory other than `stories/`, `stories/old/` included, that holds no typed file at any depth. Only the topmost such directory is judged, over all depths below it: it gives one warning, naming it, and nothing inside it warns on its own. A story file that does not parse has no items and gives no `file-placement` finding for a missing story.

## IDs

Pattern, matched by the whole ID: `^(VISION|ROLE|STORY|SCREEN|REQ|TEST|OQ|ARCH|DESIGN)_[A-Z0-9]+(_[A-Z0-9]+)*$`.

- The prefix is fixed per type: vision `VISION`, role `ROLE`, story `STORY`, screen `SCREEN`, req `REQ`, test `TEST`, open_question `OQ`, arch `ARCH`, design `DESIGN`.
- origo uses semantic names: an ID states what the object requires, does or decides, never the work it came from (`origo-name`, OQ_NAMING).
- IDs ending in `_EXAMPLE` are placeholders in documentation and are never real objects; this is a convention, not a model rule. No comment marker names such an ID (REQ_MARKER_SYNTAX).

## vision.md

A subset of CommonMark; REQ_VISION_SECTIONS has the full grammar. Each section is an ATX heading, then an HTML comment block of YAML as the first non-blank line under it. Blank lines between the heading and the block are fine.

- Lines end in LF, CRLF or CR. Whitespace means spaces and tabs, and a no-break space counts only in the near-miss test.
- Heading: 0-3 spaces, 1-6 `#`, then a space, a tab or the end of the line. A closing run of `#` is stripped only after a space or tab, so `## C#` keeps `C#`. Setext headings make no section.
- Fence: 0-3 spaces, three or more backticks or tildes, and an optional info string, with no backtick in a backtick fence. It closes at a line of at least as many of the same character, followed only by whitespace.
- HTML comment: outside a fence and a block, every line that starts with `<!--` and is not exactly `<!-- origo` opens one, which ends at the first line that contains `-->`, its own line included.
- Fences and HTML comments hide headings and blocks. The examples in this file are harmless because the loader ignores this file.
- Block: from a line that is exactly `<!-- origo` to the next line that is exactly `-->`, ignoring whitespace around both at any indentation. Keys: `id`, `kind`, `status` and `source?`. Any other key is an error.
- Body: from the line after `-->` to the next heading with as many or fewer `#`, or the next heading that opens a section, or the end of the file. A deeper heading without a block stays in the body, and a misplaced block's lines do not. Only blank lines at its edges are stripped. Text and headings outside sections are document structure and are not spec.
- `vision-block` errors: a block that is not the first non-blank line under an ATX heading (a second block, one under a setext heading); an unclosed block, cut off by the end of the file or by a later `<!-- origo` line, after which reading goes on as if its opener were text, with no other finding for it; a line inside a block that contains `-->`, after which reading goes on after the closer; a near-miss opener; a fence still open at the end of the file that hides a `<!-- origo` line; an HTML comment that hides one, closed or not. A comment hides an opener only by the exact opener rule (spaces and tabs ignored), so one that hides only a line with a no-break space before `<!--` or `origo` gives no finding.
- A near-miss opener is a line outside fences, blocks and comments that is not an opener but starts with `<!--` after leading whitespace and has text beginning with `origo` in any letter case after `<!--` and optional whitespace; here a no-break space counts as whitespace. Examples: `<!--origo`, `<!-- Origo`, `<!-- origo:`. It also opens an HTML comment.
- `schema` errors on a section: a missing key, a value outside its set, an unknown key, an empty block or one that holds a list or a scalar, a `draft` without `source`, and a heading with no text over a block.
- A block with any finding adds no section; the first of two blocks under one heading still adds its own.
- Where a finding on `vision.md` points (REQ_FINDING_FORMAT owns the rule): inside the block for a YAML syntax error or a finding on one key (an unknown key, a `kind` or `status` outside its set, an `id` that breaks the ID pattern); at the offending line for a `vision-block` finding, which for an unclosed block, an unclosed fence or a comment that hides an opener is its opening line; at the heading line for every other finding on a section (a missing key, an empty title, an empty, list or scalar block, a `draft` without `source`, a duplicate ID).
- `kind` takes one of three values:
  - `outcome`: something we want to achieve
  - `out_of_scope`: a non-goal
  - `context`: vision statement, problem, users, principles
- A story cites only `outcome` sections; citing any other kind is a `link-target` error.
- The validator reads `kind`, never the heading text, which is in the author's language.
- An `outcome` states its outcome, who it serves, its boundaries and measurable success measures.

````markdown
## An example outcome

<!-- origo
id: VISION_THING_EXAMPLE
kind: outcome
status: proposed_by_ai
-->
What the author wants to achieve, who it serves, and what is not included.

Success measures:
- A measurable statement of the first outcome
- A measurable statement of the second outcome
````

## Attributes

| Type | Required | Optional |
|---|---|---|
| vision (a section) | `id`, `kind`, `status`; the heading is its `title` | `source`; the text below the block is its `body` |
| role, screen | `id`, `type`, `title`, `status` | `description`, `source`, `criticality`, `acceptance`, `failure_cases` |
| story | `id`, `type`, `title`, `status`, `vision` | `description`, `source`, `actor` (the "as a"), `want`, `so_that`, `significance`, `uses_screen`, `acceptance`, `failure_cases`, `implemented_by` |
| req | `id`, `type`, `title`, `status`, `parent` | `description`, `source`, `criticality`, `acceptance`, `failure_cases`, `implemented_by` |
| test | `id`, `type`, `title`, `status`, `verifies` | `description`, `source`, `criticality`, `acceptance`, `failure_cases`, `implemented_by` |
| arch | `id`, `type`, `title`, `status`, `satisfies` | `description`, `source`, `acceptance`, `failure_cases`, `uses`, `location` |
| design | `id`, `type`, `title`, `status`, `part_of` | `description`, `source`, `acceptance`, `failure_cases` |
| open_question | `id`, `type`, `title`, `status` | `description`, `source`, `resolution`, `alternatives`, `rationale`, `affects` |

- `criticality` is `low`, `medium` or `high`; `significance` is `must`, `should` or `could`.
- `acceptance` is a list of items with exactly `given`, `when` and `then`, all three required. `failure_cases` and `alternatives` are lists of texts, a component's `location` is a list of paths (REQ_ARCH_LOCATION), link fields follow the link table, and every other attribute holds one text. An unquoted boolean, integer, float or `YYYY-MM-DD` date is not text and is a `schema` error there, while `yes` and `no` stay text; quoting makes any value text.
- A null, empty or whitespace-only value counts as missing: fine where the attribute is optional, a `schema` error where it is required. A bare `actor:` is the same as no `actor`.
- A missing `actor`, `want`, `so_that` or `significance` on a story is a gap, caught in review.
- A plain YAML scalar ends at `: ` (colon and space) or at ` #`, also on a continuation line of a long description. Quote such a value or reword it; otherwise the hook reports a `yaml-syntax` error at that line.
- Unknown keys are errors.

## Status and provenance

- Statuses: `draft`, `proposed_by_ai`, `approved`, `suspect`; an `open_question` has `open` or `resolved` instead. Only a human sets `approved`.
- `source` holds the author's quote or a reference such as `origo_goal.md §4`.
- An object or section without `source`, or with a blank one, is AI-originated, and that stays visible after approval.
- `draft` requires `source`.
- AI proposal convention: when the AI adds fields to an object whose `source` is the author's, the `source` names them, e.g. `source: "<quote>; want and so_that: AI proposal"`. The note stays until the author confirms the fields in their own words. `so_that` states the benefit in the author's words; when the AI proposes it, `source` names it as an AI proposal, and it is never presented as the author's words. Quote the whole value, because a plain scalar breaks YAML at `: ` (colon and space) or at ` #`.
- When the AI changes the meaning of an approved object or section, it returns to `proposed_by_ai`. A typo fix keeps its status, and the change is reported.

## open_question

- `status` is `open` or `resolved`; `resolved` requires `resolution`, which an open question may carry too.
- It has no `criticality`, `acceptance` or `failure_cases`.
- Resolved questions are the decision records.

## Link table

| Field | Source types | Allowed targets | Cardinality | Incoming title |
|---|---|---|---|---|
| `vision` | story | vision with `kind: outcome` | 1..n | `realized_by` |
| `parent` | req | story, req | exactly one ID, never a list | `children` |
| `actor` | story | role | 0..n | `actor_of` |
| `uses_screen` | story | screen | 0..n | `used_by` |
| `verifies` | test | req, story | 1..n | `verified_by` |
| `affects` | open_question | any type, vision included | 0..n | `affected_by` |
| `satisfies` | arch | req | 1..n | `satisfied_by` |
| `part_of` | design | arch | exactly one ID, never a list | `units` |
| `uses` | arch | arch | 0..n | `used_by_components` |
| `implemented_by` (code references, not ID links) | story, req, test | `path[::symbol]`, never a commit; where a path may point is REQ_RULE_IMPLEMENTED_BY_EXISTS; code written through a design unit gets none (OQ_RETIRE_IMPLEMENTED_BY) | 0..n | none |

List-valued fields in this table, `implemented_by` included, also accept a single scalar, and a null one counts as empty. `location` holds paths under the project root, each a file or a directory, with `/` as the separator, not IDs, code references or code locations (REQ_ARCH_LOCATION). Every ID in a link must match the ID pattern, so write `vision` as a flow list, `[A, B]`: without the brackets, `A, B` is one invalid ID.

## Example

```yaml
# spec/stories/STORY_THING_EXAMPLE.yaml
- id: STORY_THING_EXAMPLE
  type: story
  title: An example story
  actor: [ROLE_CLIENT_EXAMPLE]
  want: to book a visit myself
  vision: [VISION_THING_EXAMPLE]
  significance: must
  status: proposed_by_ai
  source: "I want to book a visit myself; significance: AI proposal"
  acceptance:
    - given: a precondition
      when: an action
      then: an observable result
  failure_cases:
    - something goes wrong in the meantime
- id: REQ_THING_EXAMPLE
  type: req
  title: One testable statement
  parent: STORY_THING_EXAMPLE
  status: proposed_by_ai
  acceptance:
    - given: a precondition
      when: an action
      then: an observable result
```

`so_that` is left out on purpose. The quote states no benefit, so the field is a gap to fill before approval, with the author's words; never invent one.

## How to check

Run `uv run origo validate spec`. The validation hook (REQ_VALIDATE_ON_EDIT) runs `origo validate` after every change you make under `spec/` or `docs/design/`, shell commands included, sends all its findings back to you when one is an error, and tells you when validation could not complete.

Spec links: REQ_SPEC_LAYOUT, REQ_OBJECT_TYPES, REQ_ID_FORMAT, REQ_LINK_TYPES, REQ_STRICT_FIELDS, REQ_PROVENANCE, REQ_QUESTION_LIFECYCLE, REQ_VISION_SECTIONS, REQ_FINDING_FORMAT, REQ_RULE_FILE_PLACEMENT, REQ_LOAD_ERRORS_AS_FINDINGS, REQ_VALIDATE_CLI, REQ_VALIDATE_ON_EDIT, REQ_DESIGN_DIRECTORY, REQ_DESIGN_LOAD_ORDER, REQ_DESIGN_UNLISTED_FILES, REQ_RULE_DESIGN_PLACEMENT
