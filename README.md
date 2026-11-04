# origo

origo is an AI spec framework: a non-technical author describes an app in conversation, and origo turns that conversation into a typed, linked, validated YAML spec. The spec compiles to Sphinx-Needs documentation. It also feeds coding agents feature by feature, with traceability and drift detection.

- Original vision (Polish, historical source): [origo_goal.md](origo_goal.md)
- origo's own spec: [spec/](spec/)
- Working conventions for contributors and AI agents: [CLAUDE.md](CLAUDE.md)

Run the quality gates (lint, type check, tests) with `make check`.
