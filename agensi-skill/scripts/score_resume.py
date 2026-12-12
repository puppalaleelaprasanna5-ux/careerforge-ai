"""Deterministic CareerForge compatibility scoring; UTF-8 JSON request on stdin.

Request keys: resume_text, resume_document, job_description, criteria. For a
valid_with_warnings resume, also provide warnings_reviewed=true and a
warning_review_note.
Each criterion supplies id, dimension, requirement, requirement_status,
hard_gate, job_evidence, match_rating, explanation, and resume_evidence.
Ratings are pre-assessed inputs (1, 0.5, 0, or null for unknown); this script
validates their structure/evidence and performs rubric arithmetic, not semantic
matching.
"""

import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

RUBRIC_VERSION = "careerforge-ats-1.0-proposed"
DIMENSIONS = {
    "required_skills": Decimal("35"),
    "preferred_skills": Decimal("10"),
    "relevant_experience": Decimal("20"),
    "responsibilities": Decimal("15"),
    "education_certifications": Decimal("10"),
    "contextual_keywords": Decimal("10"),
}
FACT_KEYS = {"value", "assertion", "confidence", "uncertainty", "evidence"}
EVIDENCE_KEYS = {
    "source_type", "source_text", "line_start", "line_end", "clarification_id",
}
RESUME_KEYS = {
    "contact_information", "professional_summary", "skills", "education",
    "work_experience", "projects", "certifications", "achievements",
}
META_KEYS = {
    "input_format", "extraction_status", "validation_status", "warnings",
    "validation_errors",
}
CRITERION_KEYS = {
    "id", "dimension", "requirement", "requirement_status", "hard_gate",
    "job_evidence", "match_rating", "explanation", "resume_evidence",
}
JOB_EVIDENCE_KEYS = {"source_text", "line_start", "line_end"}
RESUME_REFERENCE_KEYS = {"fact_path", "evidence_index"}
ROUNDING = Decimal("0.1")


def _number(value):
    return float(value)


def _round_one(value):
    return value.quantize(ROUNDING, rounding=ROUND_HALF_UP)


def _result(status, reasons=None, errors=None):
    return {
        "rubric_version": RUBRIC_VERSION,
        "status": status,
        "score": None,
        "maximum_score": None,
        "uncapped_score_unrounded": None,
        "uncapped_score": None,
        "assessable_coverage_percent": None,
        "required_skill_coverage_percent": None,
        "dimension_breakdown": [],
        "criteria": [],
        "applied_cap": None,
        "refusal_reasons": reasons or [],
        "input_errors": errors or [],
        "limitations": [
            "Criterion classifications, match ratings, and explanations are supplied as structured inputs; semantic judgments are not independently performed by this scoring engine."
        ],
    }


def _problem(code, message):
    return {"code": code, "message": message}


def _fact_map(value, path, result):
    if isinstance(value, dict):
        if set(value) == FACT_KEYS:
            result[path] = value
            return
        for key, child in value.items():
            _fact_map(child, path + "." + key, result)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _fact_map(child, path + "[" + str(index) + "]", result)


def _validate_document(document, resume_text, warnings_reviewed, warning_review_note, errors):
    required = {"schema_version", "resume", "user_clarifications", "extraction_metadata"}
    if not isinstance(document, dict) or set(document) != required:
        errors.append(_problem("invalid_resume_document", "Resume document keys do not match schema version 1.0."))
        return {}, {}
    if document.get("schema_version") != "1.0":
        errors.append(_problem("unsupported_schema_version", "Only resume schema version 1.0 is supported."))
    resume = document.get("resume")
    if not isinstance(resume, dict) or set(resume) != RESUME_KEYS:
        errors.append(_problem("invalid_resume_shape", "Resume sections do not match schema version 1.0."))
        resume = {}
    metadata = document.get("extraction_metadata")
    if not isinstance(metadata, dict) or set(metadata) != META_KEYS:
        errors.append(_problem("invalid_resume_metadata", "Resume extraction metadata has an invalid shape."))
        metadata = {}
    else:
        if metadata.get("input_format") != "txt":
            errors.append(_problem("unsupported_resume_format", "Only validated TXT resume documents are supported."))
        if metadata.get("extraction_status") != "complete":
            return {}, {"code": "resume_extraction_incomplete", "message": "Resume extraction is not complete."}
        validation_status = metadata.get("validation_status")
        if not isinstance(validation_status, str) or validation_status not in {"valid", "valid_with_warnings"}:
            return {}, {"code": "resume_not_validated", "message": "Resume validation status is not eligible for scoring."}
        if not isinstance(metadata.get("warnings"), list) or not isinstance(metadata.get("validation_errors"), list):
            errors.append(_problem("invalid_resume_metadata", "Warnings and validation_errors must be arrays."))
        elif metadata["validation_errors"]:
            return {}, {"code": "resume_validation_errors", "message": "Resume document contains validation errors."}
        elif metadata["validation_status"] == "valid_with_warnings" and metadata["warnings"]:
            if warnings_reviewed is not True or not isinstance(warning_review_note, str) or not warning_review_note.strip():
                return {}, {
                    "code": "resume_warnings_not_reviewed",
                    "message": "Review resume warnings for relevance and provide warnings_reviewed=true with a non-empty warning_review_note.",
                }

    clarification_map = {}
    clarifications = document.get("user_clarifications")
    if not isinstance(clarifications, list):
        errors.append(_problem("invalid_clarifications", "user_clarifications must be an array."))
        clarifications = []
    for item in clarifications:
        if (
            not isinstance(item, dict) or set(item) != {"id", "text"}
            or not isinstance(item.get("id"), str) or not item["id"]
            or not isinstance(item.get("text"), str) or not item["text"]
            or item["id"] in clarification_map
        ):
            errors.append(_problem("invalid_clarification", "Clarifications must have unique non-empty string IDs and text."))
        else:
            clarification_map[item["id"]] = item["text"]

    if not isinstance(resume_text, str) or not resume_text:
        errors.append(_problem("invalid_resume_text", "Original resume text is required for evidence verification."))
    fact_map = {}
    _fact_map(resume, "resume", fact_map)
    return fact_map, None


def _evidence_atom(evidence, fact_path):
    source = evidence["source_type"]
    if source == "resume_text":
        section = fact_path.split(".", 2)[1].split("[", 1)[0]
        location = section
    elif source == "user_clarification":
        location = evidence["clarification_id"]
    else:
        location = evidence["source_text"]
    return source, location, evidence["source_text"]


def _verify_evidence(evidence, resume_text, clarification_map, errors, label):
    if not isinstance(evidence, dict) or set(evidence) != EVIDENCE_KEYS:
        errors.append(_problem("invalid_resume_evidence", label + " has an invalid evidence shape."))
        return False
    quote = evidence.get("source_text")
    source = evidence.get("source_type")
    start, end = evidence.get("line_start"), evidence.get("line_end")
    identifier = evidence.get("clarification_id")
    if not isinstance(quote, str) or not quote:
        errors.append(_problem("empty_resume_evidence", label + " source_text must be a non-empty exact excerpt."))
        return False
    if source == "resume_text":
        if identifier is not None or quote not in resume_text:
            errors.append(_problem("unsupported_resume_evidence", label + " is not an exact resume excerpt or has invalid provenance."))
            return False
        if (start is None) != (end is None):
            errors.append(_problem("invalid_resume_evidence_lines", label + " line positions must both be null or integers."))
            return False
        if start is not None:
            lines = resume_text.splitlines()
            valid = (
                isinstance(start, int) and not isinstance(start, bool)
                and isinstance(end, int) and not isinstance(end, bool)
                and 1 <= start <= end <= len(lines)
                and quote in "\n".join(lines[start - 1:end])
            )
            if not valid:
                errors.append(_problem("invalid_resume_evidence_lines", label + " line positions do not support the quote."))
                return False
        return True
    if source == "user_clarification":
        if start is not None or end is not None or not isinstance(identifier, str):
            errors.append(_problem("invalid_clarification_provenance", label + " has invalid clarification provenance."))
            return False
        clarification = clarification_map.get(identifier)
        if clarification is None or quote not in clarification:
            errors.append(_problem("unsupported_clarification_evidence", label + " is not an exact excerpt from its referenced clarification."))
            return False
        return True
    errors.append(_problem("invalid_resume_evidence_source", label + " has an unsupported source_type."))
    return False


NEGATION_WORDS = {
    "no", "not", "never", "without", "neither", "cannot", "can't", "couldn't",
    "didn't", "doesn't", "don't", "hasn't", "haven't", "isn't", "aren't",
    "wasn't", "weren't", "won't", "lack", "lacks", "lacked", "lacking",
}


def _matches(text, value):
    start = r"(?<!\w)" if value[:1].isalnum() else ""
    end = r"(?!\w)" if value[-1:].isalnum() else ""
    return list(re.finditer(start + re.escape(value) + end, text, re.I))


def _negated(text, match):
    words = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
    before = words.findall(text[max(0, match.start() - 100):match.start()])
    after = words.findall(text[match.end():match.end() + 80])
    return bool(
        NEGATION_WORDS.intersection(word.casefold() for word in before[-5:])
        or NEGATION_WORDS.intersection(word.casefold() for word in after[:4])
    )


def _evidence_context(item, resume_text, clarification_map):
    quote = item["source_text"]
    if item["source_type"] == "user_clarification":
        return clarification_map[item["clarification_id"]]
    lines = resume_text.splitlines()
    start, end = item["line_start"], item["line_end"]
    if start is not None:
        return "\n".join(lines[start - 1:end])
    contexts = [line for line in lines if quote in line]
    return "\n".join(contexts) if contexts else quote


def _string_value_supported(value, evidence, contexts):
    segments = [part for part in value.splitlines() if part] or [value]
    for segment in segments:
        found = False
        for item, context in zip(evidence, contexts):
            quote_matches = _matches(item["source_text"], segment)
            if not quote_matches:
                continue
            context_matches = _matches(context, segment)
            if not context_matches:
                context_matches = quote_matches
                context = item["source_text"]
            if any(_negated(context, match) for match in context_matches):
                return False
            found = True
        if not found:
            return False
    return True


def _unnegated_evidence(pattern, evidence, contexts):
    for item, context in zip(evidence, contexts):
        if not re.search(pattern, item["source_text"], re.I):
            continue
        matches = list(re.finditer(pattern, context, re.I))
        if not matches:
            matches = list(re.finditer(pattern, item["source_text"], re.I))
            context = item["source_text"]
        if any(_negated(context, match) for match in matches):
            return False
        if matches:
            return True
    return False


def _fact_value_supported(fact, evidence, resume_text, clarification_map):
    value = fact.get("value")
    if not isinstance(value, (str, int, float, bool)):
        return False
    quotes = [item["source_text"] for item in evidence]
    text = "\n".join(quotes)
    if fact.get("assertion") != "explicit":
        return True
    contexts = [_evidence_context(item, resume_text, clarification_map) for item in evidence]
    if isinstance(value, str):
        return _string_value_supported(value, evidence, contexts)
    if isinstance(value, bool):
        if value:
            return (
                _unnegated_evidence(r"\b(?:present|current|currently|now)\b", evidence, contexts)
                and bool(re.search(r"\b(?:work|role|position|employment|job|experience)\b", text, re.I))
            )
        return bool(
            re.search(r"\bnot\s+current\b", text, re.I)
            or _unnegated_evidence(r"\b(?:former|ended|left|false)\b", evidence, contexts)
        )
    variants = {str(value)}
    if isinstance(value, float) and value.is_integer():
        variants.add(str(int(value)))
    if "years_experience" in fact.get("_path", ""):
        patterns = (
            r"(?<![\w.])" + re.escape(token) + r"(?:\s*\+)?\s*(?:years?|yrs?)\b"
            for token in variants
        )
    else:
        patterns = (
            r"(?<![\w.])" + re.escape(token) + r"(?![\w.])"
            for token in variants
        )
    return any(_unnegated_evidence(pattern, evidence, contexts) for pattern in patterns)


def _verify_fact(fact, path, resume_text, clarification_map, errors):
    if not isinstance(fact, dict) or set(fact) != FACT_KEYS:
        errors.append(_problem("invalid_resume_fact", path + " is not a schema v1.0 Fact."))
        return []
    value = fact.get("value")
    if value is None or not isinstance(value, (str, int, float, bool)):
        errors.append(_problem("invalid_resume_fact_value", path + " has an unsupported value type."))
        return []
    if not isinstance(fact.get("assertion"), str) or fact["assertion"] not in {"explicit", "inferred"}:
        errors.append(_problem("invalid_resume_assertion", path + " has an invalid assertion."))
    if not isinstance(fact.get("confidence"), str) or fact["confidence"] not in {"high", "medium", "low"}:
        errors.append(_problem("invalid_resume_confidence", path + " has an invalid confidence."))
    if fact.get("confidence") in ("medium", "low") and not (
        isinstance(fact.get("uncertainty"), str) and fact["uncertainty"].strip()
    ):
        errors.append(_problem("missing_resume_uncertainty", path + " requires an uncertainty explanation."))
    evidence = fact.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        errors.append(_problem("missing_resume_evidence", path + " requires evidence."))
        return []
    valid_evidence = []
    for index, item in enumerate(evidence):
        if _verify_evidence(item, resume_text, clarification_map, errors, path + ".evidence[" + str(index) + "]"):
            valid_evidence.append(item)
    fact_with_path = dict(fact)
    fact_with_path["_path"] = path
    if fact.get("assertion") == "explicit" and not _fact_value_supported(
        fact_with_path, valid_evidence, resume_text, clarification_map
    ):
        errors.append(_problem("unsupported_resume_fact_value", path + " explicit value is unsupported by its evidence."))
    return valid_evidence


def _job_evidence_valid(item, job_description, errors, label):
    if not isinstance(item, dict) or set(item) != JOB_EVIDENCE_KEYS:
        errors.append(_problem("invalid_job_evidence", label + " has an invalid job evidence shape."))
        return False
    quote, start, end = item.get("source_text"), item.get("line_start"), item.get("line_end")
    if not isinstance(quote, str) or not quote or quote not in job_description:
        errors.append(_problem("unsupported_job_evidence", label + " is not an exact job-description excerpt."))
        return False
    if (start is None) != (end is None):
        errors.append(_problem("invalid_job_evidence_lines", label + " line positions must both be null or integers."))
        return False
    if start is not None:
        lines = job_description.splitlines()
        if not (
            isinstance(start, int) and not isinstance(start, bool)
            and isinstance(end, int) and not isinstance(end, bool)
            and 1 <= start <= end <= len(lines)
            and quote in "\n".join(lines[start - 1:end])
        ):
            errors.append(_problem("invalid_job_evidence_lines", label + " line positions do not support the quote."))
            return False
    return True


def _validate_criteria(criteria, fact_map, resume_text, job_description, clarification_map, errors):
    if not isinstance(criteria, list):
        errors.append(_problem("invalid_criteria", "criteria must be an array."))
        return []
    if not criteria:
        return []
    ids, definitions, normalized = set(), set(), []
    evidence_owners = {}
    for index, criterion in enumerate(criteria):
        label = "criteria[" + str(index) + "]"
        if not isinstance(criterion, dict) or set(criterion) != CRITERION_KEYS:
            errors.append(_problem("invalid_criterion_shape", label + " must contain exactly the documented scoring input fields."))
            continue
        identifier = criterion.get("id")
        dimension = criterion.get("dimension")
        requirement = criterion.get("requirement")
        status = criterion.get("requirement_status")
        hard_gate = criterion.get("hard_gate")
        rating = criterion.get("match_rating")
        explanation = criterion.get("explanation")
        if not isinstance(identifier, str) or not identifier.strip() or identifier in ids:
            errors.append(_problem("invalid_criterion_id", label + " has an empty or duplicate ID."))
        else:
            ids.add(identifier)
        valid_dimension = isinstance(dimension, str) and dimension in DIMENSIONS
        if not valid_dimension:
            errors.append(_problem("invalid_dimension", label + " has an unsupported dimension."))
        if not isinstance(requirement, str) or not requirement.strip():
            errors.append(_problem("invalid_requirement", label + " requires non-empty requirement text."))
        else:
            definition = (
                dimension if isinstance(dimension, str) else repr(dimension),
                re.sub(r"\s+", " ", requirement.casefold()).strip(),
            )
            if definition in definitions:
                errors.append(_problem("duplicate_criterion", label + " duplicates a criterion in the same dimension."))
            definitions.add(definition)
        if not isinstance(status, str) or status not in {"required", "preferred", "other"}:
            errors.append(_problem("invalid_requirement_status", label + " has an invalid requirement_status."))
        if dimension == "required_skills" and status != "required":
            errors.append(_problem("invalid_requirement_status", label + " required_skills must have required status."))
        if dimension == "preferred_skills" and status != "preferred":
            errors.append(_problem("invalid_requirement_status", label + " preferred_skills must have preferred status."))
        if type(hard_gate) is not bool or hard_gate and status != "required":
            errors.append(_problem("invalid_hard_gate", label + " hard_gate must be boolean and only required criteria may be hard gates."))
        valid_rating = rating is None or (
            type(rating) in (int, float)
            and Decimal(str(rating)) in {Decimal("0"), Decimal("0.5"), Decimal("1")}
        )
        if not valid_rating:
            errors.append(_problem("invalid_match_rating", label + " match_rating must be 1, 0.5, 0, or null for unknown."))
        if not isinstance(explanation, str) or not explanation.strip():
            errors.append(_problem("missing_explanation", label + " requires a non-empty explanation."))

        job_evidence = criterion.get("job_evidence")
        if not isinstance(job_evidence, list) or not job_evidence:
            errors.append(_problem("missing_job_evidence", label + " requires exact job-description evidence."))
        else:
            for ev_index, item in enumerate(job_evidence):
                _job_evidence_valid(item, job_description, errors, label + ".job_evidence[" + str(ev_index) + "]")

        refs = criterion.get("resume_evidence")
        if not isinstance(refs, list):
            errors.append(_problem("invalid_resume_references", label + " resume_evidence must be an array."))
            refs = []
        if valid_rating and rating in (0.5, 1, 1.0) and not refs:
            errors.append(_problem("missing_match_evidence", label + " non-zero ratings require resume evidence."))
        if rating == 0 and refs:
            errors.append(_problem("unexpected_match_evidence", label + " not-demonstrated criteria must not cite supporting resume facts."))
        resolved = []
        seen_refs = set()
        for ref_index, ref in enumerate(refs):
            ref_label = label + ".resume_evidence[" + str(ref_index) + "]"
            if not isinstance(ref, dict) or set(ref) != RESUME_REFERENCE_KEYS:
                errors.append(_problem("invalid_resume_reference", ref_label + " must contain fact_path and evidence_index."))
                continue
            path, evidence_index = ref.get("fact_path"), ref.get("evidence_index")
            if not isinstance(path, str) or path not in fact_map:
                errors.append(_problem("unknown_fact_path", ref_label + " does not refer to a resume Fact."))
                continue
            if not isinstance(evidence_index, int) or isinstance(evidence_index, bool):
                errors.append(_problem("invalid_evidence_index", ref_label + " evidence_index must be an integer."))
                continue
            ref_key = (path, evidence_index)
            if ref_key in seen_refs:
                errors.append(_problem("duplicate_resume_reference", ref_label + " duplicates an evidence reference."))
                continue
            seen_refs.add(ref_key)
            fact = fact_map[path]
            verified = _verify_fact(fact, path, resume_text, clarification_map, errors)
            if evidence_index < 0 or evidence_index >= len(verified):
                errors.append(_problem("invalid_evidence_index", ref_label + " refers to unavailable evidence."))
                continue
            evidence = verified[evidence_index]
            atom = _evidence_atom(evidence, path)
            owner = evidence_owners.get(atom)
            if owner is not None and owner != identifier:
                errors.append(_problem(
                    "double_counted_evidence",
                    ref_label + " reuses an evidence item already allocated to criterion " + owner + ".",
                ))
            else:
                evidence_owners[atom] = identifier
            resolved.append({
                "fact_path": path,
                "value": fact["value"],
                "assertion": fact["assertion"],
                "confidence": fact["confidence"],
                "evidence": evidence,
            })
            if rating in (1, 1.0) and (
                fact.get("assertion") != "explicit" or fact.get("confidence") != "high"
            ):
                errors.append(_problem("unsupported_full_match", label + " full matches require explicit high-confidence facts."))
            if rating == 0.5 and fact.get("confidence") == "low":
                errors.append(_problem("unsupported_partial_match", label + " low-confidence facts must be rated unknown."))
        normalized.append({
            "id": identifier,
            "dimension": dimension,
            "requirement": requirement,
            "requirement_status": status,
            "hard_gate": hard_gate,
            "match_rating": None if rating is None else Decimal(str(rating)),
            "explanation": explanation,
            "job_evidence": job_evidence if isinstance(job_evidence, list) else [],
            "resume_evidence": resolved,
        })
    return normalized


def _score(criteria):
    active = [key for key in DIMENSIONS if any(item["dimension"] == key for item in criteria)]
    if not active:
        return None
    total_base = sum((DIMENSIONS[key] for key in active), Decimal("0"))
    active_weights = {
        key: DIMENSIONS[key] * Decimal("100") / total_base for key in active
    }
    counts = {key: sum(item["dimension"] == key for item in criteria) for key in active}
    criterion_weights = {
        item["id"]: active_weights[item["dimension"]] / counts[item["dimension"]]
        for item in criteria
    }
    assessable_weight = sum(
        (criterion_weights[item["id"]] for item in criteria if item["match_rating"] is not None),
        Decimal("0"),
    )
    coverage = assessable_weight
    required = [item for item in criteria if item["dimension"] == "required_skills"]
    required_coverage = None
    if required:
        required_sum = sum(
            (item["match_rating"] for item in required if item["match_rating"] is not None),
            Decimal("0"),
        )
        required_coverage = required_sum * Decimal("100") / len(required)

    reasons = []
    if coverage < Decimal("80"):
        reasons.append(_problem("insufficient_coverage", "Less than 80% of allocated criterion weight is assessable."))
    if any(item["hard_gate"] and item["match_rating"] is None for item in criteria):
        reasons.append(_problem("unknown_hard_gate", "An explicit mandatory hard-gate criterion is unknown."))
    if assessable_weight == 0:
        reasons.append(_problem("no_assessable_criteria", "No criteria are assessable."))
    if reasons:
        return {
            "refusal_reasons": reasons,
            "coverage": coverage,
            "required_coverage": required_coverage,
            "active_weights": active_weights,
            "criterion_weights": criterion_weights,
            "assessable_weight": assessable_weight,
            "dimension_points": None,
            "criterion_points": None,
            "uncapped_unrounded": None,
            "uncapped_rounded": None,
            "cap": None,
            "final": None,
        }

    numerator = sum(
        (
            criterion_weights[item["id"]] * item["match_rating"]
            for item in criteria if item["match_rating"] is not None
        ),
        Decimal("0"),
    )
    uncapped = numerator * Decimal("100") / assessable_weight
    uncapped_rounded = _round_one(uncapped)
    cap_value, cap_reason = None, None
    if any(item["hard_gate"] and item["match_rating"] == 0 for item in criteria):
        cap_value, cap_reason = Decimal("49"), "An explicit mandatory hard-gate criterion was assessable but not demonstrated."
    elif required_coverage is not None and required_coverage < Decimal("50"):
        cap_value, cap_reason = Decimal("59"), "Required-skill coverage is below 50%."
    elif required_coverage is not None and required_coverage < Decimal("80"):
        cap_value, cap_reason = Decimal("74"), "Required-skill coverage is at least 50% and below 80%."
    final = min(uncapped_rounded, cap_value) if cap_value is not None else uncapped_rounded

    dimension_points = {}
    for dimension in active:
        dim_num = sum(
            (
                criterion_weights[item["id"]] * item["match_rating"]
                for item in criteria
                if item["dimension"] == dimension and item["match_rating"] is not None
            ),
            Decimal("0"),
        )
        dimension_points[dimension] = dim_num * Decimal("100") / assessable_weight
    criterion_points = {
        item["id"]: (
            criterion_weights[item["id"]] * item["match_rating"] * Decimal("100") / assessable_weight
            if item["match_rating"] is not None else None
        )
        for item in criteria
    }
    return {
        "refusal_reasons": [],
        "coverage": coverage,
        "required_coverage": required_coverage,
        "active_weights": active_weights,
        "criterion_weights": criterion_weights,
        "assessable_weight": assessable_weight,
        "dimension_points": dimension_points,
        "criterion_points": criterion_points,
        "uncapped_unrounded": uncapped,
        "uncapped_rounded": uncapped_rounded,
        "cap": {"value": cap_value, "reason": cap_reason} if cap_value is not None else None,
        "final": final,
    }


def score_request(request):
    if not isinstance(request, dict):
        return _result("invalid_input", errors=[_problem("invalid_request", "Request must be a JSON object.")])
    required_request = {"resume_text", "resume_document", "job_description", "criteria"}
    allowed_request = required_request | {"warnings_reviewed", "warning_review_note"}
    if not required_request.issubset(request) or not set(request).issubset(allowed_request):
        return _result("invalid_input", errors=[_problem("invalid_request_shape", "Request keys do not match the scoring input contract.")])
    resume_text = request.get("resume_text")
    job_description = request.get("job_description")
    if not isinstance(job_description, str) or not job_description.strip():
        return _result("refused", reasons=[_problem("missing_job_description", "A complete readable job description is required.")])
    errors = []
    fact_map, refusal = _validate_document(
        request.get("resume_document"),
        resume_text,
        request.get("warnings_reviewed"),
        request.get("warning_review_note"),
        errors,
    )
    if refusal:
        return _result("refused", reasons=[refusal], errors=errors)
    if errors:
        return _result("invalid_input", errors=errors)

    document = request["resume_document"]
    clarification_map = {
        item["id"]: item["text"] for item in document["user_clarifications"]
    }
    criteria = _validate_criteria(
        request.get("criteria"), fact_map, resume_text, job_description,
        clarification_map, errors,
    )
    if not criteria:
        if request.get("criteria") == [] and not errors:
            return _result("refused", reasons=[_problem("no_criteria", "No structured job criteria were provided.")])
    if errors:
        return _result("invalid_input", errors=errors)

    calculation = _score(criteria)
    if calculation is None:
        return _result("refused", reasons=[_problem("no_criteria", "No scoreable job criteria were provided.")])
    refused = bool(calculation["refusal_reasons"])
    output = _result(
        "refused" if refused else "scored",
        reasons=calculation["refusal_reasons"],
    )
    output["assessable_coverage_percent"] = _number(calculation["coverage"])
    output["required_skill_coverage_percent"] = (
        _number(calculation["required_coverage"])
        if calculation["required_coverage"] is not None else None
    )
    output["dimension_breakdown"] = []
    for dimension, base_weight in DIMENSIONS.items():
        active_weight = calculation["active_weights"].get(dimension, Decimal("0"))
        dimension_items = [item for item in criteria if item["dimension"] == dimension]
        assessable = sum(item["match_rating"] is not None for item in dimension_items)
        row = {
            "dimension": dimension,
            "base_weight": _number(base_weight),
            "active_weight": _number(active_weight),
            "criterion_count": len(dimension_items),
            "assessable_count": assessable,
            "points_awarded": None,
        }
        if not refused:
            points = calculation["dimension_points"].get(dimension, Decimal("0"))
            row["points_awarded"] = _number(points)
        output["dimension_breakdown"].append(row)

    for item in criteria:
        row = {
            "id": item["id"],
            "dimension": item["dimension"],
            "requirement": item["requirement"],
            "requirement_status": item["requirement_status"],
            "hard_gate": item["hard_gate"],
            "match_rating": _number(item["match_rating"]) if item["match_rating"] is not None else None,
            "explanation": item["explanation"],
            "allocated_weight": _number(calculation["criterion_weights"][item["id"]]),
            "points_awarded": None,
            "job_evidence": item["job_evidence"],
            "resume_evidence": item["resume_evidence"],
        }
        if not refused:
            points = calculation["criterion_points"][item["id"]]
            row["points_awarded"] = _number(points) if points is not None else None
        output["criteria"].append(row)

    if not refused:
        output["score"] = _number(calculation["final"])
        output["maximum_score"] = 100
        output["uncapped_score_unrounded"] = _number(calculation["uncapped_unrounded"])
        output["uncapped_score"] = _number(calculation["uncapped_rounded"])
        output["applied_cap"] = (
            {
                "value": _number(calculation["cap"]["value"]),
                "reason": calculation["cap"]["reason"],
            }
            if calculation["cap"] else None
        )
    return output


def main():
    try:
        request = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        result = _result("invalid_input", errors=[_problem("malformed_request", "Expected a UTF-8 JSON request.")])
    else:
        result = score_request(request)
    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return 0 if result["status"] == "scored" else 1


if __name__ == "__main__":
    sys.exit(main())
