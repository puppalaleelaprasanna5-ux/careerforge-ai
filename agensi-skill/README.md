# CareerForge AI — Agensi skill foundation

This directory contains the isolated Agensi skill foundation. It is intentionally separate from the existing CareerForge AI frontend and backend.

## Agensi Skill

`agensi-skill/` is a separate, standalone project for Agensi. Its features are planned in phases, so a documented or planned feature is not necessarily implemented yet.

## Current scope

Phase 2 establishes:
- Agensi-compatible `SKILL.md` metadata and workflow instructions;
- architecture and phase boundaries;
- privacy and safety requirements;
- a structured report contract.

It does **not** yet implement resume extraction, validation, ATS scoring, job matching, live job discovery, or report rendering.

## Independence

The skill foundation has no runtime dependencies and does not require:
- the existing Node.js/Express backend;
- PostgreSQL, Prisma, or the existing database;
- the existing frontend;
- Groq or any other model-provider API key;
- bundled packages or virtual environments.

## Directory

```text
agensi-skill/
├── SKILL.md
├── README.md
└── references/
    ├── architecture.md
    ├── privacy-and-safety.md
    └── report-contract.md
```

## Packaging notes

Agensi's current packaging guide requires a `SKILL.md` with YAML frontmatter containing `name` and `description`. The skill name is `careerforge-ai`, matching this directory's intended skill identity (the repository folder is named `agensi-skill` for isolation).

Agensi accepts a ZIP package and permits one top-level folder. Do not upload this package until the owner explicitly approves submission and all later phases have been implemented and tested.

Agensi packaging limits and restrictions can change. Recheck the official documentation immediately before packaging or submission:
https://www.agensi.io/docs/packaging

## Development status

- Phase 2: skill foundation
- Phase 3: resume processing and validation
- Phase 4: deterministic, explainable ATS scoring
- Later: job-description matching, verified Agensi job-search tools, skill-gap recommendations, report generation, and end-to-end tests
