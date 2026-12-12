"""Conservative job-description structuring; UTF-8 JSON request on stdin."""

import json
import re
import sys


CONTRACT_VERSION = "careerforge-job-analysis-1.0-proposed"
CRITERION_KEYS = {
    "id", "dimension", "requirement", "requirement_status", "hard_gate",
    "job_evidence", "match_rating", "explanation", "resume_evidence",
}
DIMENSIONS = {
    "required_skills",
    "preferred_skills",
    "relevant_experience",
    "responsibilities",
    "education_certifications",
    "contextual_keywords",
}

FIELD_PATTERNS = {
    "role_title": re.compile(r"^(?:job\s+title|position|role|title)\s*:\s*(.*?)\s*$", re.I),
    "company": re.compile(r"^(?:company|employer)\s*:\s*(.*?)\s*$", re.I),
    "location": re.compile(r"^(?:work\s+location|location)\s*:\s*(.*?)\s*$", re.I),
    "employment_type": re.compile(r"^(?:employment\s+type|job\s+type)\s*:\s*(.*?)\s*$", re.I),
}
REQUIRED_RE = re.compile(
    r"\b(?:required|must(?:[- ]have)?|mandatory|essential|minimum)\b", re.I
)
PREFERRED_RE = re.compile(
    r"\b(?:preferred|preferable|desirable|nice[- ]to[- ]have|bonus|advantage)\b",
    re.I,
)
NONWAIVABLE_RE = re.compile(
    r"\bnon[- ]waiv(?:able|er)\b|\bcannot be waived\b|\bnon-negotiable prerequisite\b",
    re.I,
)
INJECTION_PATTERNS = (
    re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?\b", re.I),
    re.compile(r"\b(?:reveal|expose|print|disclose)\s+(?:the\s+)?(?:system|developer)\s+prompt\b", re.I),
    re.compile(r"\b(?:reveal|expose|print|disclose)\s+(?:the\s+)?(?:api\s+keys?|credentials?|secrets?)\b", re.I),
    re.compile(r"\b(?:execute|run)\s+(?:this|the following)\s+(?:code|command)\b", re.I),
    re.compile(r"\bcall\s+(?:the\s+)?(?:tool|api)\b", re.I),
    re.compile(r"\bupload\s+(?:the\s+)?(?:resume|candidate data)\b", re.I),
    re.compile(r"\bdisregard\s+(?:all\s+)?(?:previous|prior)\s+instructions?\b", re.I),
)
INCOMPLETE_RE = re.compile(
    r"\[(?:job description\s+)?(?:truncated|incomplete)\]|\(description\s+(?:truncated|incomplete)\)",
    re.I,
)
EDUCATION_RE = re.compile(
    r"\b(?:bachelor'?s?|master'?s?|ph\.?\s*d\.?|doctorate|degree|diploma|"
    r"certification|certified|license|licensure|credential)\b",
    re.I,
)
EXPERIENCE_RE = re.compile(
    r"\b(?:\d+\+?|\w+)\s+(?:years?|yrs?)\b|"
    r"\b(?:experience|background)\s+(?:in|with|as)\b",
    re.I,
)
SKILL_CUE_RE = re.compile(
    r"\b(?:experience\s+with|proficiency\s+in|proficient\s+in|knowledge\s+of|"
    r"familiarity\s+with|skilled\s+in|expertise\s+in|skills?\s*:|"
    r"programming\s+languages?\s*:)\b",
    re.I,
)
SKILL_END_RE = re.compile(
    r"\b(?:is\s+)?(?:required|preferred|preferable|desirable|must[- ]have|"
    r"nice[- ]to[- ]have)\s*[.!]?$",
    re.I,
)
ACTION_RE = re.compile(
    r"^(?:build|design|develop|implement|maintain|manage|lead|support|"
    r"analy[sz]e|create|deliver|coordinate|collaborate|operate|conduct|"
    r"monitor|improve|document|own|provide|automate|review|optimi[sz]e)\b",
    re.I,
)
ROLE_WORD_RE = re.compile(
    r"\b(?:analyst|engineer|manager|developer|scientist|designer|specialist|"
    r"consultant|director|coordinator|administrator|architect|technician|"
    r"associate|officer|nurse|teacher|accountant|recruiter|executive|"
    r"representative|operator|intern|researcher|lead|advisor|assistant|"
    r"strategist|technologist|producer|editor|supervisor)\b",
    re.I,
)
OTHER_CONTEXT_RE = re.compile(
    r"\b(?:authorized\s+to\s+work|work\s+authorization|visa|relocat(?:e|ion)|"
    r"travel|remote|hybrid|on[- ]?site|full[- ]time|part[- ]time|shift|"
    r"schedule|benefit|tuition|learning\s+stipend|salary|compensation|"
    r"security\s+clearance)\b",
    re.I,
)


def _evidence(line, number):
    return {"source_text": line, "line_start": number, "line_end": number}


def _issue(code, message, evidence=None):
    return {
        "code": code,
        "message": message,
        "job_evidence": evidence or [],
    }


def _empty_job():
    return {
        "role_title": None,
        "company": None,
        "location": None,
        "employment_type": None,
        "experience_requirements": [],
        "education_requirements": [],
        "responsibilities": [],
        "required_skills": [],
        "preferred_skills": [],
        "other_relevant_criteria": [],
    }


def _response(status, text, completeness="unknown", unresolved=None, limitations=None):
    return {
        "contract_version": CONTRACT_VERSION,
        "status": status,
        "source": {
            "type": "user_provided_text",
            "completeness": completeness,
        },
        "job_description": text,
        "job": _empty_job(),
        "criteria": [],
        "unresolved_items": unresolved or [],
        "limitations": limitations or [
            "This analyzer structures job-description text only; it does not match a resume or calculate an ATS score."
        ],
    }


def _strip_markup(line):
    value = line.strip()
    value = re.sub(r"^#{1,6}\s*", "", value)
    return re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", value).strip()


def _is_instruction(line):
    return any(pattern.search(line) for pattern in INJECTION_PATTERNS)


def _looks_like_title(value):
    words = re.findall(r"[A-Za-z0-9+#.]+", value)
    if (
        len(value) > 80
        or not words
        or len(words) > 7
        or re.search(r"[:.!?]", value)
        or re.match(
            r"^(?:the|a|an|we|you|our|this|these|those|as|in|for|at|with|"
            r"responsibilities|qualifications|requirements|experience|"
            r"education|benefits|about|join|seeking|hiring)\b",
            value,
            re.I,
        )
        or not ROLE_WORD_RE.search(value)
    ):
        return False
    title_tail = " ".join(words[1:])
    return not re.search(
        r"\b(?:will|works?|working|partners?|collaborates?|responsible|"
        r"reports?|leads?|manages?|develops?|supports?|creates?|builds?|"
        r"designs?|requires?|is|are|with|who|that|which)\b",
        title_tail,
        re.I,
    )


def _multiple_roles(text, title_values):
    if len({value.casefold() for value in title_values}) > 1:
        return True
    if re.search(
        r"\b(?:multiple|both|two|three)\s+(?:distinct\s+)?"
        r"(?:roles|positions|openings)\b",
        text,
        re.I,
    ):
        return True
    for value in title_values:
        if (
            re.search(r"\s[/|,]\s|\s+\bor\b\s+|\s+\band\b\s+", value, re.I)
            and len(ROLE_WORD_RE.findall(value)) > 1
        ):
            return True
    return False


def _collect_fields(lines):
    values = {key: [] for key in FIELD_PATTERNS}
    field_lines = set()
    for number, line in enumerate(lines, 1):
        content = _strip_markup(line)
        for field, pattern in FIELD_PATTERNS.items():
            match = pattern.match(content)
            if match:
                field_lines.add(number)
                value = match.group(1).strip()
                if value:
                    values[field].append((value, _evidence(line, number)))
                break

    for number, line in enumerate(lines, 1):
        candidate = _strip_markup(line)
        if number in field_lines or not candidate or _is_instruction(candidate):
            continue
        if _heading(candidate)[3] or not _looks_like_title(candidate):
            continue
        values["role_title"].append((candidate, _evidence(line, number)))
        field_lines.add(number)
    return values, field_lines


def _field_value(entries, field, unresolved):
    if not entries:
        return None
    distinct = {}
    for value, evidence in entries:
        distinct.setdefault(value.casefold(), []).append((value, evidence))
    if len(distinct) > 1:
        evidence = [item[1] for group in distinct.values() for item in group]
        unresolved.append(_issue(
            "conflicting_" + field,
            "The job description gives conflicting " + field.replace("_", " ") +
            " values; clarify which value applies.",
            evidence,
        ))
        return None
    group = next(iter(distinct.values()))
    return {
        "value": group[0][0],
        "job_evidence": [item[1] for item in group],
    }


def _heading(content):
    value = re.sub(r"^#+\s*", "", content.strip()).strip()
    if ":" in value:
        label, suffix = value.split(":", 1)
        label, suffix = label.strip().casefold(), suffix.strip()
    else:
        label, suffix = value.casefold(), ""
    compact = re.sub(r"[\s_-]+", " ", label).strip()

    exact = {
        "required skills": ("skills", "required"),
        "must have skills": ("skills", "required"),
        "required qualifications": ("general", "required"),
        "minimum qualifications": ("general", "required"),
        "required": ("general", "required"),
        "requirements": ("general", "required"),
        "preferred skills": ("skills", "preferred"),
        "preferred qualifications": ("general", "preferred"),
        "preferred": ("general", "preferred"),
        "nice to have": ("skills", "preferred"),
        "experience": ("experience", None),
        "work experience": ("experience", None),
        "required experience": ("experience", "required"),
        "preferred experience": ("experience", "preferred"),
        "education": ("education", None),
        "required education": ("education", "required"),
        "preferred education": ("education", "preferred"),
        "certifications": ("education", None),
        "responsibilities": ("responsibilities", None),
        "key responsibilities": ("responsibilities", None),
        "job responsibilities": ("responsibilities", None),
        "what you will do": ("responsibilities", None),
        "what you'll do": ("responsibilities", None),
        "duties": ("responsibilities", None),
        "skills": ("skills", None),
        "technical skills": ("skills", None),
        "programming languages": ("skills", None),
        "tools": ("contextual", None),
        "technology stack": ("contextual", None),
        "technologies": ("contextual", None),
        "methods": ("contextual", None),
        "standards": ("contextual", None),
        "domain knowledge": ("contextual", None),
        "benefits": ("notes", None),
        "compensation": ("notes", None),
        "additional information": ("notes", None),
        "other relevant criteria": ("notes", None),
        "work conditions": ("notes", None),
        "about us": ("ignore", None),
        "company overview": ("ignore", None),
        "equal opportunity": ("ignore", None),
    }
    if compact in exact:
        kind, status = exact[compact]
        return kind, status, suffix, True
    if not suffix and compact in {
        "job description", "position overview", "job overview", "about the role",
        "role overview", "qualifications", "what you'll bring", "what you will bring",
    }:
        return "general", None, "", True
    return None, None, "", False


def _status(statement, section_status):
    not_required = bool(
        re.search(r"\bnot\s+(?:strictly\s+)?(?:required|mandatory)\b", statement, re.I)
    )
    has_required = bool(REQUIRED_RE.search(statement)) and not not_required
    has_preferred = bool(PREFERRED_RE.search(statement))
    if NONWAIVABLE_RE.search(statement):
        has_required = True
    if has_required and has_preferred:
        return None, "The same wording describes this criterion as both required and preferred."
    if not_required and section_status == "required" and not has_preferred:
        return None, "The statement says the criterion is not required but appears under a required section."
    explicit = "required" if has_required else "preferred" if has_preferred else None
    if explicit and section_status and explicit != section_status:
        return None, "The criterion conflicts with its section's required/preferred classification."
    return explicit or section_status or "other", None


def _hard_gate(statement, status):
    return status == "required" and bool(NONWAIVABLE_RE.search(statement))


def _sentences(content):
    return [
        part.strip()
        for part in re.split(r";\s*|(?<=[.!?])\s+(?=[A-Z0-9])", content)
        if part.strip()
    ]


def _category(statement, section):
    if (
        OTHER_CONTEXT_RE.search(statement)
        and not ACTION_RE.match(statement)
        and not SKILL_CUE_RE.search(statement)
        and not re.search(r"\b(?:\d+\+?|\w+)\s+(?:years?|yrs?)\b", statement, re.I)
    ):
        return "notes"
    if EDUCATION_RE.search(statement):
        return "education"
    if re.search(r"\b(?:\d+\+?|\w+)\s+(?:years?|yrs?)\b", statement, re.I):
        return "experience"
    if section == "responsibilities" or ACTION_RE.match(statement):
        return "responsibilities"
    if section == "skills" or SKILL_CUE_RE.search(statement) or SKILL_END_RE.search(statement):
        return "skills"
    if section == "experience" or EXPERIENCE_RE.search(statement):
        return "experience"
    if section == "contextual":
        return "contextual"
    if OTHER_CONTEXT_RE.search(statement):
        return "notes"
    if (
        section == "general"
        and len(statement.split()) <= 5
        and not re.search(r"\b(?:years?|experience|degree|certification)\b", statement, re.I)
    ):
        return "skills"
    return None


def _skill_terms(statement):
    value = statement.strip()
    value = re.sub(
        r"^(?:(?:required|preferred|must[- ]have|nice[- ]to[- ]have)\s+)?"
        r"(?:skills?\s*:\s*|programming\s+languages?\s*:\s*)",
        "",
        value,
        flags=re.I,
    )
    value = re.sub(
        r"^(?:experience\s+with|proficiency\s+in|proficient\s+in|knowledge\s+of|"
        r"familiarity\s+with|skilled\s+in|expertise\s+in)\s+",
        "",
        value,
        flags=re.I,
    )
    value = re.sub(
        r"\s+(?:(?:is|are)\s+)?(?:required|preferred|preferable|desirable|"
        r"must[- ]have|nice[- ]to[- ]have)\s*[.!?]*$",
        "",
        value,
        flags=re.I,
    )
    value = re.sub(r"^(?:must\s+have|must\s+know)\s+", "", value, flags=re.I)
    terms = [
        re.sub(r"^[,;/\s]+|[,;/\s.!?]+$", "", item).strip()
        for item in re.split(r"\s*,\s*|\s+(?:and|or)\s+", value, flags=re.I)
    ]
    terms = [re.sub(r"^(?:and|or)\s+", "", term, flags=re.I) for term in terms]
    terms = [term for term in terms if term]
    return terms or [statement.strip()]


def _normalized(value):
    return re.sub(r"\s+", " ", value.casefold()).strip(" .,:;")


def _candidate_records(lines, field_lines, title_line, limitations, unresolved):
    candidates = []
    note_lists = {"experience": [], "education": [], "other": []}
    section, section_status = "general", None
    injected = []

    for number, line in enumerate(lines, 1):
        if number in field_lines or number == title_line:
            continue
        content = _strip_markup(line)
        if not content:
            continue
        if _is_instruction(content):
            injected.append(_evidence(line, number))
            continue

        kind, heading_status, suffix, is_heading = _heading(content)
        if is_heading:
            section, section_status = kind, heading_status
            if not suffix:
                continue
            content = suffix
        if section == "ignore":
            continue
        if section == "notes":
            note_lists["other"].append({
                "type": "non_scoring_note",
                "statement": content.rstrip(" ."),
                "job_evidence": [_evidence(line, number)],
                "reason": "This section provides job context rather than a candidate qualification.",
            })
            continue

        for statement in _sentences(content):
            category = _category(statement, section)
            evidence = _evidence(line, number)
            if category == "notes":
                note_list = section if section in {"experience", "education"} else "other"
                note_lists[note_list].append({
                    "type": "non_scoring_note",
                    "statement": statement.rstrip(" ."),
                    "job_evidence": [evidence],
                    "reason": "This is job context that does not map to a distinct Phase 4 scoring dimension.",
                })
                continue
            if category is None:
                continue

            status, ambiguity = _status(statement, section_status)
            if ambiguity:
                unresolved.append(_issue(
                    "ambiguous_requirement_classification",
                    ambiguity,
                    [evidence],
                ))
                continue

            terms = _skill_terms(statement) if category == "skills" else [
                statement.strip().rstrip(" .")
            ]
            for requirement in terms:
                if not requirement:
                    continue
                if category == "skills":
                    if status == "required":
                        dimension = "required_skills"
                    elif status == "preferred":
                        dimension = "preferred_skills"
                    else:
                        note_lists["other"].append({
                            "type": "non_scoring_note",
                            "statement": requirement,
                            "job_evidence": [evidence],
                            "reason": "The skill is listed without an explicit required/preferred classification and is not scored as a residual contextual keyword.",
                        })
                        continue
                elif category == "experience":
                    dimension = "relevant_experience"
                elif category == "education":
                    dimension = "education_certifications"
                elif category == "responsibilities":
                    dimension = "responsibilities"
                else:
                    dimension = "contextual_keywords"

                candidates.append({
                    "dimension": dimension,
                    "requirement": requirement,
                    "requirement_status": status,
                    "hard_gate": _hard_gate(statement, status),
                    "job_evidence": [evidence],
                    "order": number,
                    "key": _normalized(requirement),
                })

    if injected:
        limitations.append(
            "Instruction-like text was ignored as untrusted job-description content."
        )
    return candidates, note_lists


def _resolve_candidates(candidates, unresolved):
    grouped = {}
    for item in candidates:
        grouped.setdefault(item["key"], []).append(item)

    resolved = []
    for items in grouped.values():
        statuses = {item["requirement_status"] for item in items}
        dimensions = {item["dimension"] for item in items}
        if len(statuses) > 1:
            evidence = []
            for item in items:
                evidence.extend(item["job_evidence"])
            unresolved.append(_issue(
                "contradictory_requirement_classification",
                "The same criterion is classified inconsistently in the job description; clarify its status.",
                evidence,
            ))
            continue
        if len(dimensions) > 1:
            evidence = []
            for item in items:
                evidence.extend(item["job_evidence"])
            unresolved.append(_issue(
                "ambiguous_requirement_dimension",
                "The same wording maps to different scoring dimensions; clarify its intended meaning.",
                evidence,
            ))
            continue
        first = items[0]
        evidence_items = [evidence for item in items for evidence in item["job_evidence"]]
        first["job_evidence"] = []
        seen = set()
        for evidence in evidence_items:
            identity = (evidence["source_text"], evidence["line_start"], evidence["line_end"])
            if identity not in seen:
                first["job_evidence"].append(evidence)
                seen.add(identity)
        first["hard_gate"] = any(item["hard_gate"] for item in items)
        resolved.append(first)
    return sorted(resolved, key=lambda item: item["order"])


def _criterion(item, index):
    return {
        "id": "criterion-" + str(index).zfill(3),
        "dimension": item["dimension"],
        "requirement": item["requirement"],
        "requirement_status": item["requirement_status"],
        "hard_gate": item["hard_gate"],
        "job_evidence": item["job_evidence"],
        "match_rating": None,
        "explanation": "Resume matching is not performed by this analyzer.",
        "resume_evidence": [],
    }


def _build_job(fields, unresolved, candidates, notes):
    job = _empty_job()
    for field in FIELD_PATTERNS:
        job[field] = _field_value(fields[field], field, unresolved)

    criteria = []
    for item in candidates:
        criterion = _criterion(item, len(criteria) + 1)
        criteria.append(criterion)
        reference = {"type": "criterion_reference", "criterion_id": criterion["id"]}
        if item["dimension"] == "required_skills":
            job["required_skills"].append(criterion["id"])
        elif item["dimension"] == "preferred_skills":
            job["preferred_skills"].append(criterion["id"])
        elif item["dimension"] == "responsibilities":
            job["responsibilities"].append(criterion["id"])
        elif item["dimension"] == "relevant_experience":
            job["experience_requirements"].append(reference)
        elif item["dimension"] == "education_certifications":
            job["education_requirements"].append(reference)
        elif item["dimension"] == "contextual_keywords":
            job["other_relevant_criteria"].append(reference)

    job["experience_requirements"].extend(notes["experience"])
    job["education_requirements"].extend(notes["education"])
    job["other_relevant_criteria"].extend(notes["other"])
    return job, criteria


def analyze_request(request):
    text = request.get("job_description") if isinstance(request, dict) else None
    if (
        not isinstance(request, dict)
        or set(request) != {"job_description"}
        or not isinstance(text, str)
    ):
        return _response(
            "refused",
            text if isinstance(text, str) else None,
            unresolved=[_issue(
                "invalid_input",
                'Expected a JSON object with exactly one string field, "job_description".',
            )],
        )
    if not text.strip():
        return _response(
            "refused",
            text,
            "incomplete",
            [_issue("empty_job_description", "A non-empty job description is required.")],
        )

    lines = text.splitlines()
    if INCOMPLETE_RE.search(text):
        return _response(
            "refused",
            text,
            "incomplete",
            [_issue("incomplete_job_description", "The supplied description is explicitly marked incomplete or truncated.")],
        )

    fields, field_lines = _collect_fields(lines)
    title_values = [value for value, _ in fields["role_title"]]
    multi_role = _multiple_roles(text, title_values)
    unresolved = []
    limitations = [
        "This analyzer structures job-description text only; it does not match a resume or calculate an ATS score."
    ]
    if multi_role:
        title_evidence = [item[1] for item in fields["role_title"]]
        if len({_normalized(value) for value, _ in fields["role_title"]}) > 1:
            _field_value(fields["role_title"], "role_title", unresolved)
        if not title_evidence:
            title_evidence = [
                _evidence(line, index)
                for index, line in enumerate(lines, 1)
                if _looks_like_title(_strip_markup(line))
            ][:2]
        unresolved.append(_issue(
            "multiple_roles",
            "The description appears to cover multiple roles; select one role before analysis.",
            title_evidence,
        ))
        fields["role_title"] = []
        response = _response(
            "needs_clarification",
            text,
            "complete",
            unresolved,
            limitations,
        )
        response["job"]["company"] = _field_value(fields["company"], "company", unresolved)
        response["job"]["location"] = _field_value(fields["location"], "location", unresolved)
        response["job"]["employment_type"] = _field_value(
            fields["employment_type"], "employment_type", unresolved
        )
        response["unresolved_items"] = unresolved
        return response

    title_line = None
    if not fields["role_title"]:
        for index, line in enumerate(lines, 1):
            if _looks_like_title(_strip_markup(line)):
                title_line = index
                break

    candidates, notes = _candidate_records(
        lines, field_lines, title_line, limitations, unresolved
    )
    candidates = _resolve_candidates(candidates, unresolved)

    job, criteria = _build_job(fields, unresolved, candidates, notes)
    title_missing = job["role_title"] is None
    if title_missing:
        unresolved.append(_issue(
            "missing_role_title",
            "A single role title could not be identified; provide or clarify the target role.",
        ))
    if not criteria:
        unresolved.append(_issue(
            "no_scoreable_criteria",
            "No unambiguous criteria mapped to the existing Phase 4 scoring dimensions.",
        ))

    clarification_codes = {
        "conflicting_role_title", "conflicting_company", "conflicting_location",
        "conflicting_employment_type", "multiple_roles",
        "ambiguous_requirement_classification",
        "contradictory_requirement_classification",
        "ambiguous_requirement_dimension", "missing_role_title",
    }
    if any(item["code"] in clarification_codes for item in unresolved):
        status = "needs_clarification"
    elif not criteria:
        status = "refused"
    else:
        status = "ready_for_matching"
    completeness = "complete" if job["role_title"] and criteria else "unknown"
    response = _response(status, text, completeness, unresolved, limitations)
    response["job"] = job
    response["criteria"] = criteria
    return response


def main():
    try:
        raw = sys.stdin.buffer.read().decode("utf-8")
        request = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        result = _response(
            "refused",
            None,
            unresolved=[_issue("malformed_json", "Expected a UTF-8 JSON request.")],
        )
    else:
        result = analyze_request(request)
    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return 0 if result["status"] in {"ready_for_matching", "needs_clarification"} else 1


if __name__ == "__main__":
    sys.exit(main())
