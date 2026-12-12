#!/usr/bin/env python3
"""Validate a normalized TXT resume document. Uses only Python's standard library.

Read UTF-8 JSON from stdin: {"resume_text":"...","document":{...}}.
Emit the document with validation_errors and validation_status updated.
"""

import json
import re
import sys

FACT_KEYS = {"value", "assertion", "confidence", "uncertainty", "evidence"}
EVIDENCE_KEYS = {
    "source_type", "source_text", "line_start", "line_end", "clarification_id",
}
RESUME_KEYS = {
    "contact_information", "professional_summary", "skills", "education",
    "work_experience", "projects", "certifications", "achievements",
}
CONTACT_KEYS = {
    "full_name", "email", "phone", "location", "linkedin_url", "portfolio_url", "other_urls",
}
RECORD_KEYS = {
    "skills": {"name", "category", "proficiency", "years_experience"},
    "education": {
        "institution", "degree", "field_of_study", "start_date", "end_date", "location", "status",
    },
    "work_experience": {
        "id", "employer", "job_title", "location", "start_date", "end_date",
        "is_current", "responsibilities",
    },
    "projects": {
        "id", "name", "role", "description", "start_date", "end_date", "technologies",
    },
    "certifications": {
        "name", "issuing_organization", "issue_date", "expiry_date",
        "credential_id", "credential_url",
    },
    "achievements": {"description", "date", "related_experience_id"},
}
META_KEYS = {
    "input_format", "extraction_status", "validation_status", "warnings", "validation_errors",
}


def _error(errors, code, message):
    item = {"code": code, "message": message}
    if item not in errors:
        errors.append(item)


def _empty_document():
    return {
        "schema_version": "1.0",
        "resume": {
            "contact_information": {
                "full_name": None, "email": None, "phone": None, "location": None,
                "linkedin_url": None, "portfolio_url": None, "other_urls": [],
            },
            "professional_summary": None, "skills": [], "education": [],
            "work_experience": [], "projects": [], "certifications": [], "achievements": [],
        },
        "user_clarifications": [],
        "extraction_metadata": {
            "input_format": "txt", "extraction_status": "failed",
            "validation_status": "invalid", "warnings": [],
            "validation_errors": [{"code": "malformed_request", "message": "A document was not provided."}],
        },
    }


def _fact(value, expected, path, text, clarifications, errors):
    if value is None:
        return
    if not isinstance(value, dict) or set(value) != FACT_KEYS:
        _error(errors, "invalid_fact_shape", path + " must be null or a Fact object.")
        return
    item = value["value"]
    correct = item is not None and isinstance(item, expected)
    if expected == (int, float) and isinstance(item, bool):
        correct = False
    if not correct:
        _error(errors, "invalid_fact_value", path + " has an invalid value type.")
    assertion, confidence = value["assertion"], value["confidence"]
    if not isinstance(assertion, str) or assertion not in {"explicit", "inferred"}:
        _error(errors, "invalid_assertion", path + " has an invalid assertion.")
    if not isinstance(confidence, str) or confidence not in {"high", "medium", "low"}:
        _error(errors, "invalid_confidence", path + " has an invalid confidence.")
    uncertainty = value["uncertainty"]
    if uncertainty is not None and not isinstance(uncertainty, str):
        _error(errors, "invalid_uncertainty", path + " uncertainty must be a string or null.")
    if isinstance(confidence, str) and confidence in {"medium", "low"} and not (
        isinstance(uncertainty, str) and uncertainty.strip()
    ):
        _error(errors, "missing_uncertainty", path + " requires an uncertainty explanation.")
    evidence_items = value["evidence"]
    if not isinstance(evidence_items, list) or not evidence_items:
        _error(errors, "missing_evidence", path + " requires at least one evidence entry.")
        return
    quotes = []
    for index, ev in enumerate(evidence_items):
        ep = path + ".evidence[" + str(index) + "]"
        if not isinstance(ev, dict) or set(ev) != EVIDENCE_KEYS:
            _error(errors, "invalid_evidence_shape", ep + " has invalid fields.")
            continue
        quote, source = ev["source_text"], ev["source_type"]
        if not isinstance(quote, str) or not quote:
            _error(errors, "empty_evidence", ep + " source_text must not be empty.")
            continue
        quotes.append(quote)
        if source == "resume_text":
            if ev["clarification_id"] is not None:
                _error(errors, "invalid_resume_provenance", ep + " must not reference a clarification.")
            if quote not in text:
                _error(errors, "evidence_not_found", ep + " quote does not occur in the resume.")
            start, end = ev["line_start"], ev["line_end"]
            if (start is None) != (end is None):
                _error(errors, "invalid_evidence_lines", ep + " line positions must both be null or integers.")
            elif start is not None:
                lines = text.splitlines()
                valid_lines = (
                    isinstance(start, int) and not isinstance(start, bool)
                    and isinstance(end, int) and not isinstance(end, bool)
                    and 1 <= start <= end <= len(lines)
                )
                if not valid_lines or quote not in "\n".join(lines[start - 1:end]):
                    _error(errors, "invalid_evidence_lines", ep + " line positions do not support the quote.")
        elif source == "user_clarification":
            if ev["line_start"] is not None or ev["line_end"] is not None:
                _error(errors, "invalid_clarification_lines", ep + " clarification lines must be null.")
            identifier = ev["clarification_id"]
            if not isinstance(identifier, str) or identifier not in clarifications:
                _error(errors, "invalid_clarification_reference", ep + " refers to an unknown clarification.")
            elif quote not in clarifications[identifier]:
                _error(errors, "evidence_not_found", ep + " quote does not occur in its clarification.")
        else:
            _error(errors, "invalid_evidence_source", ep + " has an unknown source_type.")
    evidence_text = "\n".join(quotes)
    if assertion == "explicit":
        if isinstance(item, str):
            normalized_quotes = [
                re.sub(r"^(?:[-*•]\s+|\d+[.)]\s+)", "", quote.strip()).strip()
                for quote in quotes
            ]
            supported = (
                item in evidence_text
                or evidence_text in item
                or all(
                    quote and (quote in item or item in quote)
                    for quote in normalized_quotes
                )
            )
            if "\n" in item:
                supported = all(
                    segment in evidence_text
                    or any(segment in quote or quote in segment for quote in normalized_quotes)
                    for segment in item.splitlines()
                    if segment
                )
            if not supported:
                _error(errors, "unsupported_fact_value", path + " explicit value is not present in its evidence.")
        elif isinstance(item, (int, float)) and not isinstance(item, bool):
            variants = {str(item)}
            if isinstance(item, float) and item.is_integer():
                variants.add(str(int(item)))
            numeric_supported = any(
                re.search(r"(?<![\w.])" + re.escape(value) + r"(?:\s*\+)?\s*(?:years?|yrs?)\b", evidence_text, re.I)
                or re.search(r"(?<![\w.])" + re.escape(value) + r"\s*-\s*year\b", evidence_text, re.I)
                for value in variants
            )
            if "years_experience" not in path:
                numeric_supported = any(
                    re.search(r"(?<![\w.])" + re.escape(value) + r"(?![\w.])", evidence_text)
                    for value in variants
                )
            if not numeric_supported:
                _error(errors, "unsupported_fact_value", path + " explicit numeric value is not present in its evidence.")
        elif isinstance(item, bool):
            lowered = evidence_text.lower()
            if "is_current" not in path:
                supported = (
                    item and any(token in lowered for token in ("true",))
                ) or (
                    not item and any(token in lowered for token in ("false",))
                )
            elif item:
                supported = bool(re.search(
                    r"(?:\b(?:present|current|now)\b|\bcurrently\b|\bcurrent role\b)",
                    lowered,
                )) and (
                    bool(re.search(
                        r"(?:\b(?:work|role|position|employment|job|experience)\b)",
                        lowered,
                    ))
                    or bool(re.search(
                        r"\b\d{4}\s*[-–—]\s*(?:present|current|now)\b",
                        lowered,
                    ))
                )
            else:
                supported = bool(re.search(
                    r"(?:\bformer\b|\bended\b|\bleft\b|\bnot current\b|\bfalse\b)",
                    lowered,
                ))
            if not supported:
                _error(errors, "unsupported_fact_value", path + " explicit boolean value is not present in its evidence.")


def validate_document(document, resume_text):
    """Return all schema and evidence errors without mutating document."""
    errors = []
    required = {"schema_version", "resume", "user_clarifications", "extraction_metadata"}
    if not isinstance(document, dict) or set(document) != required:
        return [{"code": "invalid_document_shape", "message": "Document keys do not match schema version 1.0."}]
    if document["schema_version"] != "1.0":
        _error(errors, "unsupported_schema_version", "schema_version must be 1.0.")
    if not isinstance(resume_text, str):
        resume_text = ""
        _error(errors, "invalid_resume_text", "Original resume text must be provided for evidence validation.")

    clarification_map = {}
    clarifications = document["user_clarifications"]
    if not isinstance(clarifications, list):
        clarifications = []
        _error(errors, "invalid_clarifications", "user_clarifications must be an array.")
    for item in clarifications:
        if not isinstance(item, dict) or set(item) != {"id", "text"}:
            _error(errors, "invalid_clarification", "Each clarification must contain only id and text.")
            continue
        identifier, value = item["id"], item["text"]
        if not isinstance(identifier, str) or not identifier or not isinstance(value, str) or not value:
            _error(errors, "invalid_clarification", "Clarification IDs and text must be non-empty strings.")
        elif identifier in clarification_map:
            _error(errors, "duplicate_clarification_id", "Clarification IDs must be unique.")
        else:
            clarification_map[identifier] = value

    resume = document["resume"]
    if not isinstance(resume, dict) or set(resume) != RESUME_KEYS:
        _error(errors, "invalid_resume_shape", "Resume fields do not match the documented sections.")
        resume = {}

    def check(value, expected, path):
        _fact(value, expected, path, resume_text, clarification_map, errors)

    contact = resume.get("contact_information")
    if not isinstance(contact, dict) or set(contact) != CONTACT_KEYS:
        _error(errors, "invalid_contact_shape", "contact_information fields do not match the contract.")
    else:
        for key in CONTACT_KEYS - {"other_urls"}:
            check(contact[key], str, "contact_information." + key)
        urls = contact["other_urls"]
        if not isinstance(urls, list):
            _error(errors, "invalid_collection", "contact_information.other_urls must be an array.")
        else:
            for index, value in enumerate(urls):
                check(value, str, "contact_information.other_urls[" + str(index) + "]")
    check(resume.get("professional_summary"), str, "professional_summary")

    for section, keys in RECORD_KEYS.items():
        records = resume.get(section)
        if not isinstance(records, list):
            _error(errors, "invalid_collection", section + " must be an array.")
            continue
        ids = set()
        for index, record in enumerate(records):
            path = section + "[" + str(index) + "]"
            if not isinstance(record, dict) or set(record) != keys:
                _error(errors, "invalid_record_shape", path + " fields do not match the contract.")
                continue
            if section in {"work_experience", "projects"}:
                identifier = record["id"]
                if not isinstance(identifier, str) or not identifier:
                    _error(errors, "invalid_structural_id", path + ".id must be a non-empty string.")
                elif identifier in ids:
                    _error(errors, "duplicate_structural_id", section + " IDs must be unique.")
                else:
                    ids.add(identifier)
            for key, value in record.items():
                field_path = path + "." + key
                if key == "id" or key == "related_experience_id":
                    continue
                if key in {"responsibilities", "technologies"}:
                    if not isinstance(value, list):
                        _error(errors, "invalid_collection", field_path + " must be an array.")
                    else:
                        for item_index, item in enumerate(value):
                            check(item, str, field_path + "[" + str(item_index) + "]")
                elif key == "years_experience":
                    check(value, (int, float), field_path)
                elif key == "is_current":
                    check(value, bool, field_path)
                else:
                    check(value, str, field_path)

    work_items = resume.get("work_experience", [])
    if not isinstance(work_items, list):
        work_items = []
    experience_ids = {
        item["id"] for item in work_items
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    achievement_items = resume.get("achievements", [])
    if not isinstance(achievement_items, list):
        achievement_items = []
    for index, item in enumerate(achievement_items):
        if isinstance(item, dict):
            ref = item.get("related_experience_id")
            if ref is not None and (not isinstance(ref, str) or ref not in experience_ids):
                _error(errors, "invalid_structural_reference", "Achievement references an unknown work experience ID.")

    metadata = document["extraction_metadata"]
    if not isinstance(metadata, dict) or set(metadata) != META_KEYS:
        _error(errors, "invalid_metadata_shape", "Extraction metadata fields do not match the contract.")
        return errors
    if metadata["input_format"] != "txt":
        _error(errors, "unsupported_input_format", "Only TXT input is supported by schema version 1.0.")
    if not isinstance(metadata["extraction_status"], str) or metadata["extraction_status"] not in {
        "complete", "partial", "failed",
    }:
        _error(errors, "invalid_extraction_status", "Invalid extraction_status.")
    if not isinstance(metadata["validation_status"], str) or metadata["validation_status"] not in {
        "not_run", "valid", "valid_with_warnings", "invalid",
    }:
        _error(errors, "invalid_validation_status", "Invalid validation_status.")
    for key in ("warnings", "validation_errors"):
        items = metadata[key]
        if not isinstance(items, list):
            _error(errors, "invalid_" + key, key + " must be an array.")
            continue
        for item in items:
            if not isinstance(item, dict) or set(item) != {"code", "message"}:
                _error(errors, "invalid_" + key, "Each " + key + " item needs code and message.")
            elif not isinstance(item["code"], str) or not isinstance(item["message"], str):
                _error(errors, "invalid_" + key, key + " code and message must be strings.")
            elif key == "validation_errors":
                _error(errors, item["code"], item["message"])
    return errors


def validate_and_mark(document, resume_text):
    errors = validate_document(document, resume_text)
    metadata = document.get("extraction_metadata") if isinstance(document, dict) else None
    if not isinstance(metadata, dict):
        document = _empty_document()
        document["extraction_metadata"]["validation_errors"] = errors
        return document
    metadata["validation_errors"] = errors
    metadata["validation_status"] = (
        "invalid" if errors else "valid_with_warnings" if metadata.get("warnings") else "valid"
    )
    return document


def main():
    try:
        request = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        document, resume_text = _empty_document(), ""
    else:
        if isinstance(request, dict):
            document, resume_text = request.get("document"), request.get("resume_text")
        else:
            document, resume_text = None, ""
        if document is None:
            document = _empty_document()
    document = validate_and_mark(document, resume_text)
    sys.stdout.write(json.dumps(document, ensure_ascii=False, indent=2) + "\n")
    return 1 if document["extraction_metadata"]["validation_status"] == "invalid" else 0


if __name__ == "__main__":
    sys.exit(main())
