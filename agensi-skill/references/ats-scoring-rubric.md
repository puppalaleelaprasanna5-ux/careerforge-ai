# CareerForge AI ATS Compatibility Scoring Rubric

**Methodology version:** `careerforge-ats-1.0-proposed`  
**Status:** Proposed for review; scoring is not implemented by this document.

## Purpose and limits

This rubric estimates how well a validated, evidence-backed resume aligns with
one user-provided job description. It is a transparent **resume-to-job
compatibility estimate**, not an actual ATS vendor score, a hiring decision, or
a probability of getting an interview.

The score describes evidence present in the submitted materials. It does not
establish that a person lacks a qualification merely because the resume does
not show it. Do not invent, infer, or strengthen candidate claims to improve a
score.

## Required inputs and score eligibility

Score only when all of the following hold:

1. The normalized resume follows
   [`resume-data-schema.md`](./resume-data-schema.md) version 1.0, has
   `input_format: "txt"`, `extraction_status: "complete"`, and
   `validation_status` of `valid` or `valid_with_warnings`.
2. Any warnings in a `valid_with_warnings` document are reviewed. If a warning
   makes a requirement-relevant fact unreliable, conflicted, or impossible to
   assess, do not score until clarified.
3. The complete job description is available as readable text. It describes
   one identifiable role and contains enough information to identify at least
   one assessable qualification or responsibility. Each scored job criterion
   must be supported by an exact job-description excerpt.
4. Required, preferred, and other criteria can be distinguished from the
   description. If the language is materially ambiguous, ask the user to
   clarify rather than silently classifying it.

Refuse scoring and request usable inputs if the resume is failed, partial,
invalid, unsupported, or materially unreliable; if the job description is
missing, truncated, unreadable, or invalid; or if the available evidence is
insufficient to support a meaningful comparison. A refusal has no numeric
score. State the reason and the minimum information needed to proceed.

## Scoring dimensions

| Dimension | Weight | What is assessed |
|---|---:|---|
| Required skills | 35 | Distinct skills or technical competencies explicitly marked required |
| Preferred skills | 10 | Distinct skills or competencies explicitly marked preferred or desirable |
| Relevant experience | 20 | Relevant duration, role/domain experience, and other explicit experience thresholds |
| Responsibilities | 15 | Evidence of performing the role's distinct material duties or outcomes |
| Education and certifications | 10 | Required or preferred degrees, fields of study, licenses, and certifications |
| Contextual keywords | 10 | Relevant domain, standards, methods, or work-product terms not already scored elsewhere |
| **Total** | **100** | |

These are fixed base weights for version `careerforge-ats-1.0-proposed`.
Do not move a criterion between dimensions to improve a result. Classify each
distinct job criterion once. A criterion that combines independent
qualifications must be split into separate atomic criteria before scoring.

### Criterion classification

- Put a skill in **Required skills** only when the job description clearly
  states it is required, essential, or a must-have. Put explicitly desired,
  preferred, or nice-to-have skills in **Preferred skills**.
- Put explicit experience durations, role/domain background, and experience
  thresholds in **Relevant experience**. Do not repeat their skill terms as
  skill criteria.
- Put actions, responsibilities, and outcomes in **Responsibilities**.
- Put degrees, fields, licenses, and certifications in **Education and
  certifications**. Mark a credential as a hard gate only if the job
  description explicitly makes it mandatory.
- Put remaining meaningful context terms in **Contextual keywords** only if
  they add a distinct qualification signal. Exclude generic language and every
  criterion already counted in another dimension.

Deduplicate repeated job-description wording and unambiguous aliases into one
criterion per qualification. Preserve the source excerpt(s) and explain any
normalization. Do not assume two terms are synonyms when their meaning could
differ.

## Evidence and matching rules

For each criterion, record:

- a unique criterion ID, its dimension, and its required/preferred status;
- the exact job-description quote and its section or line location, when
  available;
- its match rating and concise rationale;
- the exact supporting resume fact(s), including section/path and evidence
  excerpts with provenance; or the reason it is not demonstrated or assessable.

Only facts in the validated resume document can earn points. A fact must be
non-null and have valid evidence under the resume schema. Preserve whether
evidence comes from `resume_text` or `user_clarification`; do not present a
clarification as resume text. A clarification-only fact may support a match
only when it is a valid, non-conflicted fact in the validated document. A
conflicted or null fact earns no points.

Rate each distinct criterion once:

- **Full match = 1.0:** high-confidence, explicit evidence directly supports
  every material part of the criterion. For numeric minimums, the evidence
  must support meeting or exceeding the stated threshold; do not calculate
  duration from ambiguous or missing dates.
- **Partial match = 0.5:** evidence supports a meaningful subset or a directly
  related qualification, but does not establish every material part; or the
  relevant fact is inferred or medium-confidence. Explain the limitation.
- **Not demonstrated = 0:** a complete, reliable resume contains no supporting
  evidence for the criterion, or the evidence does not meet it. Describe this
  as “not demonstrated,” not as proof the candidate lacks the qualification.
- **Unknown / not assessable:** evidence is low-confidence, materially
  ambiguous, conflicted, or otherwise insufficient to decide. Do not treat
  unknown as a negative. Apply the coverage and refusal rules below.

Only unambiguous equivalents may count as direct matches. A broad or adjacent
term is at most partial unless the resume and job description establish the
same meaning. Keyword presence by itself is not evidence that a skill was used
or a responsibility performed. Do not award extra credit for repeated terms,
keyword density, formatting, or unsupported claims.

### Preventing double-counting

1. Each distinct requirement is counted once, however often it appears in the
   job description.
2. A criterion can earn at most its single full-match value, regardless of how
   many times it appears in the resume.
3. Treat the same source excerpt repeated verbatim in the same resume section
   as one evidence item.
4. Allocate each resume evidence item to at most one criterion. Use it for the
   most specific direct criterion it supports; if equally specific, allocate
   it in this fixed dimension order: required skills, preferred skills,
   relevant experience, responsibilities, education/certifications, then
   contextual keywords. Within a dimension, use the order criteria first
   appear in the job description. Other distinct evidence items may support
   other criteria.
5. Contextual keywords are residual only: a term used to satisfy another
   criterion cannot also earn contextual-keyword points from the same evidence
   item.

These rules limit evidence reuse; they do not prove that the interpretation of
free text is semantically correct. If equivalence or evidence allocation is
uncertain, mark the criterion unknown or partial and explain why.

## Arithmetic and normalization

For a dimension with `n` distinct criteria, including unknown criteria, assign
each criterion an equal share of that dimension's weight. A criterion's
allocated share is:

`dimension weight / n`

For an assessable criterion, its earned share is its allocated share times the
match rating (`1.0`, `0.5`, or `0`). An unknown criterion earns no points and
is excluded from the overall score's numerator and denominator; its allocated
share remains excluded from the score but counts as unassessable coverage.

If a dimension has no criteria in the job description, its weight is
redistributed proportionally across dimensions that do have criteria:

`active dimension weight = base weight × 100 / sum(base weights of active dimensions)`

If some criteria are unknown, calculate **coverage** as the sum of the
assessable criteria's allocated weight divided by 100. The assessable
criteria's points are normalized by assessable allocated weight:

`uncapped score = 100 × sum(criterion allocated weight × match rating) / assessable allocated weight`

Round only the final uncapped and capped scores to one decimal place using
round-half-up. Keep intermediate values unrounded. If coverage is below 80%,
or any explicit mandatory hard-gate criterion is unknown, refuse scoring
instead of normalizing a misleadingly small evidence sample. Report coverage
when a score is issued.

A complete, reliable resume with no evidence for a criterion yields
“not demonstrated” (zero), not “unknown.” Reserve unknown for evidence-quality
or interpretation uncertainty, not ordinary resume omissions.

## Required-qualification score caps

Apply caps after calculating and rounding the uncapped score:

1. If any explicitly mandatory, non-waivable hard-gate criterion is
   **assessable but not demonstrated**, cap the score at **49**.
2. Otherwise, if required-skill coverage is below **50%**, cap at **59**.
3. Otherwise, if required-skill coverage is at least **50%** and below **80%**,
   cap at **74**.
4. At **80% or higher** required-skill coverage, apply no required-skill cap.

Required-skill coverage is the sum of match ratings for assessable required
skills divided by the number of **all distinct required-skill criteria**,
including unknown criteria, expressed as a percentage. A half-match counts as
half coverage; an unknown criterion is not a match and adds nothing to the
numerator. This coverage measure is used only to select the required-skill cap:
unknown criteria remain excluded from the overall score's numerator and
denominator, not silently scored as zero there. If there are no required-skill
criteria, no required-skill cap applies. If any required-skill criterion is
unknown, the general assessable-coverage rule still applies; refuse scoring
when coverage is below 80% or an unknown criterion is an explicit mandatory
hard gate.

The reported score is the lower of the uncapped score and any applicable cap.
Always show the uncapped score, applied cap and reason, and final score. A cap
does not convert the estimate into a pass/fail decision.

## Missing information and extraction quality

- A null field or empty collection means the fact is unsupported in the
  normalized document, not that the candidate lacks it.
- If extraction is partial or failed, refuse scoring. Do not fill gaps by
  inference or silently treat omitted sections as evidence of absence.
- A `valid_with_warnings` document is usable only if the warnings do not make
  evidence relevant to the job criteria unreliable. Otherwise refuse scoring
  until the source can be clarified or reprocessed.
- If an individual criterion cannot be rated reliably, mark it unknown. Issue
  a score only when assessable coverage is at least 80% and every hard-gate
  criterion is assessable.
- If source provenance, fact validation, job-description wording, or
  requirement classification cannot be verified, do not award points for the
  affected criterion. Apply the unknown/refusal rules and report the
  limitation.

## Refusal cases

Do not issue a score when:

- the resume is unsupported, failed, partial, invalid, or materially
  unreliable;
- the job description is absent, unreadable, truncated, not for one
  identifiable role, or too vague to derive evidence-backed criteria;
- required/preferred classification or a hard-gate interpretation is
  materially ambiguous and has not been clarified;
- less than 80% of allocated criterion weight is assessable;
- any explicit mandatory hard-gate criterion is unknown;
- evidence or provenance required to validate a proposed match is missing or
  invalid.

When refusing, provide no numeric score. State the reason and request only the
missing material needed to make the comparison reliable.

## Fictional sample calculation

Assume a complete, validated resume and a clear job description produce these
deduplicated criteria. All six dimensions are active, so their weights remain
unchanged and coverage is 100%.

| Dimension | Fictional criteria and ratings | Calculation | Points |
|---|---|---:|---:|
| Required skills (35) | Python `1`; SQL `1`; Tableau `0.5`; A/B testing `0` | `35 × (2.5 / 4)` | 21.875 |
| Preferred skills (10) | Stakeholder communication `1`; R `0` | `10 × (1 / 2)` | 5.000 |
| Relevant experience (20) | Three years of analytics `1`; SaaS domain `0.5` | `20 × (1.5 / 2)` | 15.000 |
| Responsibilities (15) | Build dashboards `1`; automate reporting `1`; run experiments `0.5` | `15 × (2.5 / 3)` | 12.500 |
| Education/certifications (10) | Relevant degree `1`; preferred certification `0` | `10 × (1 / 2)` | 5.000 |
| Contextual keywords (10) | KPI reporting `1`; forecasting `0` | `10 × (1 / 2)` | 5.000 |
| **Uncapped total** | | | **64.375** |

Required-skill coverage is `(1 + 1 + 0.5 + 0) / 4 = 62.5%`, so the required
skills cap is 74. No hard-gate cap applies in this example. Report the
calculation values separately:

| Score value | Result |
|---|---:|
| Unrounded uncapped total | 64.375 |
| Rounded uncapped score (round-half-up) | 64.4 |
| Applicable required-skills cap | 74 (not binding) |
| Final rounded score | **64.4 / 100** |

Illustrative evidence could include a resume `Fact` for “Python” citing the
exact resume skill line and a job-description criterion quoting “Python
required.” The Tableau half-match must cite the specific resume evidence and
explain what material aspect is not established. Repeated mentions of Python
would not increase its criterion rating.

### Example that must be refused

If the same resume has `extraction_status: "partial"` because its work history
could not be reliably extracted, refuse scoring rather than assigning zero to
experience and responsibilities or renormalizing only the readable sections.
Explain the extraction limitation and request readable, complete resume text.

## Reporting requirements

When scoring is implemented, include the following in the report's ATS
compatibility estimate:

- final score, maximum score (`100`), and
  `rubric_version: "careerforge-ats-1.0-proposed"`;
- uncapped score, final score, any cap and its reason;
- dimension weights, points awarded, criterion-level match ratings, and
  assessable coverage;
- exact supporting resume and job-description excerpts with provenance;
- criteria not demonstrated, unknowns, and relevant limitations;
- a clear statement that the result is an estimate, not an actual ATS vendor
  score or probability of an interview.

Do not emit this score unless all eligibility and evidence rules above pass.
