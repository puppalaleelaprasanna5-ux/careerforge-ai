#!/usr/bin/env python3
"""Validate caller-supplied CareerForge recommendations and build a report.

Read one UTF-8 JSON request from stdin and write one JSON response to stdout.
This program validates structure and provenance; it does not generate
recommendations or verify semantic truth.
"""

import copy
import json
import math
import re
import sys
from datetime import datetime


CONTRACT_VERSION = "careerforge-career-recommendations-1.0-proposed"
RESUME_SCHEMA_VERSION = "1.0"
JOB_CONTRACT_VERSION = "careerforge-job-analysis-1.0-proposed"
MATCH_CONTRACT_VERSION = "careerforge-resume-matching-1.0-proposed"
RUBRIC_VERSION = "careerforge-ats-1.0-proposed"
JOB_DIMENSIONS = (
    "required_skills",
    "preferred_skills",
    "relevant_experience",
    "responsibilities",
    "education_certifications",
    "contextual_keywords",
)
BASE_WEIGHTS = {
    "required_skills": 35.0,
    "preferred_skills": 10.0,
    "relevant_experience": 20.0,
    "responsibilities": 15.0,
    "education_certifications": 10.0,
    "contextual_keywords": 10.0,
}
REQUEST_KEYS = {
    "contract_version", "generated_at", "resume_text", "resume_document",
    "job_description", "job_analysis", "resume_matching_result",
    "ats_scoring_result", "recommendation_proposals",
}
REPORT_KEYS = {
    "report_title", "generated_at", "input_sources",
    "candidate_profile_summary", "target_role_summary", "matching_status",
    "matching_findings", "skill_and_keyword_gaps",
    "upstream_unresolved_items", "ats_compatibility", "resume_corrections",
    "wording_improvements", "learning_recommendations", "limitations",
    "unresolved_questions", "actionable_next_steps",
}
ENVELOPE_KEYS = {
    "contract_version", "status", "report", "input_errors", "refusal_reasons",
}
RESUME_ROOT_KEYS = {
    "schema_version", "resume", "user_clarifications", "extraction_metadata",
}
RESUME_KEYS = {
    "contact_information", "professional_summary", "skills", "education",
    "work_experience", "projects", "certifications", "achievements",
}
CONTACT_KEYS = {
    "full_name", "email", "phone", "location", "linkedin_url",
    "portfolio_url", "other_urls",
}
RECORD_KEYS = {
    "skills": {"name", "category", "proficiency", "years_experience"},
    "education": {
        "institution", "degree", "field_of_study", "start_date", "end_date",
        "location", "status",
    },
    "work_experience": {
        "id", "employer", "job_title", "location", "start_date", "end_date",
        "is_current", "responsibilities",
    },
    "projects": {
        "id", "name", "role", "description", "start_date", "end_date",
        "technologies",
    },
    "certifications": {
        "name", "issuing_organization", "issue_date", "expiry_date",
        "credential_id", "credential_url",
    },
    "achievements": {"description", "date", "related_experience_id"},
}
FACT_KEYS = {"value", "assertion", "confidence", "uncertainty", "evidence"}
EVIDENCE_KEYS = {
    "source_type", "source_text", "line_start", "line_end", "clarification_id",
}
META_KEYS = {
    "input_format", "extraction_status", "validation_status", "warnings",
    "validation_errors",
}
JOB_ANALYSIS_KEYS = {
    "contract_version", "status", "source", "job_description", "job",
    "criteria", "unresolved_items", "limitations",
}
JOB_KEYS = {
    "role_title", "company", "location", "employment_type",
    "experience_requirements", "education_requirements", "responsibilities",
    "required_skills", "preferred_skills", "other_relevant_criteria",
}
CRITERION_KEYS = {
    "id", "dimension", "requirement", "requirement_status", "hard_gate",
    "job_evidence", "match_rating", "explanation", "resume_evidence",
}
RESUME_REF_KEYS = {"fact_path", "evidence_index"}
JOB_EVIDENCE_KEYS = {"source_text", "line_start", "line_end"}
CLARIFICATION_REF_KEYS = {"clarification_id", "source_text"}
MATCH_KEYS = {
    "contract_version", "status", "job_description", "criteria",
    "evidence_details", "gap_findings", "unresolved_items", "limitations",
    "scorer_request",
}
GAP_KEYS = {
    "criterion_id", "gap_type", "description", "job_evidence",
    "resume_observations", "clarification_evidence",
}
OBSERVATION_KEYS = {"fact_path", "evidence_index", "role"}
MATCH_UNRESOLVED_KEYS = {
    "code", "message", "criterion_ids", "job_evidence",
    "resume_observations", "clarification_evidence",
}
SCORER_REQUEST_REQUIRED = {
    "resume_text", "resume_document", "job_description", "criteria",
}
SCORER_REQUEST_OPTIONAL = {"warnings_reviewed", "warning_review_note"}
SCORING_RESULT_KEYS = {
    "rubric_version", "status", "score", "maximum_score",
    "uncapped_score_unrounded", "uncapped_score",
    "assessable_coverage_percent", "required_skill_coverage_percent",
    "dimension_breakdown", "criteria", "applied_cap", "refusal_reasons",
    "input_errors", "limitations",
}
SCORE_CRITERION_KEYS = {
    "id", "dimension", "requirement", "requirement_status", "hard_gate",
    "match_rating", "explanation", "allocated_weight", "points_awarded",
    "job_evidence", "resume_evidence",
}
SCORE_EVIDENCE_KEYS = {
    "fact_path", "value", "assertion", "confidence", "evidence",
}
DIMENSION_ROW_KEYS = {
    "dimension", "base_weight", "active_weight", "criterion_count",
    "assessable_count", "points_awarded",
}
ERROR_ITEM_KEYS = {"code", "message"}
PROPOSAL_KEYS = {
    "candidate_profile_summary", "resume_corrections",
    "wording_improvements", "learning_recommendations",
    "unresolved_questions", "limitations", "actionable_next_steps",
}
PROFILE_SUMMARY_KEYS = {"text", "resume_evidence"}
CORRECTION_KEYS = {
    "id", "change_kind", "field_path", "current_value", "proposed_value",
    "summary", "resume_evidence", "clarification_evidence", "criterion_ids",
    "priority",
}
WORDING_KEYS = {
    "id", "resume_evidence", "criterion_ids", "suggested_text", "rationale",
    "priority",
}
LEARNING_KEYS = {
    "id", "criterion_id", "gap_type", "target", "action_mode", "suggestion",
    "job_evidence", "resume_evidence", "clarification_evidence", "priority",
}
QUESTION_KEYS = {
    "id", "question", "reason", "criterion_ids", "resume_evidence",
    "job_evidence", "clarification_evidence",
}
NEXT_STEP_KEYS = {
    "id", "rank", "action", "recommendation_ids",
    "unresolved_question_ids",
}
PRIORITY_KEYS = {
    "urgency", "role_relevance", "feasibility", "rank", "rationale",
}
ATS_REPORT_KEYS = {
    "status", "score", "maximum_score", "rubric_version",
    "uncapped_score_unrounded", "uncapped_score",
    "assessable_coverage_percent", "required_skill_coverage_percent",
    "applied_cap", "dimension_breakdown", "refusal_reasons", "input_errors",
    "limitations",
}
LIMITATIONS = [
    "Structural and provenance checks do not verify the semantic truth of caller/agent judgments.",
    "Resume corrections and wording suggestions require candidate review; they are not applied automatically.",
]


class ContractError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class ResumeRefusal(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def _fail(code, message):
    raise ContractError(code, message)


def _allowed(value, choices):
    return isinstance(value, str) and value in choices


def _object(value, keys, label):
    if not isinstance(value, dict) or set(value) != set(keys):
        _fail("invalid_" + label, label + " has missing, extra, or invalid fields.")
    return value


def _array(value, label):
    if not isinstance(value, list):
        _fail("invalid_" + label, label + " must be an array.")
    return value


def _string(value, label, empty=False):
    if not isinstance(value, str) or (not empty and not value.strip()):
        _fail("invalid_" + label, label + " must be " + ("a string" if empty else "non-empty text") + ".")
    return value


def _integer(value, label, minimum=None):
    if not isinstance(value, int) or isinstance(value, bool):
        _fail("invalid_" + label, label + " must be an integer.")
    if minimum is not None and value < minimum:
        _fail("invalid_" + label, label + " is below its minimum.")
    return value


def _number(value, label, minimum=None, maximum=None, nullable=False):
    if nullable and value is None:
        return None
    if type(value) not in (int, float) or (
        isinstance(value, float) and not math.isfinite(value)
    ):
        _fail("invalid_" + label, label + " must be a finite number.")
    if minimum is not None and value < minimum:
        _fail("invalid_" + label, label + " is below its minimum.")
    if maximum is not None and value > maximum:
        _fail("invalid_" + label, label + " exceeds its maximum.")
    return value


def _string_array(value, label):
    items = _array(value, label)
    for index, item in enumerate(items):
        _string(item, label + "[" + str(index) + "]")
    return items


def _error_item(item, label):
    _object(item, ERROR_ITEM_KEYS, label)
    _string(item["code"], label + ".code")
    _string(item["message"], label + ".message")


def _utc_timestamp(value):
    if value is None:
        return
    _string(value, "generated_at")
    if not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|\+00:00)",
        value,
    ):
        _fail("invalid_generated_at", "generated_at must be a UTC RFC 3339 timestamp or null.")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    except ValueError:
        _fail("invalid_generated_at", "generated_at must be a valid UTC RFC 3339 timestamp or null.")
    if parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 0:
        _fail("invalid_generated_at", "generated_at must use UTC.")


def _source_line_slice(source, start, end):
    lines = source.splitlines(keepends=True)
    if end > len(lines):
        return None
    return "".join(lines[start - 1:end])


def _line_excerpt(evidence, source, label):
    _object(evidence, JOB_EVIDENCE_KEYS, label)
    quote = _string(evidence["source_text"], label + ".source_text")
    start, end = evidence["line_start"], evidence["line_end"]
    if quote not in source:
        _fail("unsupported_job_evidence", label + " is not an exact excerpt from the original job description.")
    if (start is None) != (end is None):
        _fail("invalid_job_evidence_lines", label + " line positions must both be null or integers.")
    if start is not None:
        _integer(start, label + ".line_start", 1)
        _integer(end, label + ".line_end", start)
        excerpt_lines = _source_line_slice(source, start, end)
        if excerpt_lines is None or quote not in excerpt_lines:
            _fail("invalid_job_evidence_lines", label + " line positions do not support the exact excerpt.")
    return evidence


def _resume_evidence(item, resume_text, clarification_map, label):
    _object(item, EVIDENCE_KEYS, label)
    quote = _string(item["source_text"], label + ".source_text")
    source_type = item["source_type"]
    start, end = item["line_start"], item["line_end"]
    clarification_id = item["clarification_id"]
    if source_type == "resume_text":
        if clarification_id is not None or quote not in resume_text:
            _fail("unsupported_resume_evidence", label + " does not resolve to the original resume text.")
        if (start is None) != (end is None):
            _fail("invalid_resume_evidence_lines", label + " line positions must both be null or integers.")
        if start is not None:
            _integer(start, label + ".line_start", 1)
            _integer(end, label + ".line_end", start)
            excerpt_lines = _source_line_slice(resume_text, start, end)
            if excerpt_lines is None or quote not in excerpt_lines:
                _fail("invalid_resume_evidence_lines", label + " line positions do not support the exact excerpt.")
    elif source_type == "user_clarification":
        if start is not None or end is not None:
            _fail("invalid_clarification_lines", label + " clarification evidence must have null line positions.")
        _string(clarification_id, label + ".clarification_id")
        if clarification_id not in clarification_map or quote not in clarification_map[clarification_id]:
            _fail("unsupported_clarification_evidence", label + " does not resolve to the cited clarification.")
    else:
        _fail("invalid_resume_evidence_source", label + " has an unsupported source_type.")
    return item


def _explicit_fact_supported(value, evidence, path):
    source = "\n".join(item["source_text"] for item in evidence)
    if isinstance(value, str):
        start = r"(?<!\w)" if value[:1].isalnum() else ""
        end = r"(?!\w)" if value[-1:].isalnum() else ""
        return re.search(start + re.escape(value) + end, source, re.I) is not None
    if isinstance(value, bool):
        if value:
            return bool(re.search(r"\b(?:present|current|currently|now)\b", source, re.I))
        return bool(re.search(
            r"\b(?:not\s+current|former|ended|left|false)\b", source, re.I
        ))
    variants = {str(value)}
    if isinstance(value, float) and value.is_integer():
        variants.add(str(int(value)))
    if "years_experience" in path:
        return any(
            re.search(
                r"(?<![\w.])" + re.escape(token)
                + r"(?:\s*\+)?\s*(?:years?|yrs?)\b",
                source, re.I,
            )
            for token in variants
        )
    return any(
        re.search(r"(?<![\w.])" + re.escape(token) + r"(?![\w.])", source, re.I)
        for token in variants
    )


def _fact(value, path, expected, resume_text, clarification_map, fact_fields, facts):
    fact_fields[path] = value
    if value is None:
        return
    _object(value, FACT_KEYS, "resume_fact")
    fact_value = value["value"]
    allowed = expected if isinstance(expected, tuple) else (expected,)
    if type(fact_value) not in allowed:
        _fail("invalid_resume_fact_value", path + " has an unsupported value type.")
    if isinstance(fact_value, str) and not fact_value.strip():
        _fail("invalid_resume_fact_value", path + " must not have an empty value.")
    if isinstance(fact_value, float) and not math.isfinite(fact_value):
        _fail("invalid_resume_fact_value", path + " must be finite.")
    if not _allowed(value["assertion"], {"explicit", "inferred"}):
        _fail("invalid_resume_assertion", path + " has an unsupported assertion.")
    if not _allowed(value["confidence"], {"high", "medium", "low"}):
        _fail("invalid_resume_confidence", path + " has an unsupported confidence.")
    uncertainty = value["uncertainty"]
    if uncertainty is not None and not isinstance(uncertainty, str):
        _fail("invalid_resume_uncertainty", path + " uncertainty must be text or null.")
    if value["confidence"] in {"medium", "low"} and (
        not isinstance(uncertainty, str) or not uncertainty.strip()
    ):
        _fail("missing_resume_uncertainty", path + " requires an uncertainty explanation.")
    evidence = _array(value["evidence"], path + ".evidence")
    if not evidence:
        _fail("missing_resume_evidence", path + " requires at least one evidence item.")
    for index, item in enumerate(evidence):
        _resume_evidence(
            item, resume_text, clarification_map,
            path + ".evidence[" + str(index) + "]",
        )
    if value["assertion"] == "explicit" and not _explicit_fact_supported(
        fact_value, evidence, path
    ):
        _fail("unsupported_resume_fact_value", path + " explicit value is not supported by its cited text.")
    facts[path] = value


def _validate_resume(resume_text, document):
    _object(document, RESUME_ROOT_KEYS, "resume_document")
    if document["schema_version"] != RESUME_SCHEMA_VERSION:
        _fail("unsupported_resume_schema", "Only ResumeDocument schema version 1.0 is supported.")
    if not isinstance(resume_text, str) or not resume_text.strip() or "\x00" in resume_text:
        _fail("invalid_resume_text", "Original readable resume text must be non-empty text without NUL characters.")

    clarification_map = {}
    for index, item in enumerate(_array(document["user_clarifications"], "user_clarifications")):
        label = "user_clarifications[" + str(index) + "]"
        _object(item, {"id", "text"}, "clarification")
        identifier = _string(item["id"], label + ".id")
        text = _string(item["text"], label + ".text")
        if identifier in clarification_map:
            _fail("duplicate_clarification_id", "Clarification IDs must be unique.")
        clarification_map[identifier] = text

    resume = _object(document["resume"], RESUME_KEYS, "resume")
    fact_fields, facts = {}, {}

    contact = _object(resume["contact_information"], CONTACT_KEYS, "contact_information")
    for key in ("full_name", "email", "phone", "location", "linkedin_url", "portfolio_url"):
        _fact(contact[key], "resume.contact_information." + key, str,
              resume_text, clarification_map, fact_fields, facts)
    other_urls = _array(contact["other_urls"], "contact_information.other_urls")
    for index, item in enumerate(other_urls):
        _fact(item, "resume.contact_information.other_urls[" + str(index) + "]",
              str, resume_text, clarification_map, fact_fields, facts)
    _fact(resume["professional_summary"], "resume.professional_summary", str,
          resume_text, clarification_map, fact_fields, facts)

    structural_ids = {"work_experience": set(), "projects": set()}
    for section, keys in RECORD_KEYS.items():
        records = _array(resume[section], "resume." + section)
        for index, record in enumerate(records):
            path = "resume." + section + "[" + str(index) + "]"
            _object(record, keys, section + "_record")
            if section in structural_ids:
                identifier = _string(record["id"], path + ".id")
                if identifier in structural_ids[section]:
                    _fail("duplicate_structural_id", path + ".id must be unique in its collection.")
                structural_ids[section].add(identifier)
            for key, item in record.items():
                item_path = path + "." + key
                if key in {"id", "related_experience_id"}:
                    continue
                if key in {"responsibilities", "technologies"}:
                    for child_index, child in enumerate(_array(item, item_path)):
                        _fact(child, item_path + "[" + str(child_index) + "]", str,
                              resume_text, clarification_map, fact_fields, facts)
                elif key == "years_experience":
                    _fact(item, item_path, (int, float), resume_text,
                          clarification_map, fact_fields, facts)
                elif key == "is_current":
                    _fact(item, item_path, bool, resume_text,
                          clarification_map, fact_fields, facts)
                else:
                    _fact(item, item_path, str, resume_text,
                          clarification_map, fact_fields, facts)
            if section == "skills" and record["name"] is None:
                _fail("missing_skill_name", path + ".name is required.")

    work_ids = structural_ids["work_experience"]
    for index, item in enumerate(resume["achievements"]):
        related = item["related_experience_id"]
        if related is not None and (
            not isinstance(related, str) or related not in work_ids
        ):
            _fail("invalid_structural_reference", "Achievement references an unknown work experience ID.")

    metadata = _object(document["extraction_metadata"], META_KEYS, "resume_metadata")
    if metadata["input_format"] != "txt":
        raise ResumeRefusal("unsupported_resume_format", "Only TXT resume documents are eligible.")
    warnings = _array(metadata["warnings"], "resume_warnings")
    errors = _array(metadata["validation_errors"], "resume_validation_errors")
    for name, items in (("warnings", warnings), ("validation_errors", errors)):
        for index, item in enumerate(items):
            _object(item, ERROR_ITEM_KEYS, "resume_" + name)
            _string(item["code"], name + "[" + str(index) + "].code", empty=True)
            _string(item["message"], name + "[" + str(index) + "].message", empty=True)
    extraction = metadata["extraction_status"]
    validation = metadata["validation_status"]
    if not _allowed(extraction, {"complete", "partial", "failed"}):
        _fail("invalid_extraction_status", "Resume extraction_status is invalid.")
    if not _allowed(validation, {"not_run", "valid", "valid_with_warnings", "invalid"}):
        _fail("invalid_validation_status", "Resume validation_status is invalid.")
    if errors or validation in {"not_run", "invalid"}:
        raise ResumeRefusal("resume_not_valid", "Resume validation failed or has not been completed.")
    if extraction != "complete":
        raise ResumeRefusal("unreliable_resume", "Resume extraction is partial or failed.")
    if validation == "valid_with_warnings" and not warnings:
        _fail("inconsistent_resume_warnings", "valid_with_warnings requires at least one warning.")
    if validation == "valid" and warnings:
        _fail("inconsistent_resume_warnings", "Resume warnings require valid_with_warnings.")
    return facts, fact_fields, clarification_map, warnings


def _resume_reference(item, facts, label):
    _object(item, RESUME_REF_KEYS, "resume_reference")
    path = item["fact_path"]
    if not isinstance(path, str) or path not in facts:
        _fail("invalid_resume_reference", label + " does not resolve to a non-null validated Fact.")
    index = _integer(item["evidence_index"], label + ".evidence_index", 0)
    if index >= len(facts[path]["evidence"]):
        _fail("invalid_resume_reference", label + " evidence_index is out of range.")
    return item


def _clarification_reference(item, clarification_map, label):
    _object(item, CLARIFICATION_REF_KEYS, "clarification_reference")
    identifier = _string(item["clarification_id"], label + ".clarification_id")
    quote = _string(item["source_text"], label + ".source_text")
    if identifier not in clarification_map or quote not in clarification_map[identifier]:
        _fail("invalid_clarification_reference", label + " does not resolve to the cited clarification.")
    return item


def _job_field(value, source, label):
    if value is None:
        return
    _object(value, {"value", "job_evidence"}, "job_field")
    field_value = _string(value["value"], label + ".value")
    evidence = _array(value["job_evidence"], label + ".job_evidence")
    if not evidence:
        _fail("missing_job_field_evidence", label + " requires job evidence.")
    for index, item in enumerate(evidence):
        _line_excerpt(item, source, label + ".job_evidence[" + str(index) + "]")
    if not any(field_value.casefold() in item["source_text"].casefold() for item in evidence):
        _fail("unsupported_job_field", label + ".value is not stated in its cited evidence.")


def _criterion_base(item, source, label, expected_unmatched=False):
    _object(item, CRITERION_KEYS, "job_criterion")
    identifier = _string(item["id"], label + ".id")
    dimension = item["dimension"]
    if not _allowed(dimension, JOB_DIMENSIONS):
        _fail("invalid_dimension", label + " has an unsupported dimension.")
    requirement = _string(item["requirement"], label + ".requirement")
    status = item["requirement_status"]
    if not _allowed(status, {"required", "preferred", "other"}):
        _fail("invalid_requirement_status", label + " has an unsupported requirement_status.")
    if dimension == "required_skills" and status != "required":
        _fail("invalid_requirement_status", label + " required_skills must have required status.")
    if dimension == "preferred_skills" and status != "preferred":
        _fail("invalid_requirement_status", label + " preferred_skills must have preferred status.")
    if type(item["hard_gate"]) is not bool or (item["hard_gate"] and status != "required"):
        _fail("invalid_hard_gate", label + " has an invalid hard_gate flag.")
    evidence = _array(item["job_evidence"], label + ".job_evidence")
    if not evidence:
        _fail("missing_job_evidence", label + " requires exact job evidence.")
    for index, ev in enumerate(evidence):
        _line_excerpt(ev, source, label + ".job_evidence[" + str(index) + "]")
    normalized = re.sub(r"\s+", " ", requirement.casefold()).strip().rstrip(" .")
    if not any(
        normalized in re.sub(r"\s+", " ", ev["source_text"].casefold()).strip().rstrip(" .")
        for ev in evidence
    ):
        _fail("unsupported_job_requirement", label + " requirement is not present in its job evidence.")
    if expected_unmatched:
        if item["match_rating"] is not None or item["resume_evidence"] != []:
            _fail("criterion_already_matched", label + " Phase 5.1 criterion must be unassessed.")
        _string(item["explanation"], label + ".explanation")
    return identifier


def _validate_job_analysis(analysis, job_description):
    _object(analysis, JOB_ANALYSIS_KEYS, "job_analysis")
    if analysis["contract_version"] != JOB_CONTRACT_VERSION:
        _fail("unsupported_job_analysis_version", "Unsupported Phase 5.1 contract version.")
    if analysis["job_description"] != job_description:
        _fail("job_description_mismatch", "Job analysis must preserve the exact original job-description string.")
    status = analysis["status"]
    if not _allowed(status, {"ready_for_matching", "needs_clarification", "refused"}):
        _fail("invalid_job_analysis_status", "Job analysis has an unsupported status.")
    source = _object(analysis["source"], {"type", "completeness"}, "job_source")
    if source["type"] != "user_provided_text" or not _allowed(source["completeness"], {
        "complete", "incomplete", "unknown",
    }):
        _fail("invalid_job_source", "Job-analysis source metadata is invalid.")
    _string_array(analysis["limitations"], "job_analysis.limitations")
    job = _object(analysis["job"], JOB_KEYS, "structured_job")
    for field in ("role_title", "company", "location", "employment_type"):
        _job_field(job[field], job_description, "job." + field)

    unresolved = _array(analysis["unresolved_items"], "job_analysis.unresolved_items")
    for index, item in enumerate(unresolved):
        label = "job_analysis.unresolved_items[" + str(index) + "]"
        _object(item, {"code", "message", "job_evidence"}, "job_unresolved_item")
        _string(item["code"], label + ".code", empty=True)
        _string(item["message"], label + ".message", empty=True)
        evidence = _array(item["job_evidence"], label + ".job_evidence")
        for ev_index, ev in enumerate(evidence):
            _line_excerpt(ev, job_description, label + ".job_evidence[" + str(ev_index) + "]")

    criteria = _array(analysis["criteria"], "job_analysis.criteria")
    criterion_map = {}
    for index, item in enumerate(criteria):
        label = "job_analysis.criteria[" + str(index) + "]"
        identifier = _criterion_base(item, job_description, label, True)
        if identifier in criterion_map:
            _fail("duplicate_criterion_id", "Phase 5.1 criterion IDs must be unique.")
        criterion_map[identifier] = item

    references = {identifier: 0 for identifier in criterion_map}
    direct_lists = {
        "required_skills": "required_skills",
        "preferred_skills": "preferred_skills",
        "responsibilities": "responsibilities",
    }
    for field, dimension in direct_lists.items():
        for index, identifier in enumerate(_array(job[field], "job." + field)):
            if not isinstance(identifier, str) or identifier not in criterion_map:
                _fail("invalid_criterion_reference", "job." + field + " contains an unknown criterion ID.")
            if criterion_map[identifier]["dimension"] != dimension:
                _fail("invalid_criterion_reference", "job." + field + " references a criterion in the wrong dimension.")
            references[identifier] += 1

    ref_lists = {
        "experience_requirements": {"relevant_experience"},
        "education_requirements": {"education_certifications"},
        "other_relevant_criteria": set(JOB_DIMENSIONS),
    }
    for field, dimensions in ref_lists.items():
        for index, item in enumerate(_array(job[field], "job." + field)):
            label = "job." + field + "[" + str(index) + "]"
            if not isinstance(item, dict) or not _allowed(item.get("type"), {
                "criterion_reference", "non_scoring_note",
            }):
                _fail("invalid_job_list_item", label + " has an unsupported item type.")
            if item["type"] == "criterion_reference":
                _object(item, {"type", "criterion_id"}, "criterion_reference")
                identifier = _string(item["criterion_id"], label + ".criterion_id")
                if identifier not in criterion_map or criterion_map[identifier]["dimension"] not in dimensions:
                    _fail("invalid_criterion_reference", label + " references an unknown or incompatible criterion.")
                references[identifier] += 1
            else:
                _object(item, {"type", "statement", "job_evidence", "reason"}, "non_scoring_note")
                _string(item["statement"], label + ".statement")
                _string(item["reason"], label + ".reason")
                evidence = _array(item["job_evidence"], label + ".job_evidence")
                if not evidence:
                    _fail("missing_job_note_evidence", label + " requires exact job evidence.")
                for ev_index, ev in enumerate(evidence):
                    _line_excerpt(ev, job_description, label + ".job_evidence[" + str(ev_index) + "]")

    if any(count != 1 for count in references.values()):
        _fail("criterion_reference_count", "Every Phase 5.1 criterion must appear exactly once in the structured job profile.")
    if status == "ready_for_matching":
        if (
            source["completeness"] != "complete"
            or job["role_title"] is None
            or not criteria
            or unresolved
        ):
            _fail("inconsistent_ready_analysis", "ready_for_matching requires one role, usable criteria, complete source, and no unresolved items.")
    elif not unresolved:
        _fail("missing_job_analysis_resolution", "Clarification and refused job analyses require unresolved items.")
    return analysis, criterion_map


def _evidence_atom(reference, facts):
    fact = facts[reference["fact_path"]]
    evidence = fact["evidence"][reference["evidence_index"]]
    if evidence["source_type"] == "user_clarification":
        return "user_clarification", evidence["clarification_id"], evidence["source_text"]
    section = reference["fact_path"].split(".", 2)[1].split("[", 1)[0]
    return "resume_text", section, evidence["source_text"]


def _validate_refs(items, facts, label, rating=None):
    refs = _array(items, label)
    if rating in (1, 0.5) and not refs:
        _fail("missing_match_evidence", label + " is required for a positive match.")
    if rating == 0 and refs:
        _fail("unexpected_match_evidence", label + " must be empty for rating 0.")
    result, seen = [], set()
    for index, item in enumerate(refs):
        ref = _resume_reference(item, facts, label + "[" + str(index) + "]")
        key = (ref["fact_path"], ref["evidence_index"])
        if key in seen:
            _fail("duplicate_resume_reference", label + " contains a duplicate Fact reference.")
        seen.add(key)
        result.append(ref)
    return result


def _validate_rating(value, label):
    if value is None:
        return None
    if type(value) not in (int, float) or value not in (0, 0.5, 1):
        _fail("invalid_match_rating", label + " must be 1, 0.5, 0, or null.")
    return value


def _validate_match_criterion(item, facts, label):
    rating = _validate_rating(item["match_rating"], label + ".match_rating")
    _string(item["explanation"], label + ".explanation")
    refs = _validate_refs(item["resume_evidence"], facts, label + ".resume_evidence", rating)
    for ref in refs:
        fact = facts[ref["fact_path"]]
        if rating == 1 and (
            fact["assertion"] != "explicit" or fact["confidence"] != "high"
        ):
            _fail("unsupported_full_match", label + " full matches require explicit high-confidence Facts.")
        if rating == 0.5 and fact["confidence"] == "low":
            _fail("unsupported_partial_match", label + " low-confidence Facts cannot support a partial match.")
    return rating, refs


def _observation(item, facts, label):
    _object(item, OBSERVATION_KEYS, "resume_observation")
    if not _allowed(item["role"], {"supporting", "non_supporting", "ambiguous"}):
        _fail("invalid_resume_observation", label + " has an unsupported role.")
    ref = _resume_reference(
        {"fact_path": item["fact_path"], "evidence_index": item["evidence_index"]},
        facts, label,
    )
    return dict(ref, role=item["role"])


def _expanded_evidence(ref, facts):
    fact = facts[ref["fact_path"]]
    ev = fact["evidence"][ref["evidence_index"]]
    section = ref["fact_path"].split(".", 2)[1].split("[", 1)[0]
    return {
        "fact_path": ref["fact_path"],
        "section": section,
        "value": fact["value"],
        "assertion": fact["assertion"],
        "confidence": fact["confidence"],
        "uncertainty": fact["uncertainty"],
        "source_type": ev["source_type"],
        "source_text": ev["source_text"],
        "line_start": ev["line_start"],
        "line_end": ev["line_end"],
        "clarification_id": ev["clarification_id"],
    }


def _validate_gap_finding(item, criteria, facts, clarifications, source, label):
    _object(item, GAP_KEYS, "gap_finding")
    identifier = _string(item["criterion_id"], label + ".criterion_id")
    if identifier not in criteria:
        _fail("invalid_gap_criterion", label + " references an unknown criterion.")
    gap_type = item["gap_type"]
    if not _allowed(gap_type, {
        "evidence_gap", "confirmed_skill_gap", "keyword_gap",
        "unassessable_requirement",
    }):
        _fail("invalid_gap_type", label + " has an unsupported gap_type.")
    _string(item["description"], label + ".description")
    criterion = criteria[identifier]
    if item["job_evidence"] != criterion["job_evidence"]:
        _fail("gap_job_evidence_mismatch", label + " must preserve its criterion's exact job evidence.")
    for index, ev in enumerate(_array(item["job_evidence"], label + ".job_evidence")):
        _line_excerpt(ev, source, label + ".job_evidence[" + str(index) + "]")
    rating = criterion["match_rating"]
    if gap_type in {"evidence_gap", "confirmed_skill_gap"} and rating != 0:
        _fail("inconsistent_gap_rating", label + " requires rating 0.")
    if gap_type == "keyword_gap" and rating not in (0.5, 1):
        _fail("inconsistent_gap_rating", label + " requires rating 1 or 0.5.")
    if gap_type == "unassessable_requirement" and rating is not None:
        _fail("inconsistent_gap_rating", label + " requires an unknown rating.")
    observations = []
    for index, observation in enumerate(_array(item["resume_observations"], label + ".resume_observations")):
        obs = _observation(observation, facts, label + ".resume_observations[" + str(index) + "]")
        ref_key = (obs["fact_path"], obs["evidence_index"])
        criterion_refs = {
            (ref["fact_path"], ref["evidence_index"])
            for ref in criterion["resume_evidence"]
        }
        if obs["role"] == "supporting" and rating == 0:
            _fail("invalid_gap_observation", label + " rating 0 cannot have supporting observations.")
        if obs["role"] == "supporting" and rating in (0.5, 1) and ref_key not in criterion_refs:
            _fail("invalid_gap_observation", label + " supporting observations must appear in scorer-facing resume_evidence.")
        if obs["role"] == "non_supporting" and ref_key in criterion_refs:
            _fail("invalid_gap_observation", label + " non-supporting evidence cannot be scorer-facing evidence.")
        if obs["role"] == "ambiguous" and rating is not None:
            _fail("invalid_gap_observation", label + " ambiguous observations require a null rating.")
        observations.append(obs)
    clarification_evidence = []
    for index, item_ref in enumerate(_array(item["clarification_evidence"], label + ".clarification_evidence")):
        clarification_evidence.append(_clarification_reference(
            item_ref, clarifications, label + ".clarification_evidence[" + str(index) + "]"
        ))
    if gap_type == "confirmed_skill_gap" and not clarification_evidence:
        _fail("missing_confirmed_gap_provenance", label + " needs clarification evidence.")
    if gap_type != "confirmed_skill_gap" and clarification_evidence:
        _fail("unexpected_gap_clarification", label + " clarification evidence is reserved for confirmed gaps.")
    return item


def _validate_match_unresolved(item, criteria, facts, clarifications, source, label):
    _object(item, MATCH_UNRESOLVED_KEYS, "matching_unresolved_item")
    _string(item["code"], label + ".code", empty=True)
    _string(item["message"], label + ".message", empty=True)
    for index, identifier in enumerate(_array(item["criterion_ids"], label + ".criterion_ids")):
        if not isinstance(identifier, str) or identifier not in criteria:
            _fail("invalid_unresolved_criterion", label + " references an unknown criterion.")
    for index, ev in enumerate(_array(item["job_evidence"], label + ".job_evidence")):
        _line_excerpt(ev, source, label + ".job_evidence[" + str(index) + "]")
    for index, obs in enumerate(_array(item["resume_observations"], label + ".resume_observations")):
        _observation(obs, facts, label + ".resume_observations[" + str(index) + "]")
    for index, ref in enumerate(_array(item["clarification_evidence"], label + ".clarification_evidence")):
        _clarification_reference(ref, clarifications, label + ".clarification_evidence[" + str(index) + "]")
    return item


def _validate_evidence_details(items, criteria, gaps, facts, label):
    expected_by_id = {}
    for identifier, criterion in criteria.items():
        references = list(criterion["resume_evidence"])
        gap = next((item for item in gaps if item["criterion_id"] == identifier), None)
        if gap is not None:
            references.extend({
                "fact_path": item["fact_path"],
                "evidence_index": item["evidence_index"],
            } for item in gap["resume_observations"])
        expected, seen = [], set()
        for ref in references:
            key = (ref["fact_path"], ref["evidence_index"])
            if key not in seen:
                expected.append(_expanded_evidence(ref, facts))
                seen.add(key)
        expected_by_id[identifier] = expected
    for index, item in enumerate(_array(items, label)):
        entry_label = label + "[" + str(index) + "]"
        _object(item, {"criterion_id", "evidence"}, "evidence_detail")
        identifier = item["criterion_id"]
        if not isinstance(identifier, str) or identifier not in expected_by_id:
            _fail("invalid_evidence_detail", entry_label + " has an unknown criterion ID.")
        expected = expected_by_id[identifier]
        evidence = _array(item["evidence"], entry_label + ".evidence")
        if len(evidence) != len(expected) or evidence != expected:
            _fail("invalid_evidence_detail", entry_label + " does not preserve the exact matching evidence details.")
        for detail in evidence:
            _object(detail, {
                "fact_path", "section", "value", "assertion", "confidence",
                "uncertainty", "source_type", "source_text", "line_start",
                "line_end", "clarification_id",
            }, "expanded_evidence")
        if not evidence:
            _fail("invalid_evidence_detail", entry_label + " must not be empty.")
    expected_ids = [
        identifier for identifier, evidence in expected_by_id.items() if evidence
    ]
    actual_ids = [item["criterion_id"] for item in items]
    if actual_ids != expected_ids:
        _fail("invalid_evidence_detail", label + " must contain every criterion with allocated evidence, in criterion order.")
    return items


def _validate_scorer_request(value, request, matched_criteria, warnings):
    allowed = SCORER_REQUEST_REQUIRED | SCORER_REQUEST_OPTIONAL
    if not isinstance(value, dict) or not SCORER_REQUEST_REQUIRED.issubset(value) or not set(value).issubset(allowed):
        _fail("invalid_scorer_request", "Matched result scorer_request does not match the Phase 4 request shape.")
    expected_keys = SCORER_REQUEST_REQUIRED | (
        SCORER_REQUEST_OPTIONAL if warnings else set()
    )
    if set(value) != expected_keys:
        _fail("invalid_scorer_request", "scorer_request warning fields do not match resume warning status.")
    if value["resume_text"] != request["resume_text"]:
        _fail("scorer_resume_text_mismatch", "scorer_request must preserve original resume text.")
    if value["resume_document"] != request["resume_document"]:
        _fail("scorer_resume_document_mismatch", "scorer_request must preserve the validated resume document.")
    if value["job_description"] != request["job_description"]:
        _fail("scorer_job_description_mismatch", "scorer_request must preserve the original job description.")
    if value["criteria"] != matched_criteria:
        _fail("scorer_criteria_mismatch", "scorer_request criteria must exactly match matching findings.")
    if warnings:
        if value["warnings_reviewed"] is not True:
            _fail("invalid_scorer_warning_review", "Scorer request must mark resume warnings reviewed.")
        _string(value["warning_review_note"], "scorer_request.warning_review_note")
    return value


def _validate_matching(result, request, job_criteria, facts, clarifications, warnings):
    _object(result, MATCH_KEYS, "resume_matching_result")
    if result["contract_version"] != MATCH_CONTRACT_VERSION:
        _fail("unsupported_matching_version", "Unsupported Phase 5.2 matching contract version.")
    if result["job_description"] != request["job_description"]:
        _fail("matching_job_description_mismatch", "Matching result must preserve the exact original job description.")
    status = result["status"]
    if not _allowed(status, {"matched", "needs_clarification", "refused"}):
        _fail("invalid_matching_status", "Matching result has an unsupported status.")
    _string_array(result["limitations"], "matching.limitations")

    criteria = _array(result["criteria"], "matching.criteria")
    validated = []
    owners = {}
    seen_ids = set()
    by_id = {}
    for index, item in enumerate(criteria):
        label = "matching.criteria[" + str(index) + "]"
        if not isinstance(item, dict) or set(item) != CRITERION_KEYS:
            _fail("invalid_matching_criterion", label + " does not match the Phase 4 criterion shape.")
        identifier = item["id"]
        if not isinstance(identifier, str) or identifier not in job_criteria or identifier in seen_ids:
            _fail("invalid_matching_criterion_id", label + " has an unknown or duplicate criterion ID.")
        seen_ids.add(identifier)
        base = job_criteria[identifier]
        for key in ("id", "dimension", "requirement", "requirement_status",
                    "hard_gate", "job_evidence"):
            if item[key] != base[key]:
                _fail("criterion_mismatch", label + " changed a preserved Phase 5.1 field.")
        _, refs = _validate_match_criterion(item, facts, label)
        for ref in refs:
            atom = _evidence_atom(ref, facts)
            previous = owners.get(atom)
            if previous is not None and previous != identifier:
                _fail("double_counted_resume_evidence", "Resume evidence is assigned to multiple criteria.")
            owners[atom] = identifier
        validated.append(item)
        by_id[identifier] = item

    expected_ids = list(job_criteria)
    if status == "matched" and [item["id"] for item in validated] != expected_ids:
        _fail("matching_criteria_mismatch", "Matched result must contain every Phase 5.1 criterion in order.")
    if status != "matched" and validated and [item["id"] for item in validated] != expected_ids:
        _fail("matching_criteria_mismatch", "When present, non-matched results must preserve all criteria in Phase 5.1 order.")
    if status != "matched" and any(identifier not in job_criteria for identifier in seen_ids):
        _fail("matching_criteria_mismatch", "Non-matched result contains unknown criteria.")
    if status == "matched" and result["unresolved_items"]:
        _fail("inconsistent_matching_status", "A matched result cannot retain blocking unresolved items.")
    if status == "needs_clarification" and not result["unresolved_items"]:
        _fail("missing_matching_clarification", "needs_clarification requires unresolved items.")
    if status == "refused" and not result["unresolved_items"]:
        _fail("missing_matching_refusal", "A refused matching result requires unresolved items.")

    gaps = _array(result["gap_findings"], "matching.gap_findings")
    seen_gaps = set()
    for index, item in enumerate(gaps):
        label = "matching.gap_findings[" + str(index) + "]"
        _validate_gap_finding(item, by_id, facts, clarifications,
                              request["job_description"], label)
        if item["criterion_id"] in seen_gaps:
            _fail("duplicate_gap_finding", "Only one gap finding is allowed per criterion.")
        seen_gaps.add(item["criterion_id"])
    if status == "matched":
        for identifier, criterion in by_id.items():
            if criterion["match_rating"] in (0, None) and identifier not in seen_gaps:
                _fail("missing_gap_finding", "Zero and unknown ratings require their structured gap finding.")
    for index, item in enumerate(_array(result["unresolved_items"], "matching.unresolved_items")):
        _validate_match_unresolved(
            item, job_criteria, facts, clarifications, request["job_description"],
            "matching.unresolved_items[" + str(index) + "]",
        )

    _validate_evidence_details(
        result["evidence_details"], by_id, gaps, facts,
        "matching.evidence_details",
    )
    scorer_request = result["scorer_request"]
    if status == "matched":
        _validate_scorer_request(
            scorer_request, request, validated, warnings
        )
    elif scorer_request is not None:
        _fail("unexpected_scorer_request", "Non-matched results must not contain a score-ready scorer_request.")
    return result, by_id


def _validate_diagnostic_array(value, label):
    items = _array(value, label)
    for index, item in enumerate(items):
        _error_item(item, label + "[" + str(index) + "]")
    return items


def _validate_scoring_result(result, matching, request):
    _object(result, SCORING_RESULT_KEYS, "ats_scoring_result")
    if result["rubric_version"] != RUBRIC_VERSION:
        _fail("unsupported_rubric_version", "Unsupported Phase 4 rubric version.")
    status = result["status"]
    if not _allowed(status, {"scored", "refused", "invalid_input"}):
        _fail("invalid_scoring_status", "Phase 4 result has an unsupported status.")
    _string_array(result["limitations"], "scoring.limitations")
    reasons = _validate_diagnostic_array(result["refusal_reasons"], "scoring.refusal_reasons")
    errors = _validate_diagnostic_array(result["input_errors"], "scoring.input_errors")

    score_fields = (
        "score", "maximum_score", "uncapped_score_unrounded",
        "uncapped_score",
    )
    coverage_fields = (
        "assessable_coverage_percent", "required_skill_coverage_percent",
    )
    for field in score_fields:
        _number(result[field], "scoring." + field, 0, 100, nullable=True)
    for field in coverage_fields:
        _number(result[field], "scoring." + field, 0, 100, nullable=True)

    if status == "scored":
        if reasons or errors:
            _fail("inconsistent_scored_result", "A scored result cannot contain refusal reasons or input errors.")
        if (
            result["score"] is None
            or result["maximum_score"] != 100
            or result["uncapped_score_unrounded"] is None
            or result["uncapped_score"] is None
            or result["assessable_coverage_percent"] is None
        ):
            _fail("invalid_scored_result", "A scored result requires its numeric score and score diagnostics.")
    elif status == "refused":
        if not reasons:
            _fail("inconsistent_refused_result", "A refusal requires refusal_reasons.")
        if any(result[field] is not None for field in score_fields):
            _fail("score_on_refusal", "A refused Phase 4 result must not contain any numeric score fields.")
        if result["applied_cap"] is not None:
            _fail("score_on_refusal", "A refused Phase 4 result must not contain an applied cap.")
    else:
        if not errors or reasons:
            _fail("inconsistent_invalid_input_result", "invalid_input requires input_errors and no refusal_reasons.")
        if any(result[field] is not None for field in score_fields + coverage_fields):
            _fail("score_on_invalid_input", "An invalid_input Phase 4 result must not contain score or coverage values.")
        if result["applied_cap"] is not None:
            _fail("score_on_invalid_input", "An invalid_input Phase 4 result must not contain an applied cap.")
        if result["criteria"] != [] or result["dimension_breakdown"] != []:
            _fail("invalid_input_diagnostics", "invalid_input results must have empty criteria and dimension breakdown.")

    cap = result["applied_cap"]
    if cap is not None:
        _object(cap, {"value", "reason"}, "applied_cap")
        _number(cap["value"], "applied_cap.value", 0, 100)
        _string(cap["reason"], "applied_cap.reason")

    if status in {"scored", "refused"}:
        if status == "scored" and result["applied_cap"] is not None and result["score"] > result["applied_cap"]["value"]:
            _fail("inconsistent_applied_cap", "Final score exceeds the applied cap.")
        rows = _array(result["dimension_breakdown"], "scoring.dimension_breakdown")
        score_rows = _array(result["criteria"], "scoring.criteria")
        expected_criteria = matching["criteria"]
        if status == "scored" or rows or score_rows:
            if len(rows) != len(JOB_DIMENSIONS):
                _fail("invalid_dimension_breakdown", "Phase 4 dimension_breakdown must contain all six dimensions.")
            if [row.get("dimension") if isinstance(row, dict) else None for row in rows] != list(JOB_DIMENSIONS):
                _fail("invalid_dimension_breakdown", "Phase 4 dimensions must be in rubric order.")
            for index, row in enumerate(rows):
                label = "scoring.dimension_breakdown[" + str(index) + "]"
                _object(row, DIMENSION_ROW_KEYS, "dimension_row")
                if row["base_weight"] != BASE_WEIGHTS[row["dimension"]]:
                    _fail("invalid_dimension_weight", label + " base weight does not match the rubric.")
                _number(row["base_weight"], label + ".base_weight", 0)
                _number(row["active_weight"], label + ".active_weight", 0)
                _integer(row["criterion_count"], label + ".criterion_count", 0)
                _integer(row["assessable_count"], label + ".assessable_count", 0)
                _number(row["points_awarded"], label + ".points_awarded", 0, 100, nullable=True)
                if status == "refused" and row["points_awarded"] is not None:
                    _fail("points_on_refusal", label + " cannot award points when scoring is refused.")
            if len(score_rows) != len(expected_criteria):
                _fail("scoring_criterion_count", "Scored results and refusals with diagnostics must preserve every matched criterion.")

        for index, row in enumerate(score_rows):
            label = "scoring.criteria[" + str(index) + "]"
            _object(row, SCORE_CRITERION_KEYS, "scored_criterion")
            if index >= len(expected_criteria):
                _fail("unexpected_scoring_criterion", label + " is not present in the matching result.")
            criterion = expected_criteria[index]
            for key in (
                "id", "dimension", "requirement", "requirement_status",
                "hard_gate", "match_rating", "explanation", "job_evidence",
            ):
                if row[key] != criterion[key]:
                    _fail("scoring_criterion_mismatch", label + " changed a Phase 5.2 criterion field.")
            _number(row["allocated_weight"], label + ".allocated_weight", 0)
            _number(row["points_awarded"], label + ".points_awarded", 0, 100, nullable=True)
            if status == "refused" and row["points_awarded"] is not None:
                _fail("points_on_refusal", label + " cannot award criterion points when scoring is refused.")
            scorer_evidence = _array(row["resume_evidence"], label + ".resume_evidence")
            expected_evidence = []
            for reference in criterion["resume_evidence"]:
                fact = request["_facts"][reference["fact_path"]]
                expected_evidence.append({
                    "fact_path": reference["fact_path"],
                    "value": fact["value"],
                    "assertion": fact["assertion"],
                    "confidence": fact["confidence"],
                    "evidence": fact["evidence"][reference["evidence_index"]],
                })
            if scorer_evidence != expected_evidence:
                _fail("scoring_evidence_mismatch", label + " does not preserve exact matched resume evidence.")
        if rows:
            for row in rows:
                dimension_criteria = [
                    item for item in score_rows if item["dimension"] == row["dimension"]
                ]
                if row["criterion_count"] != len(dimension_criteria):
                    _fail("dimension_criterion_count", "Dimension criterion_count does not agree with scorer criteria.")
                assessable = sum(item["match_rating"] is not None for item in dimension_criteria)
                if row["assessable_count"] != assessable:
                    _fail("dimension_assessable_count", "Dimension assessable_count does not agree with scorer criteria.")
        if status == "scored":
            for row in score_rows:
                if row["points_awarded"] is None and row["match_rating"] is not None:
                    _fail("invalid_scored_points", "Assessable scored criteria require points_awarded.")
                if row["match_rating"] is None and row["points_awarded"] is not None:
                    _fail("invalid_scored_points", "Unknown criteria must not receive points_awarded.")
    return result


def _validate_job_reference(item, source, label, known):
    evidence = _line_excerpt(item, source, label)
    key = (evidence["source_text"], evidence["line_start"], evidence["line_end"])
    if key not in known:
        _fail("unknown_job_evidence_reference", label + " is not an excerpt retained by Phase 5.1.")
    return evidence


def _job_evidence_index(analysis):
    result = set()
    if analysis is None:
        return result
    for field in ("role_title", "company", "location", "employment_type"):
        value = analysis["job"][field]
        if value is not None:
            for item in value["job_evidence"]:
                result.add((item["source_text"], item["line_start"], item["line_end"]))
    for criterion in analysis["criteria"]:
        for item in criterion["job_evidence"]:
            result.add((item["source_text"], item["line_start"], item["line_end"]))
    for field in (
        "experience_requirements", "education_requirements",
        "other_relevant_criteria",
    ):
        for item in analysis["job"][field]:
            if item["type"] == "non_scoring_note":
                for evidence in item["job_evidence"]:
                    result.add((
                        evidence["source_text"], evidence["line_start"],
                        evidence["line_end"],
                    ))
    for item in analysis["unresolved_items"]:
        for evidence in item["job_evidence"]:
            result.add((
                evidence["source_text"], evidence["line_start"],
                evidence["line_end"],
            ))
    return result


def _criterion_ids(value, available, label, allow_empty=True):
    items = _array(value, label)
    if not allow_empty and not items:
        _fail("missing_" + label, label + " must not be empty.")
    seen = set()
    for index, identifier in enumerate(items):
        if not isinstance(identifier, str) or identifier not in available:
            _fail("invalid_criterion_reference", label + "[" + str(index) + "] is unknown.")
        if identifier in seen:
            _fail("duplicate_criterion_reference", label + " must not repeat criterion IDs.")
        seen.add(identifier)
    return items


def _validate_priority(item, label, target_requested):
    _object(item, PRIORITY_KEYS, "priority")
    values = {
        "urgency": {"critical", "near_term", "long_term", "optional"},
        "role_relevance": {
            "hard_gate", "required", "preferred", "other", "not_applicable",
        },
        "feasibility": {"high", "medium", "low", "unknown"},
    }
    for key, allowed in values.items():
        if not _allowed(item[key], allowed):
            _fail("invalid_priority_" + key, label + "." + key + " has an unsupported value.")
    if target_requested and item["role_relevance"] == "not_applicable":
        _fail("invalid_priority_relevance", label + " must classify relevance when a target role is requested.")
    if not target_requested and item["role_relevance"] != "not_applicable":
        _fail("invalid_priority_relevance", label + " must use not_applicable without a target role.")
    _integer(item["rank"], label + ".rank", 1)
    _string(item["rationale"], label + ".rationale")


def _validate_recommendations(proposals, facts, fact_fields, clarifications,
                              job_analysis, matching, job_description):
    _object(proposals, PROPOSAL_KEYS, "recommendation_proposals")
    target_requested = job_description is not None
    analysis_criteria = (
        {item["id"]: item for item in job_analysis["criteria"]}
        if job_analysis is not None else {}
    )
    match_criteria = (
        {item["id"]: item for item in matching["criteria"]}
        if matching is not None else {}
    )
    if analysis_criteria and match_criteria and set(analysis_criteria) != set(match_criteria):
        _fail("criterion_id_mismatch", "Job-analysis and matching criterion IDs must agree.")
    criterion_map = match_criteria or analysis_criteria
    job_evidence = _job_evidence_index(job_analysis)

    profile = proposals["candidate_profile_summary"]
    if profile is not None:
        _object(profile, PROFILE_SUMMARY_KEYS, "candidate_profile_summary")
        _string(profile["text"], "candidate_profile_summary.text")
        refs = _array(profile["resume_evidence"], "candidate_profile_summary.resume_evidence")
        if not refs:
            _fail("missing_profile_evidence", "A profile summary requires at least one resume reference.")
        for index, ref in enumerate(refs):
            _resume_reference(ref, facts, "candidate_profile_summary.resume_evidence[" + str(index) + "]")

    correction_ids, wording_ids, learning_ids = set(), set(), set()
    recommendations = []
    corrections = _array(proposals["resume_corrections"], "resume_corrections")
    for index, item in enumerate(corrections):
        label = "resume_corrections[" + str(index) + "]"
        _object(item, CORRECTION_KEYS, "resume_correction")
        identifier = _string(item["id"], label + ".id")
        if identifier in correction_ids:
            _fail("duplicate_recommendation_id", "Recommendation IDs must be unique.")
        correction_ids.add(identifier)
        if not _allowed(item["change_kind"], {"add", "correct"}):
            _fail("invalid_correction_kind", label + ".change_kind must be add or correct.")
        path = _string(item["field_path"], label + ".field_path")
        if path not in fact_fields:
            _fail("invalid_correction_field", label + ".field_path is not a Phase 3 Fact field.")
        current = item["current_value"]
        proposed = _string(item["proposed_value"], label + ".proposed_value")
        if current is not None and not isinstance(current, str):
            _fail("invalid_correction_current_value", label + ".current_value must be text or null.")
        current_fact = fact_fields[path]
        existing_value = current_fact["value"] if isinstance(current_fact, dict) else None
        if existing_value != current:
            _fail("correction_current_value_mismatch", label + ".current_value does not match the validated resume field.")
        if item["change_kind"] == "add":
            if current is not None or item["resume_evidence"] != []:
                _fail("invalid_add_correction", label + " add requires a null current value and no resume evidence.")
        elif current is None:
            _fail("invalid_correct_correction", label + " correct requires a non-null current value.")
        _string(item["summary"], label + ".summary")
        resume_refs = _array(item["resume_evidence"], label + ".resume_evidence")
        if item["change_kind"] == "correct" and not resume_refs:
            _fail("missing_correction_resume_evidence", label + " corrections require resume evidence.")
        for ref_index, ref in enumerate(resume_refs):
            _resume_reference(ref, facts, label + ".resume_evidence[" + str(ref_index) + "]")
        clarification_refs = _array(item["clarification_evidence"], label + ".clarification_evidence")
        if not clarification_refs:
            _fail("missing_correction_clarification", label + " requires exact clarification evidence.")
        if item["change_kind"] == "correct" and not any(
            ref["fact_path"] == path and facts[path]["value"] == current
            for ref in resume_refs
        ):
            _fail("correction_resume_evidence_mismatch", label + " must cite the Fact being corrected.")
        clarification_texts = []
        for ref_index, ref in enumerate(clarification_refs):
            checked = _clarification_reference(
                ref, clarifications, label + ".clarification_evidence[" + str(ref_index) + "]"
            )
            clarification_texts.append(checked["source_text"])
        if proposed.casefold() not in "\n".join(clarification_texts).casefold():
            _fail("unsupported_correction_value", label + ".proposed_value is not present in the cited clarification.")
        _criterion_ids(item["criterion_ids"], criterion_map, label + ".criterion_ids")
        _validate_priority(item["priority"], label + ".priority", target_requested)
        recommendations.append(item)

    wordings = _array(proposals["wording_improvements"], "wording_improvements")
    for index, item in enumerate(wordings):
        label = "wording_improvements[" + str(index) + "]"
        _object(item, WORDING_KEYS, "wording_improvement")
        identifier = _string(item["id"], label + ".id")
        if identifier in wording_ids:
            _fail("duplicate_recommendation_id", "Recommendation IDs must be unique.")
        wording_ids.add(identifier)
        refs = _array(item["resume_evidence"], label + ".resume_evidence")
        if not refs:
            _fail("missing_wording_evidence", label + " requires resume evidence.")
        for ref_index, ref in enumerate(refs):
            _resume_reference(ref, facts, label + ".resume_evidence[" + str(ref_index) + "]")
        criterion_refs = _criterion_ids(
            item["criterion_ids"], criterion_map, label + ".criterion_ids",
            allow_empty=not target_requested,
        )
        if not target_requested and criterion_refs:
            _fail("unexpected_target_criterion", label + " cannot reference a target criterion without a job description.")
        _string(item["suggested_text"], label + ".suggested_text")
        _string(item["rationale"], label + ".rationale")
        _validate_priority(item["priority"], label + ".priority", target_requested)
        recommendations.append(item)

    learning = _array(proposals["learning_recommendations"], "learning_recommendations")
    for index, item in enumerate(learning):
        label = "learning_recommendations[" + str(index) + "]"
        _object(item, LEARNING_KEYS, "learning_recommendation")
        identifier = _string(item["id"], label + ".id")
        if identifier in learning_ids:
            _fail("duplicate_recommendation_id", "Recommendation IDs must be unique.")
        learning_ids.add(identifier)
        criterion_id = _string(item["criterion_id"], label + ".criterion_id")
        if criterion_id not in match_criteria:
            _fail("invalid_learning_criterion", label + " must reference a matched criterion.")
        criterion = match_criteria[criterion_id]
        gap_type = item["gap_type"]
        if not _allowed(gap_type, {"confirmed_skill_gap", "evidence_gap"}):
            _fail("invalid_learning_gap_type", label + ".gap_type is not allowed.")
        _string(item["target"], label + ".target")
        normalized_target = re.sub(r"\s+", " ", item["target"].casefold()).strip()
        normalized_requirement = re.sub(r"\s+", " ", criterion["requirement"].casefold()).strip()
        if normalized_target not in normalized_requirement:
            _fail("unsupported_learning_target", label + ".target is not a subset of its criterion requirement.")
        if not _allowed(item["action_mode"], {"develop", "verify_before_developing"}):
            _fail("invalid_learning_action_mode", label + ".action_mode is unsupported.")
        if (gap_type, item["action_mode"]) not in {
            ("confirmed_skill_gap", "develop"),
            ("evidence_gap", "verify_before_developing"),
        }:
            _fail("inconsistent_learning_action", label + " action_mode does not match its gap_type.")
        _string(item["suggestion"], label + ".suggestion")
        finding = next((
            finding for finding in matching["gap_findings"]
            if finding["criterion_id"] == criterion_id
        ), None)
        if finding is None or finding["gap_type"] != gap_type:
            _fail("learning_gap_mismatch", label + " does not agree with the matching gap finding.")
        job_refs = _array(item["job_evidence"], label + ".job_evidence")
        if not job_refs:
            _fail("missing_learning_job_evidence", label + " requires job evidence.")
        for ref_index, ref in enumerate(job_refs):
            key = (ref.get("source_text"), ref.get("line_start"), ref.get("line_end")) if isinstance(ref, dict) else None
            _validate_job_reference(
                ref, job_description, label + ".job_evidence[" + str(ref_index) + "]", job_evidence
            )
            if key not in {
                (ev["source_text"], ev["line_start"], ev["line_end"])
                for ev in criterion["job_evidence"]
            }:
                _fail("learning_job_evidence_mismatch", label + " must cite its criterion's job evidence.")
        resume_refs = _array(item["resume_evidence"], label + ".resume_evidence")
        for ref_index, ref in enumerate(resume_refs):
            _resume_reference(ref, facts, label + ".resume_evidence[" + str(ref_index) + "]")
        allowed_refs = {
            (ref["fact_path"], ref["evidence_index"])
            for ref in criterion["resume_evidence"]
        }
        allowed_refs.update(
            (observation["fact_path"], observation["evidence_index"])
            for observation in finding["resume_observations"]
        )
        if any(
            (ref["fact_path"], ref["evidence_index"]) not in allowed_refs
            for ref in resume_refs
        ):
            _fail("learning_resume_evidence_mismatch", label + " must cite evidence retained for its matching criterion.")
        clarification_refs = _array(item["clarification_evidence"], label + ".clarification_evidence")
        if gap_type == "confirmed_skill_gap" and not clarification_refs:
            _fail("missing_confirmed_gap_provenance", label + " confirmed gaps require clarification evidence.")
        if gap_type == "evidence_gap" and clarification_refs:
            _fail("unexpected_learning_clarification", label + " evidence gaps must not claim confirmed lack.")
        for ref_index, ref in enumerate(clarification_refs):
            _clarification_reference(ref, clarifications, label + ".clarification_evidence[" + str(ref_index) + "]")
        if gap_type == "confirmed_skill_gap" and clarification_refs != finding["clarification_evidence"]:
            _fail("learning_clarification_mismatch", label + " must preserve the matching clarification provenance.")
        _validate_priority(item["priority"], label + ".priority", target_requested)
        recommendations.append(item)

    all_ids = correction_ids | wording_ids | learning_ids
    if len(all_ids) != len(correction_ids) + len(wording_ids) + len(learning_ids):
        _fail("duplicate_recommendation_id", "Recommendation IDs must be globally unique.")
    priorities = [(item["priority"], item["id"]) for item in recommendations]
    urgency_order = {"critical": 0, "near_term": 1, "long_term": 2, "optional": 3}
    relevance_order = {
        "hard_gate": 0, "required": 1, "preferred": 2, "other": 3,
        "not_applicable": 4,
    }
    feasibility_order = {"high": 0, "medium": 1, "low": 2, "unknown": 3}
    sorted_priorities = sorted(
        priorities,
        key=lambda pair: (
            urgency_order[pair[0]["urgency"]],
            relevance_order[pair[0]["role_relevance"]],
            feasibility_order[pair[0]["feasibility"]],
            pair[1],
        ),
    )
    if [pair[0]["rank"] for pair in sorted_priorities] != list(range(1, len(recommendations) + 1)):
        _fail("invalid_recommendation_rank_order", "Recommendation ranks must be contiguous and follow the specified priority ordering.")

    questions = _array(proposals["unresolved_questions"], "unresolved_questions")
    question_ids = set()
    for index, item in enumerate(questions):
        label = "unresolved_questions[" + str(index) + "]"
        _object(item, QUESTION_KEYS, "unresolved_question")
        identifier = _string(item["id"], label + ".id")
        if identifier in question_ids:
            _fail("duplicate_unresolved_question_id", "Unresolved question IDs must be unique.")
        question_ids.add(identifier)
        _string(item["question"], label + ".question")
        _string(item["reason"], label + ".reason")
        criterion_refs = _criterion_ids(item["criterion_ids"], criterion_map, label + ".criterion_ids")
        resume_refs = _array(item["resume_evidence"], label + ".resume_evidence")
        for ref_index, ref in enumerate(resume_refs):
            _resume_reference(ref, facts, label + ".resume_evidence[" + str(ref_index) + "]")
        job_refs = _array(item["job_evidence"], label + ".job_evidence")
        for ref_index, ref in enumerate(job_refs):
            _validate_job_reference(ref, job_description or "", label + ".job_evidence[" + str(ref_index) + "]", job_evidence)
        clarification_refs = _array(item["clarification_evidence"], label + ".clarification_evidence")
        for ref_index, ref in enumerate(clarification_refs):
            _clarification_reference(ref, clarifications, label + ".clarification_evidence[" + str(ref_index) + "]")
        if not (criterion_refs or resume_refs or job_refs or clarification_refs):
            _fail("unreferenced_unresolved_question", label + " must cite at least one evidence source.")

    next_steps = _array(proposals["actionable_next_steps"], "actionable_next_steps")
    next_ids, next_ranks = set(), set()
    for index, item in enumerate(next_steps):
        label = "actionable_next_steps[" + str(index) + "]"
        _object(item, NEXT_STEP_KEYS, "actionable_next_step")
        identifier = _string(item["id"], label + ".id")
        if identifier in next_ids:
            _fail("duplicate_next_step_id", "Next-step IDs must be unique.")
        next_ids.add(identifier)
        rank = _integer(item["rank"], label + ".rank", 1)
        if rank in next_ranks:
            _fail("duplicate_next_step_rank", "Next-step ranks must be unique.")
        next_ranks.add(rank)
        _string(item["action"], label + ".action")
        rec_ids = _array(item["recommendation_ids"], label + ".recommendation_ids")
        question_refs = _array(item["unresolved_question_ids"], label + ".unresolved_question_ids")
        if not rec_ids and not question_refs:
            _fail("unreferenced_next_step", label + " must reference a recommendation or unresolved question.")
        for ref in rec_ids:
            if not isinstance(ref, str) or ref not in all_ids:
                _fail("invalid_next_step_recommendation", label + " references an unknown recommendation ID.")
        for ref in question_refs:
            if not isinstance(ref, str) or ref not in question_ids:
                _fail("invalid_next_step_question", label + " references an unknown unresolved-question ID.")

    _string_array(proposals["limitations"], "recommendation_proposals.limitations")
    return proposals


def _target_role_summary(analysis, job_description):
    empty = {
        "status": "not_provided" if job_description is None else "not_analyzed",
        "role_title": None,
        "company": None,
        "location": None,
        "employment_type": None,
        "required_criterion_ids": [],
        "preferred_criterion_ids": [],
        "experience_criterion_ids": [],
        "education_criterion_ids": [],
        "responsibility_criterion_ids": [],
        "other_relevant_criterion_ids": [],
    }
    if analysis is None:
        return empty
    status_map = {
        "ready_for_matching": "available",
        "needs_clarification": "needs_clarification",
        "refused": "refused",
    }
    result = dict(empty)
    result["status"] = status_map[analysis["status"]]
    for field in ("role_title", "company", "location", "employment_type"):
        result[field] = copy.deepcopy(analysis["job"][field])
    result["required_criterion_ids"] = list(analysis["job"]["required_skills"])
    result["preferred_criterion_ids"] = list(analysis["job"]["preferred_skills"])
    result["responsibility_criterion_ids"] = list(analysis["job"]["responsibilities"])
    for field, output in (
        ("experience_requirements", "experience_criterion_ids"),
        ("education_requirements", "education_criterion_ids"),
        ("other_relevant_criteria", "other_relevant_criterion_ids"),
    ):
        result[output] = [
            item["criterion_id"] for item in analysis["job"][field]
            if item["type"] == "criterion_reference"
        ]
    return result


def _ats_compatibility(result):
    if result is None:
        return {
            "status": "not_run", "score": None, "maximum_score": None,
            "rubric_version": None, "uncapped_score_unrounded": None,
            "uncapped_score": None, "assessable_coverage_percent": None,
            "required_skill_coverage_percent": None, "applied_cap": None,
            "dimension_breakdown": [], "refusal_reasons": [],
            "input_errors": [], "limitations": [],
        }
    status = result["status"]
    if status == "scored":
        return {
            "status": status, "score": result["score"],
            "maximum_score": result["maximum_score"],
            "rubric_version": result["rubric_version"],
            "uncapped_score_unrounded": result["uncapped_score_unrounded"],
            "uncapped_score": result["uncapped_score"],
            "assessable_coverage_percent": result["assessable_coverage_percent"],
            "required_skill_coverage_percent": result["required_skill_coverage_percent"],
            "applied_cap": copy.deepcopy(result["applied_cap"]),
            "dimension_breakdown": copy.deepcopy(result["dimension_breakdown"]),
            "refusal_reasons": [], "input_errors": [],
            "limitations": list(result["limitations"]),
        }
    if status == "refused":
        return {
            "status": status, "score": None, "maximum_score": None,
            "rubric_version": result["rubric_version"],
            "uncapped_score_unrounded": None, "uncapped_score": None,
            "assessable_coverage_percent": result["assessable_coverage_percent"],
            "required_skill_coverage_percent": result["required_skill_coverage_percent"],
            "applied_cap": None,
            "dimension_breakdown": copy.deepcopy(result["dimension_breakdown"]),
            "refusal_reasons": copy.deepcopy(result["refusal_reasons"]),
            "input_errors": copy.deepcopy(result["input_errors"]),
            "limitations": list(result["limitations"]),
        }
    return {
        "status": "invalid_input", "score": None, "maximum_score": None,
        "rubric_version": result["rubric_version"],
        "uncapped_score_unrounded": None, "uncapped_score": None,
        "assessable_coverage_percent": None,
        "required_skill_coverage_percent": None, "applied_cap": None,
        "dimension_breakdown": [],
        "refusal_reasons": [],
        "input_errors": copy.deepcopy(result["input_errors"]),
        "limitations": list(result["limitations"]),
    }


def _report(request, resume_warnings, job_analysis, matching, scoring, proposals):
    target_requested = request["job_description"] is not None
    upstream_unresolved = []
    if job_analysis is not None:
        upstream_unresolved.extend(
            {"source_phase": "job_analysis", "item": copy.deepcopy(item)}
            for item in job_analysis["unresolved_items"]
        )
    if matching is not None:
        upstream_unresolved.extend(
            {"source_phase": "resume_matching", "item": copy.deepcopy(item)}
            for item in matching["unresolved_items"]
        )

    limitations = list(LIMITATIONS)
    if resume_warnings:
        limitations.extend(item["message"] for item in resume_warnings)
    if job_analysis is not None:
        limitations.extend(job_analysis["limitations"])
    if matching is not None:
        limitations.extend(matching["limitations"])
    if scoring is not None:
        limitations.extend(scoring["limitations"])
    limitations.extend(proposals["limitations"])
    if target_requested and scoring is None and matching is not None and matching["status"] == "matched":
        limitations.append("Phase 4 scoring was not run; no ATS compatibility score is available.")
    if target_requested and matching is None:
        limitations.append("Resume matching was not run; target-job matching findings are unavailable.")
    if target_requested and job_analysis is None:
        limitations.append("Job analysis was not run; target-role findings are unavailable.")
    match_status = matching["status"] if matching is not None else "not_run"
    target_role = _target_role_summary(job_analysis, request["job_description"])
    criteria = copy.deepcopy(matching["criteria"]) if matching is not None else []
    gaps = copy.deepcopy(matching["gap_findings"]) if matching is not None else []
    status = "complete"
    if proposals["unresolved_questions"]:
        status = "partial"
    if target_requested:
        if (
            job_analysis is None
            or job_analysis["status"] != "ready_for_matching"
            or matching is None
            or matching["status"] != "matched"
            or scoring is None
            or scoring["status"] != "scored"
        ):
            status = "partial"

    ats = _ats_compatibility(scoring)
    if set(ats) != ATS_REPORT_KEYS:
        _fail("internal_ats_shape", "Internal ATS compatibility shape does not match the output contract.")
    report = {
        "report_title": "CareerForge Career Recommendations",
        "generated_at": request["generated_at"],
        "input_sources": {
            "resume_schema_version": RESUME_SCHEMA_VERSION,
            "job_analysis_contract_version": (
                job_analysis["contract_version"] if job_analysis else None
            ),
            "matching_contract_version": (
                matching["contract_version"] if matching else None
            ),
            "ats_rubric_version": scoring["rubric_version"] if scoring else None,
            "job_description_provided": target_requested,
        },
        "candidate_profile_summary": copy.deepcopy(proposals["candidate_profile_summary"]),
        "target_role_summary": target_role,
        "matching_status": match_status,
        "matching_findings": criteria,
        "skill_and_keyword_gaps": gaps,
        "upstream_unresolved_items": upstream_unresolved,
        "ats_compatibility": ats,
        "resume_corrections": copy.deepcopy(proposals["resume_corrections"]),
        "wording_improvements": copy.deepcopy(proposals["wording_improvements"]),
        "learning_recommendations": copy.deepcopy(proposals["learning_recommendations"]),
        "limitations": limitations,
        "unresolved_questions": copy.deepcopy(proposals["unresolved_questions"]),
        "actionable_next_steps": copy.deepcopy(proposals["actionable_next_steps"]),
    }
    if set(report) != REPORT_KEYS:
        _fail("internal_report_shape", "Internal report shape does not match the output contract.")
    return status, report


def _build_report(request):
    """Validate all supplied artifacts and return a contract-shaped result."""
    if not isinstance(request, dict) or set(request) != REQUEST_KEYS:
        _fail("invalid_request_shape", "Request must contain exactly the documented fields.")
    if request["contract_version"] != CONTRACT_VERSION:
        _fail("unsupported_contract_version", "Unsupported career-recommendations contract version.")
    _utc_timestamp(request["generated_at"])
    resume_text = _string(request["resume_text"], "resume_text")
    facts, fact_fields, clarifications, warnings = _validate_resume(
        resume_text, request["resume_document"]
    )

    job_description = request["job_description"]
    if job_description is not None:
        _string(job_description, "job_description")
        if "\x00" in job_description:
            _fail("invalid_job_description", "job_description must not contain NUL characters.")
    job_analysis = request["job_analysis"]
    matching = request["resume_matching_result"]
    scoring = request["ats_scoring_result"]

    if job_description is None:
        if any(value is not None for value in (job_analysis, matching, scoring)):
            _fail("unexpected_target_artifact", "Job analysis, matching, and scoring must be null without a job description.")
    else:
        if job_analysis is None:
            if matching is not None or scoring is not None:
                _fail("upstream_dependency_violation", "Matching and scoring require a job analysis.")
        else:
            job_analysis, job_criteria = _validate_job_analysis(job_analysis, job_description)
            if job_analysis["status"] != "ready_for_matching":
                if matching is not None or scoring is not None:
                    _fail("upstream_dependency_violation", "Clarification or refused job analysis cannot have matching or scoring results.")
            elif matching is None:
                if scoring is not None:
                    _fail("upstream_dependency_violation", "Scoring requires a matched result.")
            else:
                if matching["job_description"] != job_description:
                    _fail("matching_job_description_mismatch", "Matching result must retain the original job description.")
                matching, matched_criteria = _validate_matching(
                    matching,
                    {
                        "resume_text": resume_text,
                        "resume_document": request["resume_document"],
                        "job_description": job_description,
                        "_facts": facts,
                    },
                    job_criteria, facts, clarifications, warnings,
                )
                if (
                    matching["status"] != "refused" or matched_criteria
                ) and set(matched_criteria) != set(job_criteria):
                    _fail("matching_criterion_mismatch", "Matching criterion IDs must match Phase 5.1.")
                if matching["status"] != "matched" and scoring is not None:
                    _fail("upstream_dependency_violation", "Scoring requires matching status matched.")
                if scoring is not None:
                    _validate_scoring_result(scoring, matching, {"_facts": facts})

    proposals = _validate_recommendations(
        request["recommendation_proposals"], facts, fact_fields, clarifications,
        job_analysis, matching, job_description,
    )
    status, report = _report(
        request, warnings, job_analysis, matching, scoring, proposals
    )
    response = {
        "contract_version": CONTRACT_VERSION,
        "status": status,
        "report": report,
        "input_errors": [],
        "refusal_reasons": [],
    }
    if set(response) != ENVELOPE_KEYS:
        _fail("internal_response_shape", "Internal response shape does not match the output contract.")
    return response


def build_report(request):
    """Return one complete/refused JSON envelope without leaking exceptions."""
    try:
        return _build_report(request)
    except ResumeRefusal as error:
        return {
            "contract_version": CONTRACT_VERSION,
            "status": "refused",
            "report": None,
            "input_errors": [],
            "refusal_reasons": [{"code": error.code, "message": error.message}],
        }
    except ContractError as error:
        return {
            "contract_version": CONTRACT_VERSION,
            "status": "refused",
            "report": None,
            "input_errors": [{"code": error.code, "message": error.message}],
            "refusal_reasons": [],
        }


def _duplicate_rejecting_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("duplicate_json_key", "JSON object contains duplicate keys.")
        result[key] = value
    return result


def main():
    try:
        raw = sys.stdin.buffer.read().decode("utf-8")
        request = json.loads(raw, object_pairs_hook=_duplicate_rejecting_object)
        response = build_report(request)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        response = {
            "contract_version": CONTRACT_VERSION,
            "status": "refused",
            "report": None,
            "input_errors": [{
                "code": "malformed_json",
                "message": "Expected one UTF-8 JSON request on stdin.",
            }],
            "refusal_reasons": [],
        }
    except ResumeRefusal as error:
        response = {
            "contract_version": CONTRACT_VERSION,
            "status": "refused",
            "report": None,
            "input_errors": [],
            "refusal_reasons": [{"code": error.code, "message": error.message}],
        }
    except ContractError as error:
        response = {
            "contract_version": CONTRACT_VERSION,
            "status": "refused",
            "report": None,
            "input_errors": [{"code": error.code, "message": error.message}],
            "refusal_reasons": [],
        }
    if response["status"] == "refused":
        issues = response["input_errors"] or response["refusal_reasons"]
        if issues:
            sys.stderr.write(
                "Career report request refused: " + issues[0]["code"] + "\n"
            )
    rendered = json.dumps(response, ensure_ascii=True, indent=2, allow_nan=False)
    sys.stdout.buffer.write((rendered + "\n").encode("utf-8"))
    return 0 if response["status"] != "refused" else 1


if __name__ == "__main__":
    sys.exit(main())
