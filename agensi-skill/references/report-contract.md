# Career report contract overview

> **Authoritative specification:** The versioned
> [`career-recommendations-contract.md`](career-recommendations-contract.md)
> defines the exact Phase 5.3 request, validation rules, report envelope,
> field names, types, allowed values, null/empty behavior, and refusal
> conditions. Use that contract for implementation and validation. This file
> is a non-normative overview and does not define an alternative output
> schema.

## Purpose

Phase 5.3 assembles a structured career report from validated resume data,
optional job-analysis and matching results, an optional Phase 4 scoring
result, and caller-supplied recommendation proposals. The report builder
validates structure, cross-phase consistency, and evidence references. It
does not generate recommendations or verify semantic truth.

## Report contents

The Phase 5.3 report contains the contract-defined fields for:

- candidate profile summary and target role summary;
- matching status, criterion findings, and skill/keyword gap findings;
- ATS compatibility result and scoring limitations when applicable;
- factual resume corrections, optional wording improvements, and learning
  recommendations;
- upstream limitations and unresolved items, unresolved questions, and
  actionable next steps.

The machine-readable envelope and report field names are specified only by
the authoritative Phase 5.3 contract. Do not create a second schema from this
overview or treat an older outline as a current interface.

## Status and score handling

The builder preserves valid upstream matching and scoring outcomes. A report
may be complete for a fully processed resume-only request. A requested job
assessment or applicable score that is missing, refused, invalid, or awaiting
clarification can make the report partial under the detailed contract.
Matching status and ATS scoring status are distinct: a valid `matched`
result remains `matched` even when Phase 4 refuses scoring or returns a valid
`invalid_input` result.

Never report a numeric score for a Phase 4 `not_run`, `refused`, or
`invalid_input` result. Do not infer a score from matching ratings or
recommendation proposals.

## Evidence and judgment

Evidence references must resolve to validated resume facts, matching
criteria, or exact excerpts from the original job description, as required by
the phase contracts. Preserve source text and provenance; do not invent facts
or silently resolve conflicts.

Resume-to-job match judgments, gap classification, and recommendation
proposals are supplied by the caller/agent. Structural validation can verify
references and consistency but cannot prove semantic equivalence, factual
truth, or that suggested wording preserves the candidate's meaning.

## Scope boundary

This report covers the supplied resume and, optionally, the supplied job
description. Live job discovery, external listings, employer contact,
application submission, and Agensi job-search integration are not implemented
and are not report inputs.
