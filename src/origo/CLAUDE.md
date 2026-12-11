# src/origo/ rules

Python package. Read the root `CLAUDE.md` ground rules first.

## Product units

- **model** decides whether one object is well formed. It depends only on Pydantic.
- **store** turns files into objects with locations and never raises on user data.
- **rules** check relations between objects; each rule names the requirement it enforces.
- **validate** orchestrates store and rules.
- **sphinx_config** derives the Sphinx-Needs configuration from the model and depends on it alone; **needs_export** turns a spec into needs.json, using model, store and sphinx_config; **docs_project** writes the project from both.
- **cli** is a thin wrapper.

The boundary: Pydantic checks one object; rules check relations between objects.

## Rules for code here

- Never raise on user data. Bad input becomes a finding with rule, severity, message, object ID and file:line.
- Every rule is registered together with the requirement it enforces.
- No new rule without a requirement in the spec first (`origo-spec`).
- The link table is defined once, in the model. Do not repeat it elsewhere.
- Functions of about 40 lines or less, at most 4 local helpers, nesting depth of at most 2.
- No new dependency without asking Marcin.
- Typing is strict (mypy with the `pydantic.mypy` plugin). Run `make check` before every commit.

Spec links: OQ_STACK
