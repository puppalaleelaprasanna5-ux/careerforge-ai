# CareerForge AI report contract

This is the planned logical output contract. Phase 2 defines the shape only; it does not yet generate or validate reports programmatically.

## Report sections

### 1. Report metadata
- `report_title`
- `generated_at` (when available)
- `analysis_status`
- `limitations`
- `input_sources` — the actual inputs used for the analysis

### 2. Candidate profile
- `summary`
- `skills` — each skill should include its evidence source and whether it is explicit or inferred
- `education`
- `experience`
- `projects`
- `certifications`

Only include fields supported by the resume or user clarification. Unknown values should remain unknown rather than being fabricated.

### 3. Target role
- `role_title`
- `job_description_source` (user-provided or URL, if applicable)
- `requirements`
  - `required`
  - `preferred`
  - `responsibilities`

### 4. ATS compatibility estimate
- `score` — numeric estimate when scoring is implemented and inputs pass validation
- `maximum_score`
- `rubric_version`
- `category_breakdown` — category, weight, points_awarded, evidence, and explanation
- `unknowns`
- `limitations`

Do not emit a score when required inputs are insufficient. The score is a transparent compatibility estimate, not an employer ATS result or hiring probability.

### 5. Match analysis
- `matched_requirements`
- `partially_matched_requirements`
- `missing_requirements`
- `evidence`
- `uncertainties`

### 6. Skill gaps and improvements
- `skill_gaps`
- `priority`
- `recommended_learning_or_project_actions`
- `resume_improvements`

Resume rewrites must preserve the user's actual experience and claims.

### 7. Job opportunities
Include only when live discovery was actually performed:
- `title`
- `employer`
- `location`
- `employment_type` (if provided)
- `salary` (if provided)
- `source_url`
- `retrieved_at` (if provided)
- `match_explanation`
- `verification_status`

Never fabricate missing listing fields.

### 8. Next steps
- prioritized actions;
- questions that would materially improve accuracy;
- relevant limitations or unavailable data.

## General output rules

- Use plain, understandable language.
- Show the basis for scores and recommendations.
- Separate resume facts, user clarifications, tool results, and model interpretation.
- Preserve source links for external job information.
- Do not imply that an unimplemented feature has executed.
