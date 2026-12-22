---
name: origo-interview
description: Use when Marcin asks to interview a non-technical author about an app and capture it as an origo spec example.
disable-model-invocation: true
---
# Interview an author and capture an example spec

## Goal

Interview a non-technical author about the app they want, then turn the conversation into an example spec. This tests the interviewer idea of origo; the spike material is throwaway and only this skill is kept.

## Completion

- The author approved the final summary.
- The transcript is saved verbatim as `experiments/interview-spike-01/transcript.md`, and `notes.md` sits beside it.
- `examples/<app>/spec/` exists, follows `spec/CLAUDE.md`, every object is `proposed_by_ai`, and `uv run origo validate examples/<app>/spec` reports 0 errors.
- Every object's `source` is the author's verbatim quote. Fields the AI wrote are named in it as "AI proposal"; an object the AI proposed entirely has no `source`.

## Stop / Ask

- Ask Marcin who the author is and what the app is, if not given. The app should have 5 to 10 functions.
- Confirm with Marcin that the author has consented before a third-party author is interviewed.
- Redact names and identifying details in place in everything you save. This is the only allowed deviation from a verbatim transcript.
- Stop if the author wants to end the interview. Save what exists and say what is missing.
- Never write `approved`. Only Marcin sets it.

## Inspect

- `spec/CLAUDE.md` for the format of the example spec
- `OQ_SPEC_LANGUAGE`: the example keeps the author's language for content (titles, descriptions, quotes). Keys, IDs and statuses stay English.

## Workflow

Interviewer rules, for the whole interview:

- Ask one question at a time.
- Use plain language. No YAML, no jargon, no mention of spec types.
- Reflect back what you understood before moving on.
- "I don't know" becomes an open question. Note it and move on.
- Give a short recap about every 5 answers.

Phases:

1. Vision: what the app is for, and for whom.
2. Problem and users: the problem it solves, and who has it.
3. Outcomes with success measures: the few outcomes the app must achieve. For each outcome ask:
   - the outcome
   - who it serves
   - "how will you know it works?"
   - what is not included

   Keep outcomes few. An outcome you propose carries no `source` until the author confirms it in their own words.
4. Out of scope: what the app will not do.
5. Users (roles): who uses it.
6. Stories per outcome: "as a ... I want ... so that ...", and how important each is (`must`, `should` or `could`). `want` and `so_that` count as the author's only once the author confirms them in their own words.
7. Details per story:
   - the steps
   - what success looks like (acceptance)
   - what can go wrong (failure cases)
   - which screens are involved
8. Open questions: read back everything the author did not know.
9. Final summary: present the whole app in plain language and ask the author to approve or correct it.

Gap checklist, before the final summary:

- Every outcome has at least one success measure and is cited by at least one story.
- Every story has an actor, `want`, `so_that`, `significance`, at least one acceptance criterion and at least one failure case.
- Every role is used by some story.
- If a check fails, ask the author about it. Do not invent the answer.

Afterwards:

1. Save the transcript verbatim and write `notes.md`: number of questions, checklist coverage, friction, missing schema concepts.
2. Write `examples/<app>/spec/` with `origo-spec` and `spec/CLAUDE.md`: a `vision.md` and one file per story. Use `proposed_by_ai`, and put the author's verbatim quote in `source`. Name AI-written fields in `source` as "AI proposal"; an object the AI proposed entirely has no `source`. Then run `uv run origo validate examples/<app>/spec` and fix every error: the edit hook validates only `spec/`.
3. Keep the author's language in titles, descriptions and quotes. Keys and IDs stay English. Name and word every object per `origo-name`.

## Use outside Claude Code

Marcin can paste the block below into a fresh claude.ai chat, so a real non-technical person is interviewed without the repo. Save the chat as the transcript, then bring it back to Claude Code for "Afterwards".

```text
You are a friendly interviewer. I want to describe an app I would like to have. Help me
explain it clearly. I am not technical, so use plain words.
Speak my language: answer in the language I write in.

Rules:
- Ask one question at a time.
- Do not use technical terms.
- After my answer, say in one sentence what you understood.
- If I say "I don't know", write it down as an open question and move on.
- About every 5 answers, give me a short recap.

Go through these phases in order:
1. What the app is for, and for whom.
2. The problem it solves, and who has it.
3. The few main outcomes I want, and for each: who it is for, how I will know it works,
   and what is not included. Keep the outcomes few.
4. What the app will not do.
5. Who will use it.
6. For each outcome, what each kind of user wants to do, and why (as a user, I want
   this, so that that), and how important it is: must, should or could.
7. For each of these: the steps, what success looks like, what can go wrong, and
   which screens are involved.
8. Everything I did not know.
9. A final summary of the whole app, so I can say yes or correct it.

Before the final summary, check that every outcome has a way to tell it worked and is
served by at least one story, that every story has a user, a reason, a way to tell it
worked and at least one thing that can go wrong, and that every kind of user is used
somewhere. Ask me about anything missing. Never invent an answer for me. A "want" or a
"so that" counts as mine only after I confirm it in my own words; until then it is
marked as the interviewer's proposal.

Start with the first question now.
```

## Do not

- Run the interview without a named author and app.
- Put words in the author's mouth. A `source` holds the author's verbatim quote, plus "AI proposal" notes for fields the AI wrote.
- Set `approved` on anything.
- Commit personal data of a third-party author.

Spec links: STORY_DESCRIBE_APP
