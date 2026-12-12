# Normalized resume data contract

Version 1.0 defines a structured representation for resumes provided as readable plain text (`.txt`) only. It describes data and validation expectations; it does not prescribe an extraction implementation.

This contract does not define PDF, DOCX, image, or OCR extraction. Do not treat those formats as supported input.

## Contract principles

- Every non-null candidate fact is a `Fact` with one or more evidence entries containing the exact supporting source text.
- Mark each fact as `explicit` or `inferred`. An inference must still cite the text that supports it; do not infer missing qualifications or details.
- Give every fact a confidence level. Confidence is a qualitative assessment, not a probability. Explain material uncertainty.
- Mark the source of each evidence entry as either `resume_text` or `user_clarification`. Never present a clarification as something extracted from the resume.
- Preserve wording where exact wording matters, especially names, dates, titles, qualifications, identifiers, and achievement metrics.
- Use `null` for an unknown or unsupported single value and `[]` when no supported collection items were extracted. Neither means the person does not have that information.
- Do not add ATS scores or scoring fields to this contract.

## Top-level structure

```text
ResumeDocument
├── schema_version
├── resume
│   ├── contact_information
│   ├── professional_summary
│   ├── skills[]
│   ├── education[]
│   ├── work_experience[]
│   ├── projects[]
│   ├── certifications[]
│   └── achievements[]
├── user_clarifications[]
└── extraction_metadata
```

### `Fact<T>`

Every populated candidate value uses this shape:

```json
{
  "value": "example value",
  "assertion": "explicit",
  "confidence": "high",
  "uncertainty": null,
  "evidence": [
    {
      "source_type": "resume_text",
      "source_text": "Exact text copied from the submitted resume.",
      "line_start": 1,
      "line_end": 1,
      "clarification_id": null
    }
  ]
}
```

- `value` is the extracted or cautiously inferred value. Preserve source wording when normalization could change meaning.
- `assertion` is `explicit` when the source states the value, or `inferred` when the value is a cautious interpretation of cited text.
- `confidence` is `high`, `medium`, or `low`. Use lower confidence when the text is ambiguous, incomplete, or difficult to associate with a field.
- `uncertainty` is `null` when no material uncertainty remains; otherwise, briefly explain it. Medium- and low-confidence facts must explain their uncertainty.
- `evidence` is non-empty for every non-null fact. Include every source excerpt needed to support the value.
- `source_text` is an exact excerpt, not a paraphrase. For resume evidence, line numbers are 1-based and inclusive when available. They may be `null` if the extractor cannot reliably retain line positions.
- For `resume_text`, set `clarification_id` to `null`. For `user_clarification`, set line numbers to `null` and use the matching clarification ID.

A missing or unsupported value is represented as `null`, not as a `Fact` with an invented value or empty evidence. Each fact may cite multiple evidence entries.

### User clarifications

`user_clarifications` contains the user's clarification statements separately from resume text:

```json
{
  "id": "clarification-1",
  "text": "The exact clarification as provided by the user."
}
```

When a clarification supplies or changes a resume field, the corresponding fact must cite it with `source_type: "user_clarification"` and its `clarification_id`. Keep the clarification's wording distinct from resume evidence. If resume text and a clarification conflict, do not silently overwrite or merge them: leave the affected value unresolved (`null`) and add a warning unless the user clearly resolves the conflict.

## Resume fields

All scalar values below are `Fact<T>` or `null` unless specified otherwise. Collection members are objects whose populated scalar fields follow the same `Fact<T>` rule.

### Contact information

`resume.contact_information` contains:

- `full_name`, `email`, `phone`, and `location`
- `linkedin_url` and `portfolio_url`
- `other_urls`: an array of supported URL facts

Do not guess a name, location, email, phone number, or profile URL from context.

### Professional summary

`resume.professional_summary` is a `Fact<string>` or `null`. Preserve a resume's own summary wording as explicit. A newly synthesized summary is inferred and must cite the source statements it summarizes.

### Skills

Each item in `resume.skills` contains:

- `name`
- `category`
- `proficiency`
- `years_experience`

`name` is required for a skill item; the other fields may be `null`. Do not infer proficiency or years of experience from a skill name, job title, or seniority.

### Education

Each item in `resume.education` contains:

- `institution`
- `degree`
- `field_of_study`
- `start_date` and `end_date`
- `location`
- `status`

Keep dates as strings in the wording supported by the source (for example, `"2021"` or `"September 2021"`). Do not fill missing months, days, or years. Only set a status such as `"in progress"` when the source supports it.

### Work experience

Each item in `resume.work_experience` contains:

- `id`: a document-local structural identifier such as `"experience-1"`; it is not a candidate fact.
- `employer`, `job_title`, and `location`
- `start_date` and `end_date`
- `is_current`
- `responsibilities`: an array of `Fact<string>` statements

Retain the original date wording. Set `is_current` only when the resume or a clarification explicitly indicates current employment. If an end date is absent, use `null`; do not assume the role is current.

### Projects

Each item in `resume.projects` contains:

- `id`: a document-local structural identifier such as `"project-1"`; it is not a candidate fact.
- `name`, `role`, and `description`
- `start_date` and `end_date`
- `technologies`: an array of `Fact<string>` values

Do not assign a role, date, or technology that the source does not identify.

### Certifications

Each item in `resume.certifications` contains:

- `name` and `issuing_organization`
- `issue_date` and `expiry_date`
- `credential_id` and `credential_url`

Each field may be `null` when unsupported. Do not imply that a certification is current or verified unless the source supports that claim.

### Achievements

Each item in `resume.achievements` contains:

- `description`
- `date`
- `related_experience_id`: a structural reference to a work-experience item, or `null` if no supported relationship is clear

Keep metrics, quantities, and outcomes exactly as stated. Do not calculate or embellish an achievement.

## Extraction metadata

`extraction_metadata` contains:

- `input_format`: `"txt"` for this version.
- `extraction_status`: `complete`, `partial`, or `failed`.
- `validation_status`: `not_run`, `valid`, `valid_with_warnings`, or `invalid`.
- `warnings`: an array of `{ "code": string, "message": string }` items for uncertainty, missing optional details, conflicts, or partial extraction.
- `validation_errors`: an array of `{ "code": string, "message": string }` items for violations that make the document invalid.

`complete` means the readable input was processed to the extent supported by its contents; it does not mean every optional resume field is present. Use `partial` if only part of the text could be processed reliably, and `failed` if no reliable extraction was possible. A document with warnings but no contract violations may be `valid_with_warnings`. Any validation error requires `invalid`.

Do not store the full resume text in metadata. Retain the exact source excerpts attached to facts instead.

## Validation rules

1. The input must be readable plain text. This version does not accept or extract PDF, DOCX, image, or OCR content.
2. The document must contain the top-level keys and types shown in this contract. Collection fields must be arrays; absent collection items use `[]`.
3. Every non-null candidate fact must have a valid `assertion`, a confidence level, at least one evidence entry, and source text that supports its value.
4. `resume_text` evidence must quote the submitted resume. `user_clarification` evidence must quote a clarification and reference its matching ID.
5. Inferred facts must be labeled `inferred`, supported by cited text, and limited to cautious interpretations. Do not use inference to fill missing dates, credentials, employers, skills, or achievements.
6. Medium- and low-confidence facts require a non-null uncertainty explanation. Material unresolved ambiguity must also produce a warning.
7. Dates remain source-backed strings. Invalid or ambiguous dates are not silently normalized; preserve their source text, leave an unresolvable value `null`, and add a warning.
8. Structural IDs must be unique within their collection. A non-null `related_experience_id` must refer to an existing work-experience ID.
9. A clarification that contradicts resume text must not silently replace it. Leave the conflicting value `null` and record a warning until the user resolves it.
10. `validation_errors` must explain malformed structure, invalid value types, missing evidence, unsupported input format, or broken structural references. Set `validation_status` to `invalid` when any validation error exists.

## Malformed-input handling

- For empty or whitespace-only input, return no candidate facts, set `extraction_status` to `failed`, set `validation_status` to `invalid`, and record an explanatory validation error.
- For unreadable, unsupported, or incorrectly decoded input, do not guess or silently treat it as TXT. Leave candidate collections empty (and single fields `null`), set extraction to `failed`, and explain the issue in metadata.
- If only some sections are readable, keep only reliably supported facts, mark extraction `partial`, and add warnings describing what could not be resolved.
- If text is duplicated, conflicting, or too ambiguous to map reliably, do not deduplicate or choose a preferred claim without evidence. Preserve distinct supported items where appropriate; otherwise leave the affected field `null` and add a warning.
- Never fabricate a replacement value to make a document pass validation. Validation reports data quality; it does not repair resume content.

## Complete illustrative JSON example

The following fictional example is complete for this contract. `example.com` and the fictional candidate details are illustrative only.

```json
{
  "schema_version": "1.0",
  "resume": {
    "contact_information": {
      "full_name": {
        "value": "Maya Chen",
        "assertion": "explicit",
        "confidence": "high",
        "uncertainty": null,
        "evidence": [
          {
            "source_type": "resume_text",
            "source_text": "Maya Chen",
            "line_start": 1,
            "line_end": 1,
            "clarification_id": null
          }
        ]
      },
      "email": {
        "value": "maya.chen@example.com",
        "assertion": "explicit",
        "confidence": "high",
        "uncertainty": null,
        "evidence": [
          {
            "source_type": "resume_text",
            "source_text": "maya.chen@example.com",
            "line_start": 2,
            "line_end": 2,
            "clarification_id": null
          }
        ]
      },
      "phone": null,
      "location": null,
      "linkedin_url": {
        "value": "https://www.linkedin.com/in/maya-chen-example",
        "assertion": "explicit",
        "confidence": "high",
        "uncertainty": null,
        "evidence": [
          {
            "source_type": "resume_text",
            "source_text": "https://www.linkedin.com/in/maya-chen-example",
            "line_start": 3,
            "line_end": 3,
            "clarification_id": null
          }
        ]
      },
      "portfolio_url": {
        "value": "https://maya-chen.example.com",
        "assertion": "explicit",
        "confidence": "high",
        "uncertainty": null,
        "evidence": [
          {
            "source_type": "user_clarification",
            "source_text": "My portfolio is https://maya-chen.example.com.",
            "line_start": null,
            "line_end": null,
            "clarification_id": "clarification-1"
          }
        ]
      },
      "other_urls": []
    },
    "professional_summary": {
      "value": "Data analyst with experience building sales dashboards and automating monthly reports.",
      "assertion": "inferred",
      "confidence": "medium",
      "uncertainty": "This concise summary combines two resume statements; it is not a verbatim resume summary.",
      "evidence": [
        {
          "source_type": "resume_text",
          "source_text": "Built sales dashboards for regional teams.",
          "line_start": 12,
          "line_end": 12,
          "clarification_id": null
        },
        {
          "source_type": "resume_text",
          "source_text": "Automated monthly reporting using Python.",
          "line_start": 13,
          "line_end": 13,
          "clarification_id": null
        }
      ]
    },
    "skills": [
      {
        "name": {
          "value": "Python",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "Skills: Python, SQL, Tableau",
              "line_start": 5,
              "line_end": 5,
              "clarification_id": null
            }
          ]
        },
        "category": null,
        "proficiency": null,
        "years_experience": null
      },
      {
        "name": {
          "value": "SQL",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "Skills: Python, SQL, Tableau",
              "line_start": 5,
              "line_end": 5,
              "clarification_id": null
            }
          ]
        },
        "category": null,
        "proficiency": null,
        "years_experience": null
      },
      {
        "name": {
          "value": "Tableau",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "Skills: Python, SQL, Tableau",
              "line_start": 5,
              "line_end": 5,
              "clarification_id": null
            }
          ]
        },
        "category": null,
        "proficiency": null,
        "years_experience": null
      }
    ],
    "education": [
      {
        "institution": {
          "value": "Northstar University",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "B.S. in Statistics, Northstar University, 2020",
              "line_start": 20,
              "line_end": 20,
              "clarification_id": null
            }
          ]
        },
        "degree": {
          "value": "B.S.",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "B.S. in Statistics, Northstar University, 2020",
              "line_start": 20,
              "line_end": 20,
              "clarification_id": null
            }
          ]
        },
        "field_of_study": {
          "value": "Statistics",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "B.S. in Statistics, Northstar University, 2020",
              "line_start": 20,
              "line_end": 20,
              "clarification_id": null
            }
          ]
        },
        "start_date": null,
        "end_date": {
          "value": "2020",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "B.S. in Statistics, Northstar University, 2020",
              "line_start": 20,
              "line_end": 20,
              "clarification_id": null
            }
          ]
        },
        "location": null,
        "status": null
      }
    ],
    "work_experience": [
      {
        "id": "experience-1",
        "employer": {
          "value": "Example Analytics",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "Data Analyst, Example Analytics, 2021–2024",
              "line_start": 10,
              "line_end": 10,
              "clarification_id": null
            }
          ]
        },
        "job_title": {
          "value": "Data Analyst",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "Data Analyst, Example Analytics, 2021–2024",
              "line_start": 10,
              "line_end": 10,
              "clarification_id": null
            }
          ]
        },
        "location": null,
        "start_date": {
          "value": "2021",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "Data Analyst, Example Analytics, 2021–2024",
              "line_start": 10,
              "line_end": 10,
              "clarification_id": null
            }
          ]
        },
        "end_date": {
          "value": "2024",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "Data Analyst, Example Analytics, 2021–2024",
              "line_start": 10,
              "line_end": 10,
              "clarification_id": null
            }
          ]
        },
        "is_current": null,
        "responsibilities": [
          {
            "value": "Built sales dashboards for regional teams.",
            "assertion": "explicit",
            "confidence": "high",
            "uncertainty": null,
            "evidence": [
              {
                "source_type": "resume_text",
                "source_text": "Built sales dashboards for regional teams.",
                "line_start": 12,
                "line_end": 12,
                "clarification_id": null
              }
            ]
          },
          {
            "value": "Automated monthly reporting using Python.",
            "assertion": "explicit",
            "confidence": "high",
            "uncertainty": null,
            "evidence": [
              {
                "source_type": "resume_text",
                "source_text": "Automated monthly reporting using Python.",
                "line_start": 13,
                "line_end": 13,
                "clarification_id": null
              }
            ]
          }
        ]
      }
    ],
    "projects": [
      {
        "id": "project-1",
        "name": {
          "value": "Sales Trend Dashboard",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "Sales Trend Dashboard — Created an interactive Tableau dashboard for quarterly sales trends.",
              "line_start": 16,
              "line_end": 16,
              "clarification_id": null
            }
          ]
        },
        "role": null,
        "description": {
          "value": "Created an interactive Tableau dashboard for quarterly sales trends.",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "Sales Trend Dashboard — Created an interactive Tableau dashboard for quarterly sales trends.",
              "line_start": 16,
              "line_end": 16,
              "clarification_id": null
            }
          ]
        },
        "start_date": null,
        "end_date": null,
        "technologies": [
          {
            "value": "Tableau",
            "assertion": "explicit",
            "confidence": "high",
            "uncertainty": null,
            "evidence": [
              {
                "source_type": "resume_text",
                "source_text": "Sales Trend Dashboard — Created an interactive Tableau dashboard for quarterly sales trends.",
                "line_start": 16,
                "line_end": 16,
                "clarification_id": null
              }
            ]
          }
        ]
      }
    ],
    "certifications": [
      {
        "name": {
          "value": "Google Data Analytics Professional Certificate",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "Google Data Analytics Professional Certificate, Google, 2022",
              "line_start": 22,
              "line_end": 22,
              "clarification_id": null
            }
          ]
        },
        "issuing_organization": {
          "value": "Google",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "Google Data Analytics Professional Certificate, Google, 2022",
              "line_start": 22,
              "line_end": 22,
              "clarification_id": null
            }
          ]
        },
        "issue_date": {
          "value": "2022",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "Google Data Analytics Professional Certificate, Google, 2022",
              "line_start": 22,
              "line_end": 22,
              "clarification_id": null
            }
          ]
        },
        "expiry_date": null,
        "credential_id": null,
        "credential_url": null
      }
    ],
    "achievements": [
      {
        "description": {
          "value": "Reduced monthly report preparation time by 30%.",
          "assertion": "explicit",
          "confidence": "high",
          "uncertainty": null,
          "evidence": [
            {
              "source_type": "resume_text",
              "source_text": "Reduced monthly report preparation time by 30%.",
              "line_start": 14,
              "line_end": 14,
              "clarification_id": null
            }
          ]
        },
        "date": null,
        "related_experience_id": "experience-1"
      }
    ]
  },
  "user_clarifications": [
    {
      "id": "clarification-1",
      "text": "My portfolio is https://maya-chen.example.com."
    }
  ],
  "extraction_metadata": {
    "input_format": "txt",
    "extraction_status": "complete",
    "validation_status": "valid_with_warnings",
    "warnings": [
      {
        "code": "optional_location_not_found",
        "message": "No location was stated; all location fields remain null."
      }
    ],
    "validation_errors": []
  }
}
```
