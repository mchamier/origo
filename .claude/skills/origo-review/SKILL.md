---
name: origo-review
description: Use when proposed spec objects or vision sections are about to go to Marcin for approval, or when he asks for proposals to be reviewed.
---
# Review proposals by risk

## Goal

Before Marcin approves, independent reviewers read the proposals at a depth set by the change.

## Completion

- Every ID in scope has its tier's review (tier 3: passed checks) in a review record.
- Marcin has one merged list: decisions for him, and AI-written text to fix.

## Stop / Ask

- Name the domain expert's domain to Marcin at tier 1; he may correct it.
- Stop when the scope has no objects.
- Never edit spec files: fixes go through `origo-spec`, decisions through `origo-decide`. Write only the review record.

## Inspect

- The objects in scope, their sources and links
- Standing decisions (resolved questions, cited designs), earlier findings

## Workflow

1. **Tiers.** `git status --porcelain -uall -- spec docs/design` lists files, `git diff <base> -- spec docs/design` diffs tracked ones; read untracked ones whole. `<base>` is the `reviewed at` commit of the newest record (highest in `git log` order) that has a commit, not `pending`, and lists a file in `spec/` or `docs/design/` in scope, else `HEAD`. Scope: IDs or a story. A `proposed_by_ai` object in scope that no record covers counts as new: tier 1 for a story, requirement or `outcome` section, else tier 2. List each new or changed ID with its changed fields and tier; state them in each dispatch. In a mixed set the highest tier's reviewers also read the lower tiers. A new requirement under an unchanged story is tier 1 for it alone.

   | Tier | Change | Review |
   |---|---|---|
   | 1 | new story, requirement or `outcome` section | three personas in parallel via `spec-reviewer`, `model: "opus"`, `effort: "xhigh"` |
   | 2 | changed title, description, acceptance, failure cases, want, so_that, source, significance, criticality, link fields (`satisfies`, `uses`, `part_of`) and `location`, a section body or `kind`, an ID rename, a deleted object (check for dangling links), or a question's resolution, alternatives or rationale; a new role, screen, test, open question, context or `out_of_scope` section, a new component (`arch`) or design unit (`design`) | one `spec-reviewer`, `model: "sonnet"`, analyst's lens plus skeptic's questions; for components and design units the domain expert's lens on software architecture plus the skeptic's questions. Marcin may ask for the three personas on new components. |
   | 3 | only formatting | none; `uv run origo validate spec` reports 0 errors; report "tier 3, checks passed" |
   | - | a status change | none; `origo-approve` and `origo-spec` own it |

2. **Slice.** The slice is the output of `uv run origo context <story ID>` for each story under review (its cited sections, requirements, tests and affecting questions), plus `spec/CLAUDE.md`. For a component the slice is `uv run origo show <ARCH>`, `uv run origo tree <ARCH>`, `uv run origo architecture` and `uv run origo list --affects <ARCH>`; for a design unit it is `uv run origo show <DESIGN>`, `uv run origo tree` of its component and `uv run origo list --affects <DESIGN>`; `spec/CLAUDE.md` in both. For any other object that is not a story, or a story's requirement reviewed alone, the slice is `uv run origo show <ID>`, `uv run origo tree <ID>` (its story and siblings) and `uv run origo list --affects <ID>` (the questions that affect it). Each prompt holds that output or names the command. Grep the rest of `spec/` and `docs/design/` for duplicates; leave plans and ledgers out.
3. **Dispatch** by tier, in parallel (tier 1: personas below). Each prompt holds the slice, tier per ID, lens, known findings not to repeat, the rule "Marcin's decisions stand; flag one only if the text contradicts it or it causes a concrete defect", and this output shape:

   ```yaml
   persona: <persona>
   verdict: approve_as_is | approve_after_fixes | not_ready
   summary: <2-3 sentences>
   findings:
     - {id, severity: blocker|major|minor, quote, problem, fix, needs_marcin: yes|no}
   ```

4. **Verify** each returned finding, in the shape the dispatch gave, before merging: the quoted text exists in the current file; the problem holds against `spec/CLAUDE.md`, resolved questions and the cited source; it does not overturn Marcin's decision without a concrete defect. Mark each `accepted`, `rejected` (one-line reason; a missing quote means rejected) or `needs_marcin`. Do it yourself, no agent, reading quoted lines only. Fix only accepted findings.
5. **Merge and report** the verified findings: one row per problem with its reviewers, most severe first. For Marcin: `needs_marcin`, disagreements (one row, both positions), findings on text he wrote or approved. The rest is AI-written text, fixed via `origo-spec`. List rejected findings briefly. His answers are recorded through `origo-decide`, one question per decision, named per `origo-name`.
6. **Check of fixes:** one Sonnet `spec-reviewer` reads only the changed text and the findings it answers.
7. **Review record.** Write the report to `.superpowers/reviews/<YYYY-MM-DD>-<scope>.md`. It names `reviewed at:` the commit with the fixed text, `pending` while uncommitted; after the fix commit, whoever runs this skill writes `git rev-parse --short HEAD` there before `/origo-approve` (`pending` covers nothing), with one row per ID (tier, file) and per rejected finding (reason). A record covers an object while `git diff <reviewed at> -- <file>` shows no changed line in the object's block other than `status:` (a YAML object's block, in `spec/` or `docs/design/`, runs from its `- id:` line to the line before the next item's `- id:`, or the end of the file; a section's to the next heading). A text change needs a new review.

## Persona lenses

- **Requirements analyst:** ISO/IEC/IEEE 29148 qualities (necessary, unambiguous, singular, verifiable with values, consistent, feasible, traceable); Connextra, INVEST for stories; requirements covering the acceptance; one meaning per term, one owner per rule.
- **Skeptic:** what is specified but not yet needed, what the first user lacks, unbacked claims, hidden contradictions, unpinned inputs, cost against value, rework.
- **Domain expert:** the domain's terms, rules and edge cases, and where the text breaks them; whether each input's behaviour reads as a practitioner expects; what its tools suggest. For components and design units the domain is software architecture: cohesion, coupling, interfaces, the allocation of requirements, and `location` and `uses` against the source tree.

## Do not

- Edit spec files or set `approved`.
- Merge away a disagreement; Marcin decides.
- Put proprietary third-party material into a prompt or finding.

Spec links: STORY_REVIEW_PROPOSALS
