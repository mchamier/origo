# origo vision

origo's own vision. Stories in spec/stories/ cite its outcome sections by ID; spec/CLAUDE.md
describes the format.

## Vision: a spec framework that turns an app conversation into a validated, traceable spec

<!-- origo
id: VISION_ORIGO
kind: context
status: proposed_by_ai
source: origo_goal.md §1
-->
origo lets a non-technical person describe an app in conversation with an AI. The
conversation becomes a structured, multi-level spec with full traceability, and that spec
feeds implementation by existing coding agents. One source of truth links the author's
intent, the requirements, the code and the tests. The value is not in generating code.
It is in eliciting requirements from a non-engineer, and in keeping what was meant to be
built consistent with what was built.

## Problem

<!-- origo
id: VISION_PROBLEM
kind: context
status: proposed_by_ai
source: origo_goal.md §2
-->
- Non-technical authors cannot write a complete specification. They leave out error cases,
  roles and acceptance criteria.
- PM tools (ChatPRD and similar) produce prose that a machine cannot verify.
- SDD tools (Spec Kit, Kiro, OpenSpec) are made for developers and work on flat Markdown
  without types or links.
- Heavy RE tools (Polarion, codebeamer) have traceability, but no UX for a non-engineer and
  no path to agents.
- After implementation, spec and code drift apart, and nobody notices.

## Users

<!-- origo
id: VISION_USERS
kind: context
status: proposed_by_ai
source: origo_goal.md §3; Marcin, 2026-11-09, goals-layer brainstorm; Marcin, 2026-11-10,
  vision-document brainstorm
-->
origo serves three roles, defined in spec/roles.yaml: the non-technical or semi-technical
author (ROLE_AUTHOR), the engineer or integrator (ROLE_ENGINEER) and the coding agent
(ROLE_CODING_AGENT), which takes tasks per story.

## Outcomes

### A non-technical or semi-technical person can specify any application

<!-- origo
id: VISION_NON_ENGINEERS_SPECIFY
kind: outcome
status: proposed_by_ai
source: Marcin, 2026-11-09, goals-layer brainstorm; origo_goal.md §1, §2, §3, §6, §10, §11
-->
The author knows what the application should do but is not a software engineer. They
describe it in their own words, and origo turns the description into a complete
specification. This works for any kind of application, not one domain. Complete means that
what non-engineers usually leave out is drawn out on purpose: the user roles, what can go
wrong, and how to tell that something works. The author never reads or writes YAML; they
see readable summaries and approve or correct them. An "I don't know" never blocks the
author: it becomes an open question and the work moves on.

Success measures:
- A non-technical person describes an application with 5 to 10 functions, as the author
  names them, in one or two sessions and never sees YAML (origo_goal.md §10).
- The resulting spec passes validation with no blocking gaps, and every open question is
  listed explicitly (§10).
- The interviewer is evaluated on simulated authors with a hidden complete spec for three
  measures (§11): recall of the hidden requirements; precision, meaning no invented
  requirements; and the number of questions needed.
- In two or three trials with real non-technical people, each author completes a spec
  without help with the format (§11).

### origo works interactively, in conversation

<!-- origo
id: VISION_INTERACTIVE
kind: outcome
status: proposed_by_ai
source: Marcin, 2026-11-09, goals-layer brainstorm; origo_goal.md §1, §4 G1, §5; Marcin,
  2026-11-10, vision-document brainstorm
-->
origo is used as a dialogue, not as a form or a batch tool. The author talks, and origo
asks one targeted question at a time. The gaps in the model choose the questions, not free
chat. origo reflects back what it understood and updates the spec as the conversation
goes, and the author can correct anything at any point. In the MVP the interface is the
conversation with Claude plus the rendered Sphinx-Needs pages; a dedicated UI is out of
scope for the MVP (VISION_OUT_OWN_UI_IN_MVP).

Success measures:
- Every interview question can be traced to a gap in the model or to the author's last
  answer (origo_goal.md §4 G1).
- origo reflects back what it understood after each answer, and gives a recap at least every
  five answers.

### The spec is machine-checkable and every change to it is verified

<!-- origo
id: VISION_TRUSTED_SPEC
kind: outcome
status: approved
source: "origo_goal.md §2, §4 G2, G3, §6; Marcin, 2026-11-10, vision-document brainstorm;
  the boundary and the line wording of the first measure: AI proposal"
-->
The spec is not free prose. It is a set of typed, linked objects stored in git and checked
against a schema: the sections of the vision document, each with an ID, kind, status and
source, and the YAML objects below them. A deterministic validator checks completeness and
consistency on every change, including changes an AI proposes. A model can therefore
suggest, but it never silently decides. Every object shows where it came from: a quote or
reference from the author, or a proposal by the AI. Only a human approves objects. This is
what lets engineers and coding agents trust a spec written by a non-engineer.

The validator checks form, links, placement and statuses. It does not judge whether the
text is right or whether a cited section supports a story; review and the human approver
judge that.

Success measures:
- Every object parses as one of the core types, and validation reports every structural or
  link error with its file, and with its line when it concerns an object or a section
  (origo_goal.md §4 G2, G3).
- No object becomes approved without an explicit human decision, and every object shows
  whether it came from the author or from the AI (§6).

### The specification is turned into code

<!-- origo
id: VISION_SPEC_TO_CODE
kind: outcome
status: proposed_by_ai
source: Marcin, 2026-11-09, goals-layer brainstorm; origo_goal.md §1, §4 G5, §10; Marcin,
  2026-11-10, vision-document brainstorm
-->
A specification is only worth writing if it becomes software. origo hands one story at a
time to an existing coding agent, with the context it needs: the vision, the story, its
requirements, acceptance criteria and open questions. The agent's result comes back linked
to the requirements it implements and the tests that verify them. origo does not generate
code itself; it feeds coding agents and checks what they return. In the MVP this is out of
scope (VISION_OUT_IMPLEMENTATION_IN_MVP).

Success measures:
- A story with approved requirements is implemented by a coding agent from the spec, with
  its code and tests linked to the requirements (origo_goal.md §10).
- A story is handed to an agent only when the story and its requirements are approved.

### Every story links to the vision it serves and to the code that implements it, and drift between them is detected

<!-- origo
id: VISION_TRACE_TO_CODE
kind: outcome
status: proposed_by_ai
source: Marcin, 2026-11-09, goals-layer brainstorm; origo_goal.md §1, §2, §4 G6, §10;
  Marcin, 2026-11-10, vision-document brainstorm; the sentence on code and tests linking
  through the design layer, AI wording of the M1 design (Marcin, 2026-12-11, M1 brainstorm)
-->
One source of truth connects the author's intent with what was built. Stories cite the
outcome sections of the vision they serve, requirements refine the stories, components
satisfy the requirements and design units make up the components; code links to the design
units it implements, and tests to the stories, requirements, components and design units
they verify. The links work in both directions:
from a vision section down to code, and from code or a test back up to the vision it serves.
Spec and code otherwise drift apart unnoticed, so a change to an object marks the objects
that depend on it as suspect, and they return for review.

Success measures:
- From any outcome section the engineer reaches its stories, requirements, code and tests,
  and from any implemented requirement back to its outcome sections (origo_goal.md §4 G6).
- Changing one story correctly marks its requirements as suspect (origo_goal.md §10, where
  the unit is a feature).
- A reference to missing code, or an implemented requirement without a verifying test, is
  reported.

### origo builds on existing tools instead of reinventing them

<!-- origo
id: VISION_REUSE_EXISTING_TOOLS
kind: outcome
status: proposed_by_ai
source: origo_goal.md §4 G4, §5, §6; Marcin, 2026-11-10, vision-document brainstorm
-->
origo does not reinvent what already exists. The spec is viewed and browsed in Sphinx-Needs
through its standard needs.json exchange format, not a new one. Coding agents reach the spec
through MCP, and existing coding agents such as Claude Code write the code. YAML, with
Markdown for the vision document, is only the authoring format; needs.json is the target
format.

Success measures:
- A Sphinx-Needs build shows every spec object with its links, without warnings
  (origo_goal.md §4 G4, §10).
- Sphinx-Needs' standard needimport accepts the compiled needs.json, with no custom exchange
  format.

### Functionality is described general first, then in detail, as a graph of dependencies

<!-- origo
id: VISION_GENERAL_TO_DETAILED
kind: outcome
status: proposed_by_ai
source: Marcin, 2026-11-09, goals-layer brainstorm; origo_goal.md §1, §6; Marcin,
  2026-11-10, vision-document brainstorm
-->
The spec has layers. The top layer stays shallow: the vision document. Stories are written
from its outcomes, a story is refined into requirements, and requirements into finer
requirements, on demand, when someone works on that story. The functionality also forms a
graph of dependencies rather than a flat list; which unit forms the graph and how a
dependency is declared is still open (OQ_DEPENDENCY_GRAPH).

Success measures:
- A story can exist with only a title and an outcome it cites, and can later be refined into
  requirements without changing the objects above it (origo_goal.md §6).

### Applications grow incrementally; nothing is planned up front

<!-- origo
id: VISION_INCREMENTAL
kind: outcome
status: proposed_by_ai
source: Marcin, 2026-11-09, goals-layer brainstorm; origo_goal.md §6; Marcin, 2026-11-10,
  vision-document brainstorm
-->
An application in origo is never specified all at once. The author starts with a short
vision and a few stories and adds more as the need appears; a new outcome section is added
when a new story needs it. Work can stop and resume at any time, because the state lives in
the spec files, not in the chat history.

Success measures:
- A new outcome section or story joins an existing spec without restructuring the objects
  already there, and without sending them back for approval.
- An interrupted session resumes from the spec files alone (origo_goal.md §6).

### Agents assist every step from the vision through stories and design to code

<!-- origo
id: VISION_AGENTS_ASSIST
kind: outcome
status: approved
source: "Marcin, 2026-11-09, goals-layer brainstorm; Marcin, 2026-11-10, vision-document
  brainstorm; second success measure: AI proposal; the design-layer sentence: Marcin,
  2026-12-11, M1 brainstorm (OQ_DESIGN_LAYER) and record-design review gate
  (OQ_RECORD_DESIGN_EDGE_CASES), its wording: AI proposal"
-->
AI agents work alongside people at every step. They help:

- write the vision
- turn the vision into stories
- refine the stories into requirements
- carry the work on into architecture and design, and finally into code

Agents propose; people decide and approve. Between the requirements and the code,
architecture and design are captured as components that satisfy the requirements and
design units that are part of those components (OQ_DESIGN_LAYER).

Success measures:
- For each step (vision, stories, refinement, design, code) there is an agent or skill that
  drafts the next layer for human approval.
- Every origo skill and agent reads spec objects through the query commands where it knows
  the ID, and reads whole spec files only to edit them.

### The core schema stays small and can be extended by profiles

<!-- origo
id: VISION_EXTENSIBLE_PROFILES
kind: outcome
status: proposed_by_ai
source: origo_goal.md §5, §6; Marcin, 2026-11-10, vision-document brainstorm
-->
The core model stays small and general. Domain-specific needs, such as a functional-safety
profile, are added later as optional profiles on top of the core, so the core does not grow
for everyone. Full ISO 26262 is out of scope (VISION_OUT_FULL_ISO_26262).

Success measures:
- A profile can add types or attributes without changing the core schema (origo_goal.md §6).

## Out of scope

### Our own code-generation engine

<!-- origo
id: VISION_OUT_CODE_ENGINE
kind: out_of_scope
status: proposed_by_ai
source: origo_goal.md §5
-->
Code is written by existing coding agents, which origo feeds and checks.

Rationale: The value lies in eliciting requirements and keeping intent and code consistent;
others generate code (origo_goal.md §1).

### A new requirements format standard

<!-- origo
id: VISION_OUT_NEW_FORMAT_STANDARD
kind: out_of_scope
status: proposed_by_ai
source: origo_goal.md §5; Marcin, 2026-11-10, vision-document brainstorm
-->
Rationale: YAML, with Markdown for the vision document, is the authoring format, and
needs.json the target.

### A dedicated user interface in the MVP

<!-- origo
id: VISION_OUT_OWN_UI_IN_MVP
kind: out_of_scope
status: proposed_by_ai
source: origo_goal.md §5
-->
Rationale: In the MVP the interface is the conversation with Claude plus the Sphinx-Needs
build.

### Full ISO 26262 compliance

<!-- origo
id: VISION_OUT_FULL_ISO_26262
kind: out_of_scope
status: proposed_by_ai
source: origo_goal.md §5; Marcin, 2026-11-10, vision-document brainstorm
-->
Rationale: A safety profile is possible later as a plugin (see VISION_EXTENSIBLE_PROFILES).

### ReqIF export and enterprise tool integrations in the MVP

<!-- origo
id: VISION_OUT_REQIF_AND_ENTERPRISE_IN_MVP
kind: out_of_scope
status: proposed_by_ai
source: origo_goal.md §5
-->

### Implementation by a coding agent in the MVP

<!-- origo
id: VISION_OUT_IMPLEMENTATION_IN_MVP
kind: out_of_scope
status: proposed_by_ai
source: Marcin, 2026-11-10, vision-document brainstorm
-->
For now origo sets up the structure and writes out the vision, stories and requirements. A
coding agent does not have to implement a story in the MVP.

## Principles

<!-- origo
id: VISION_PRINCIPLES
kind: context
status: approved
source: "origo_goal.md §6; Marcin, 2026-11-10, vision-document brainstorm; cross-references:
  AI proposal; principle 8: AI proposal"
-->
1. The LLM proposes; a deterministic validator and a human decide (see VISION_TRUSTED_SPEC).
2. The state lives in the spec files, not in the chat history, so sessions can be
   interrupted and resumed (see VISION_INCREMENTAL).
3. The top layer stays shallow, and the lower layers are refined per story, on demand (see
   VISION_GENERAL_TO_DETAILED).
4. Every object has a provenance: a source (the author's quote) or proposed_by_ai (see
   VISION_TRUSTED_SPEC).
5. An "I don't know" does not block the work; it becomes an open_question (see
   VISION_NON_ENGINEERS_SPECIFY).
6. The schema is extensible by profiles: a core plus an optional safety profile (see
   VISION_EXTENSIBLE_PROFILES).
7. We do not reinvent what exists: Sphinx-Needs, MCP and existing coding agents (see
   VISION_REUSE_EXISTING_TOOLS).
8. An agent reads the spec by ID where it knows the ID, searches or lists otherwise, and
   reads a whole spec file only to edit it (see VISION_AGENTS_ASSIST).
