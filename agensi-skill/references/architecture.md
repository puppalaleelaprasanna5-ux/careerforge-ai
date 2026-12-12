# CareerForge AI standalone architecture

## Design goal

Deliver a portable Agensi skill that performs career and resume analysis without relying on the existing CareerForge AI application. The original application remains a separate product and is not imported, modified, or required at runtime.

## Planned components

1. **Skill orchestrator** — `SKILL.md` guides the agent through the workflow and delegates to focused references and later scripts.
2. **Resume intake and extraction** — accepts user-provided resume content through capabilities actually available in the agent environment; extracts structured facts while retaining evidence and uncertainty.
3. **Validation layer** — checks required fields, dates, section consistency, extraction quality, and malformed or unsupported content. Insufficient or unreliable resume extraction must prevent ATS scoring until the required information is available.
4. **ATS compatibility scorer** — computes a deterministic estimate from a documented rubric; exposes category weights, evidence, deductions, and unknowns.
5. **Job-description analyzer** — separates required qualifications, preferred qualifications, responsibilities, and role context.
6. **Job discovery adapter** — uses only Agensi tools whose real identifiers, schemas, and current prices have been inspected. No assumed API or tool contract is permitted.
7. **Matching and skill-gap analysis** — compares validated resume evidence with job requirements and identifies supported matches and gaps.
8. **Report builder** — emits the structured report defined in `report-contract.md`.

## Phase boundaries

- **Phase 2 — Foundation:** this directory, skill instructions, architecture, safety, and report contract only.
- **Phase 3 — Resume processing:** extraction, normalized representation, validation, and edge-case handling.
- **Phase 4 — ATS scoring:** deterministic rubric, transparent arithmetic, and scoring tests.
- **Before job integration:** discover Agensi job-search tools, inspect exact tool IDs and schemas, and obtain current quotes/pricing. If no suitable verified tool exists, report that limitation rather than inventing an integration.
- **Later phases:** job-description matching, job discovery, skill-gap analysis, resume improvements, report generation, and integration tests.

## Portability constraints

- No imports from the existing frontend or backend.
- No dependency on Prisma, PostgreSQL, the existing API, or local application environment variables.
- No bundled `node_modules`, Python virtual environments, or unnecessary packages.
- Any future script must be self-contained because Agensi may execute scripts independently from temporary files.
- Keep scripts small and auditable, and embed any required static schema or lookup data inside the script that uses it.
- Do not assume that packaged PDFs or images are readable by the agent. Use supported user-provided document-reading capabilities and verify their actual availability.

## Data flow

`User-provided resume → extraction → validation → evidence-backed profile → deterministic scoring`

`User-provided job description → requirement analysis → requirement set`

`Evidence-backed profile + requirement set → match and gap analysis → structured report`

`Verified Agensi job-search results → source validation → job matching → structured report`

Live job discovery is optional until a suitable tool has been verified and authorized.
