---
name: origo-name
description: Use when choosing an ID, a title or a heading, writing a description, acceptance, failure case or a question's resolution or rationale, or naming a module, function, test, rule, finding message, command, skill or agent in origo.
---
# Name and word things by the goal they serve

## Goal

Names and texts that state what a thing requires, does or decides, and stay true and readable without the work they came from (OQ_NAMING). Plans fade; an ID and its texts stay in the spec, in markers, in `Refs:` lines and in the history.

## Completion

- Every new name and text passes the two questions of step 5.
- The context of the writing (who asked, in which plan, task, review or gate) sits where step 4 puts it: `source` for the author's or a cited document's content, `alternatives`, the commit body or the review record; in no name or text.
- A new ID is unique: `grep -rn "id: <ID>" spec docs/design` finds nothing.

## Stop / Ask

- Never rename an existing ID here, even one that would read better under the rule. Propose the better ID to Marcin; with his consent `origo-spec` renames it ("Formerly <old ID>.", the old ID in `Refs:`).
- When the goal the thing serves is unclear, ask Marcin or record an open question with `origo-decide`. Never name the thing after its context instead.

## Inspect

- The goal the thing serves: its vision section, story, requirement or component, or the subject of the decision (`uv run origo show <ID> [SPEC_DIR]`).
- Its neighbours of the same kind (`uv run origo list --type <type> [SPEC_DIR]`), to follow their pattern.

## Workflow

1. Say in one sentence what the thing requires, does or decides.
2. Name it from that sentence, as the table says for its kind.
3. Write each text as the table says for its kind, so that it reads without the plan; name other objects by ID.
4. Put the context of the writing where it belongs:
   - `source`, only when the content is the author's or a cited document's, in the forms `origo-spec` gives (REQ_PROVENANCE): a quote, `origo_goal.md §N`, or who, when and on which occasion (`Marcin, <date>, <occasion>`).
   - An AI-written object has no `source`; the context of its writing goes to the commit body or the review record.
   - A superseded decision's history goes to `alternatives`, as `origo-decide` records it.
5. Read every name and text and ask: "Would a reader who never saw the plan understand it?" and "Is it still true after the branch is merged?" Rewrite each one that fails either question.
6. Check that each new ID is unique.

## By kind

| Kind | Its name or title states | Its texts state | Example |
|---|---|---|---|
| vision section | the outcome | who it serves, its boundaries, its success measures | VISION_TRACE_TO_CODE |
| story | the effect for the user | actor, want and so_that, in the user's terms | STORY_QUERY_SPEC |
| req | the testable behaviour | the behaviour; acceptance and failure cases as inputs and results | REQ_RULE_USES_SELF |
| test object | what it proves | what it checks and the result it expects | `TEST_DUPLICATE_ID_NAMED_EXAMPLE` |
| question | the subject of the decision; its title is the question | description: the situation in the spec that raises it; resolution: the decision; rationale: its reason, or that the decider stated none | OQ_MERGE_POLICY |
| component (`arch`) | its responsibility | what it owns and what it uses | `ARCH_SPEC_LOADER_EXAMPLE` |
| design unit | its job | how it does that job | `DESIGN_MARKER_SCAN_EXAMPLE` |
| module, function, fixture | the domain's terms | | `load_spec` |
| pytest test | `test_<behaviour>` | | `test_cycle_gives_one_finding_in_total` |
| rule | what it checks | | `location-path` |
| finding message | what is wrong with the value | | "`<ID>` names itself in uses" |
| command, skill, agent | what it does | | `origo-decide` |

## Words of the work

These words name the work or the moment of writing: milestone names (M0, M1), branch, plan, task, brief, amendment, review, gate, session, persona, "edge cases", "gaps", "misc", "new", "old", "fix", "v2", the date of the writing. Leave them out of names and texts.

A listed word belongs where it names the thing's subject, as in a question about plans (OQ_PLAN_SHAPE, OQ_REVIEW_BEFORE_APPROVAL), or a thing of the domain: a bug fix as a kind of change, a review that a user writes, the session a hook starts, a date in an acceptance example. The two questions decide, not the word.

The names of work artifacts (plan and brief files, review records, branches, tags) are outside this rule, and commit subjects follow `origo-commit`.

## One decision, one question

A gate or a review that settles several points records each as its own question, named after what it decides. A point that belongs to an existing question extends it and keeps its ID, as `origo-decide` step 1 says.

## Language

IDs, keys and names in code are English. The titles and texts of a user's spec, such as one written in an interview, keep the author's language (OQ_SPEC_LANGUAGE); origo's own repository is English whatever language the conversation is in (ground rule 9). The rule is the same in every language.

## From origo's history

History, not a request to rename:

- `OQ_CLOSE_OUT_EDGE_CASES` is named after the review that settled three points, and its description begins "The three-persona review of the M0 close-out gate (2026-12-10) found that …". Better: one question per point, named after its decision, such as `OQ_IMPLEMENTED_BY_PATHS_ONLY_EXAMPLE`, whose description states the situation ("implemented_by accepts a commit SHA by its form alone") and whose `source` names the gate and the date.
- "location, built in M1 branch 3, is one or more paths" means nothing once the plan is gone. Better: "location is one or more paths under the project root".

## Do not

- Name or describe a thing by the work that produced it.
- Rename an existing ID on your own.
- Bundle unrelated decisions in one question.
- Write IDs in the author's language.
- Invent the goal a thing serves.

Spec links: OQ_NAMING, REQ_ID_FORMAT
