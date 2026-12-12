"""TXT resume extractor."""

import json
import re
import sys

ALIASES = {
    name: section
    for section, names in {
        "professional_summary": "summary|professional summary",
        "skills": "skills|technical skills",
        "education": "education",
        "work_experience": "experience|work experience",
        "projects": "projects",
        "certifications": "certifications",
        "achievements": "achievements",
    }.items()
    for name in names.split("|")
}
CONTACT_LABELS = {
    "name": "full_name", "email": "email", "phone": "phone",
    "location": "location", "linkedin": "linkedin_url",
    "portfolio": "portfolio_url", "website": "portfolio_url",
}
CONTACT_RE = re.compile(
    r"^\s*(name|email|phone|location|linkedin|portfolio|website)\s*[:|]\s*(.*?)\s*$",
    re.I,
)
EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>]+|(?:linkedin\.com/)[^\s<>]+", re.I)
AMBIGUOUS_DATE_RE = re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b")
MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|"
    r"dec(?:ember)?)\.?\s+\d{4}"
)
DATE_ATOM = r"(?:(?:present|current|now)|" + MONTH + r"|\d{4})"
DATE_RANGE_RE = re.compile(
    r"^\s*(" + DATE_ATOM + r")(?:\s*(?:-|\u2013|\u2014|\bto\b)\s*("
    + DATE_ATOM + r"))?\s*$",
    re.I,
)
FACT_KEYS = {"value", "assertion", "confidence", "uncertainty", "evidence"}


def _blank():
    contact = dict.fromkeys(
        ("full_name", "email", "phone", "location", "linkedin_url", "portfolio_url"), None
    )
    contact["other_urls"] = []
    return {
        "schema_version": "1.0",
        "resume": {
            "contact_information": contact,
            "professional_summary": None,
            "skills": [],
            "education": [],
            "work_experience": [],
            "projects": [],
            "certifications": [],
            "achievements": [],
        },
        "user_clarifications": [],
        "extraction_metadata": {
            "input_format": "txt",
            "extraction_status": "failed",
            "validation_status": "not_run",
            "warnings": [],
            "validation_errors": [],
        },
    }


def _fact(value, evidence, assertion="explicit", confidence="high", uncertainty=None):
    return {
        "value": value,
        "assertion": assertion,
        "confidence": confidence,
        "uncertainty": uncertainty,
        "evidence": evidence,
    }


def _ev(kind, quote, line=None, clarification_id=None):
    return {
        "source_type": kind,
        "source_text": quote,
        "line_start": line if kind == "resume_text" else None,
        "line_end": line if kind == "resume_text" else None,
        "clarification_id": clarification_id if kind == "user_clarification" else None,
    }


def _merge_fact_evidence(fact, evidence):
    if fact is not None:
        if evidence not in fact["evidence"]:
            fact["evidence"].append(evidence)


def _fact_value(fact):
    if isinstance(fact, dict) and isinstance(fact.get("value"), str):
        return fact["value"].casefold()
    return None


def _identify_education_record(records, institution, degree, study):
    if not records:
        return None
    institution_key = institution.casefold() if institution else None
    degree_key = degree.casefold() if degree else None
    study_key = study.casefold() if study else None

    if institution_key:
        institution_matches = [
            record for record in records
            if _fact_value(record.get("institution")) == institution_key
        ]
        if len(institution_matches) == 1:
            return institution_matches[0]
        if institution_matches:
            supporting = []
            for record in institution_matches:
                if degree_key and _fact_value(record.get("degree")) == degree_key:
                    supporting.append(record)
                elif study_key and _fact_value(record.get("field_of_study")) == study_key:
                    supporting.append(record)
            if len(supporting) == 1:
                return supporting[0]
        return None

    supporting_matches = []
    for record in records:
        if degree_key and _fact_value(record.get("degree")) == degree_key:
            supporting_matches.append(record)
        elif study_key and _fact_value(record.get("field_of_study")) == study_key:
            supporting_matches.append(record)
    if len(supporting_matches) == 1:
        return supporting_matches[0]
    return None


def _identify_work_record(records, title, employer):
    if not records:
        return None
    title_key = title.casefold() if title else None
    employer_key = employer.casefold() if employer else None

    if employer_key:
        employer_matches = [
            record for record in records
            if _fact_value(record.get("employer")) == employer_key
        ]
        if len(employer_matches) == 1:
            return employer_matches[0]
        if employer_matches:
            title_matches = [
                record for record in employer_matches
                if title_key and _fact_value(record.get("job_title")) == title_key
            ]
            if len(title_matches) == 1:
                return title_matches[0]
        return None

    title_matches = [
        record for record in records
        if title_key and _fact_value(record.get("job_title")) == title_key
    ]
    if len(title_matches) == 1:
        return title_matches[0]
    return None


def _warn(doc, code, message):
    item = {"code": code, "message": message}
    if item not in doc["extraction_metadata"]["warnings"]:
        doc["extraction_metadata"]["warnings"].append(item)


def _err(doc, code, message):
    item = {"code": code, "message": message}
    if item not in doc["extraction_metadata"]["validation_errors"]:
        doc["extraction_metadata"]["validation_errors"].append(item)


def _content(line):
    return re.sub(r"^(?:[-*•]\s+|\d+[.)]\s+)", "", line.strip()).strip()


def _sections(lines):
    result = {name: [] for name in set(ALIASES.values())}
    current = None
    unknown_headings = {
        "languages", "references", "interests", "hobbies", "publications",
        "volunteer", "volunteer experience", "awards",
    }
    def standalone_heading(stripped):
        if not stripped or ":" in stripped or any(c in stripped for c in ".!?"):
            return False
        words = stripped.split()
        letters = re.sub(r"[^A-Za-z ]", "", stripped)
        return (
            letters.strip()
            and stripped.isupper()
            and 1 <= len(words) <= 3
            and len(stripped) <= 40
        )
    for number, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped:
            continue
        heading = re.sub(r"[^a-z0-9]+", " ", stripped.rstrip(":").lower()).strip()
        if heading in ALIASES:
            current = ALIASES[heading]
            continue
        if heading in unknown_headings or standalone_heading(stripped):
            current = None
            continue
        if ":" in stripped:
            label, rest = stripped.split(":", 1)
            heading = re.sub(r"[^a-z0-9]+", " ", label.lower()).strip()
            if heading in ALIASES:
                current = ALIASES[heading]
                if rest.strip():
                    result[current].append((number, rest.strip(), line))
                continue
            current = None
            continue
        if current:
            result[current].append((number, _content(line), line))
    return result


def _add(candidates, field, value, evidence):
    value = value.strip().strip(" \t,;|")
    if value:
        candidates[field].append((value, evidence))


def _contact(lines, clarifications, doc, partial):
    fields = ("full_name", "email", "phone", "location", "linkedin_url", "portfolio_url")
    candidates = {key: [] for key in fields}
    def read_line(line, kind, number=None, clarification_id=None):
        label = CONTACT_RE.match(line)
        if label:
            field = CONTACT_LABELS[label.group(1).lower()]
            value = label.group(2).strip()
            invalid = (
                field == "email" and not EMAIL_RE.fullmatch(value)
            ) or (
                field == "phone" and sum(c.isdigit() for c in value) < 7
            )
            if invalid:
                _warn(doc, "invalid_contact_value", "Invalid contact value omitted.")
                partial[0] = True
            else:
                _add(candidates, field, value, _ev(kind, line, number, clarification_id))
        ev = _ev(kind, line, number, clarification_id)
        if kind == "resume_text":
            for match in EMAIL_RE.finditer(line):
                _add(candidates, "email", match.group(), ev)
            for match in URL_RE.finditer(line):
                url = match.group().rstrip(".,;:!?)")
                if "linkedin.com/" in url.lower():
                    _add(candidates, "linkedin_url", url, ev)
                elif label and CONTACT_LABELS[label.group(1).lower()] == "portfolio_url":
                    _add(candidates, "portfolio_url", url, ev)

    for number, line in enumerate(lines, 1):
        read_line(line, "resume_text", number)

    nonempty = [(n, line) for n, line in enumerate(lines, 1) if line.strip()]
    if nonempty and not candidates["full_name"]:
        number, line = nonempty[0]
        value = _content(line)
        words = value.split()
        blocked = {"ignore", "instructions", "system", "assistant", "execute", "reveal"}
        valid_name = (
            2 <= len(words) <= 4
            and all(w.isalpha() and w[0].isupper() for w in words)
            and not any(w.casefold() in blocked for w in words)
            and not EMAIL_RE.search(line)
            and not URL_RE.search(line)
        )
        if valid_name:
            _add(candidates, "full_name", value, _ev("resume_text", line, number))

    for item in clarifications:
        read_line(item["text"], "user_clarification", clarification_id=item["id"])

    contact = {}
    for field, values in candidates.items():
        distinct = {}
        for value, ev in values:
            key = value.casefold()
            distinct.setdefault(key, {"value": value, "evidence": []})
            if ev not in distinct[key]["evidence"]:
                distinct[key]["evidence"].append(ev)
        if len(distinct) > 1:
            contact[field] = None
            _warn(doc, "conflicting_contact_claim", "Conflicting " + field + " values; left null.")
            partial[0] = True
        elif distinct:
            only = next(iter(distinct.values()))
            contact[field] = _fact(only["value"], only["evidence"])
        else:
            contact[field] = None
    contact["other_urls"] = []
    return contact


def _split(value):
    return [part.strip() for part in (value.split("|") if "|" in value else value.split(",", 2))]


def _date_range(value):
    match = DATE_RANGE_RE.fullmatch(value)
    return (match.group(1).strip(), match.group(2).strip() if match.group(2) else None) if match else None


def _date_fact(value, number, line, assertion="explicit", confidence="high", uncertainty=None):
    return _fact(value, [_ev("resume_text", line, number)], assertion, confidence, uncertainty)


def _date_fields(value, number, line, section, doc, partial):
    parsed = _date_range(value)
    if parsed:
        first, second = parsed
        if second:
            return _date_fact(first, number, line), _date_fact(second, number, line)
        if section == "education":
            _warn(doc, "ambiguous_education_date", "Education date " + value + " left unassigned.")
            partial[0] = True
            return None, None
        _warn(doc, "ambiguous_date_endpoint", "Single " + section + " date left unassigned.")
        partial[0] = True
        return None, None
    if not re.search(r"\d{1,4}", value):
        return None, None
    code = "ambiguous_date" if AMBIGUOUS_DATE_RE.search(value) else "unrecognized_date"
    _warn(doc, code, "Unparsed " + section + " date: " + value)
    partial[0] = True
    return None, None


def _summary(entries):
    entries = [(n, value, raw) for n, value, raw in entries if value]
    return _fact(
        "\n".join(value for _, value, _ in entries),
        [_ev("resume_text", raw, n) for n, _, raw in entries],
    ) if entries else None


def _skills(entries, doc):
    found = {}
    for number, value, raw in entries:
        for name in re.split(r"[,;|]", value):
            name = name.strip()
            if not name:
                continue
            key = name.casefold()
            ev = _ev("resume_text", raw, number)
            if key in found:
                if ev not in found[key]["name"]["evidence"]:
                    found[key]["name"]["evidence"].append(ev)
                _warn(doc, "duplicate_skill_merged", "Duplicate skill entries were merged.")
            else:
                found[key] = {
                    "name": _fact(name, [ev]),
                    "category": None,
                    "proficiency": None,
                    "years_experience": None,
                }
    return list(found.values())


def _education(entries, doc, partial):
    records = []
    for number, value, raw in entries:
        fields = _split(value)
        if len(fields) < 2 or not fields[0] or not fields[1]:
            _warn(doc, "unparsed_education_entry", "Unrecognized education line.")
            partial[0] = True
            continue
        degree, study = fields[0], None
        match = re.match(r"^(.+?)\s+in\s+(.+)$", degree, re.I)
        if match:
            degree, study = match.group(1).strip(), match.group(2).strip()
        start, end = (None, None)
        if len(fields) > 2 and fields[2]:
            start, end = _date_fields(fields[2], number, raw, "education", doc, partial)
        ev = [_ev("resume_text", raw, number)]
        records.append({
            "institution": _fact(fields[1], ev),
            "degree": _fact(degree, ev),
            "field_of_study": _fact(study, ev) if study else None,
            "start_date": start, "end_date": end, "location": None, "status": None,
        })
    return records


def _work_header(value):
    fields = _split(value)
    if len(fields) >= 3 and fields[0] and fields[1] and (
        _date_range(fields[2]) or AMBIGUOUS_DATE_RE.search(fields[2])
    ):
        return fields[0], fields[1], fields[2]
    if len(fields) == 2:
        match = re.match(r"^(.+?)\s+at\s+(.+)$", fields[0], re.I)
        if match and (_date_range(fields[1]) or AMBIGUOUS_DATE_RE.search(fields[1])):
            return match.group(1).strip(), match.group(2).strip(), fields[1]
    return None


def _work(entries, doc, partial):
    records = []
    current = None
    for number, value, raw in entries:
        if not value:
            continue
        header = _work_header(value)
        if header:
            title, employer, dates = header
            start, end = _date_fields(dates, number, raw, "work experience", doc, partial)
            current = {
                "id": "experience-" + str(len(records) + 1),
                "employer": _fact(employer, [_ev("resume_text", raw, number)]),
                "job_title": _fact(title, [_ev("resume_text", raw, number)]),
                "location": None, "start_date": start, "end_date": end,
                "is_current": _fact(True, [_ev("resume_text", raw, number)])
                if end and end["value"].casefold() in {"present", "current", "now"} else None,
                "responsibilities": [],
            }
            records.append(current)
        elif current:
            current["responsibilities"].append(_fact(value, [_ev("resume_text", raw, number)]))
        else:
            _warn(doc, "unparsed_work_experience_entry", "Unrecognized work-experience line.")
            partial[0] = True
    return records


def _projects(entries, doc):
    records, current = [], None
    def project_separator(text):
        match = re.match(r"^(.+?)\s*(\||:|\u2014|\u2013)\s*(.+)$", text)
        if match:
            return match.group(1).strip(), match.group(3).strip()
        match = re.match(r"^(.{1,60})\s+-\s+(.+)$", text)
        if match:
            left, right = match.group(1).strip(), match.group(2).strip()
            left_words = left.split()
            right_lower = right[:1].islower()
            descriptive_verbs = {
                "built", "created", "developed", "designed", "implemented",
                "added", "automated", "reduced", "improved", "managed",
            }
            if len(left_words) <= 8 and not right_lower and (
                left.casefold().split()[0] not in descriptive_verbs
            ):
                return left, right
        return None
    for number, value, raw in entries:
        if not value:
            continue
        ev = [_ev("resume_text", raw, number)]
        tech = re.match(r"^technologies\s*:\s*(.+)$", value, re.I)
        if tech and current:
            current["technologies"].extend(
                _fact(name.strip(), ev)
                for name in re.split(r"[,;|]", tech.group(1))
                if name.strip()
            )
            continue
        project_label = re.match(r"^project\s*[:]\s*(.+)$", value, re.I)
        if project_label:
            name = project_label.group(1).strip()
            current = {
                "id": "project-" + str(len(records) + 1),
                "name": _fact(name, ev), "role": None,
                "description": None, "start_date": None, "end_date": None,
                "technologies": [],
            }
            records.append(current)
        elif raw.lstrip().startswith(("-", "*", "•")) and current:
            desc = current["description"]
            if desc:
                desc["value"] += "\n" + value
                desc["evidence"].extend(ev)
            else:
                current["description"] = _fact(value, ev)
        elif (separator := project_separator(value)) and current is not None:
            name, description = separator
            current = {
                "id": "project-" + str(len(records) + 1),
                "name": _fact(name, ev), "role": None,
                "description": _fact(description, ev) if description else None,
                "start_date": None, "end_date": None, "technologies": [],
            }
            records.append(current)
        elif (separator := project_separator(value)) and current is None:
            name, description = separator
            current = {
                "id": "project-" + str(len(records) + 1),
                "name": _fact(name, ev), "role": None,
                "description": _fact(description, ev) if description else None,
                "start_date": None, "end_date": None, "technologies": [],
            }
            records.append(current)
        elif current:
            desc = current["description"]
            if desc:
                desc["value"] += "\n" + value
                desc["evidence"].extend(ev)
            else:
                current["description"] = _fact(value, ev)
        else:
            current = {
                "id": "project-" + str(len(records) + 1),
                "name": _fact(value, ev), "role": None,
                "description": None, "start_date": None, "end_date": None,
                "technologies": [],
            }
            records.append(current)
    return records


def _certifications(entries, doc, partial):
    records = []
    for number, value, raw in entries:
        if not value:
            continue
        fields = _split(value)
        name, issuer = fields[0], fields[1] if len(fields) > 1 and fields[1] else None
        issue, expiry = None, None
        if len(fields) > 2 and fields[2]:
            issued = re.match(r"^\s*(?:issued|earned|awarded)\s+(.+?)\s*$", fields[2], re.I)
            dates = _date_range(issued.group(1)) if issued else None
            if dates:
                issue = _date_fact(dates[0], number, raw)
            else:
                _warn(doc, "ambiguous_certification_date", "Unlabeled date omitted.")
                partial[0] = True
        ev = [_ev("resume_text", raw, number)]
        records.append({
            "name": _fact(name, ev), "issuing_organization": _fact(issuer, ev) if issuer else None,
            "issue_date": issue, "expiry_date": expiry,
            "credential_id": None, "credential_url": None,
        })
    return records


def _achievements(entries):
    return [
        {"description": _fact(value, [_ev("resume_text", raw, number)]),
         "date": None, "related_experience_id": None}
        for number, value, raw in entries if value
    ]


def _clarifications(value, doc):
    if value is None:
        return []
    if not isinstance(value, list):
        _err(doc, "invalid_clarifications", "Clarifications must be an array.")
        return []
    result = []
    for index, item in enumerate(value):
        if (
            not isinstance(item, dict)
            or set(item) != {"id", "text"}
            or not isinstance(item.get("id"), str)
            or not item["id"].strip()
            or not isinstance(item.get("text"), str)
            or not item["text"].strip()
        ):
            _err(doc, "invalid_clarification", "Clarification needs ID and text.")
            continue
        result.append({"id": item["id"], "text": item["text"]})
    return result


CLARIFICATION_ALIASES = {
    "skills": "skills", "technical skills": "skills",
    "education": "education",
    "work experience": "work_experience", "experience": "work_experience",
    "projects": "projects",
    "certifications": "certifications",
    "achievements": "achievements",
}


def _clarification_entries(clarifications):
    entries = []
    for item in clarifications:
        for line in item["text"].splitlines():
            line = line.strip()
            match = re.match(r"^([^:|]+)\s*[:|]\s*(.+)$", line)
            if match:
                label = re.sub(r"\s+", " ", match.group(1).lower()).strip()
                section = CLARIFICATION_ALIASES.get(label)
                if section:
                    entries.append((section, match.group(2).strip(), line, item["id"]))
    return entries


def _apply_section_clarifications(doc, resume, clarifications, partial):
    for section, text, raw, clarification_id in _clarification_entries(clarifications):
        ev = _ev("user_clarification", raw, clarification_id=clarification_id)
        if section == "skills":
            found = {item["name"]["value"].casefold(): item for item in resume["skills"]}
            for name in re.split(r"[,;|]", text):
                name = name.strip()
                if not name:
                    continue
                key = name.casefold()
                if key in found:
                    if ev not in found[key]["name"]["evidence"]:
                        found[key]["name"]["evidence"].append(ev)
                else:
                    resume["skills"].append({
                        "name": _fact(name, [ev]), "category": None,
                        "proficiency": None, "years_experience": None,
                    })
        elif section == "education":
            fields = _split(text)
            if not resume["education"]:
                if len(fields) >= 2:
                    degree, study = fields[0], None
                    match = re.match(r"^(.+?)\s+in\s+(.+)$", degree, re.I)
                    if match:
                        degree, study = match.group(1).strip(), match.group(2).strip()
                    resume["education"].append({
                        "institution": _fact(fields[1], [ev]),
                        "degree": _fact(degree, [ev]),
                        "field_of_study": _fact(study, [ev]) if study else None,
                        "start_date": None, "end_date": None,
                        "location": None, "status": None,
                    })
            else:
                clarification_degree = fields[0] if fields else text
                clarification_study = None
                match = re.match(r"^(.+?)\s+in\s+(.+)$", clarification_degree, re.I)
                if match:
                    clarification_degree = match.group(1).strip()
                    clarification_study = match.group(2).strip()
                clarification_institution = fields[1] if len(fields) > 1 else None
                clarification_date = fields[2] if len(fields) > 2 else None
                record = _identify_education_record(
                    resume["education"],
                    clarification_institution,
                    clarification_degree,
                    clarification_study,
                )
                affected = []
                if record is None:
                    _warn(
                        doc,
                        "ambiguous_education_target",
                        "Education clarification could not be matched confidently to one record; existing records were preserved.",
                    )
                    partial[0] = True
                else:
                    affected = []
                    if clarification_institution:
                        institution = record.get("institution")
                        if institution:
                            if institution["value"].casefold() == clarification_institution.casefold():
                                _merge_fact_evidence(institution, ev)
                            else:
                                record["institution"] = None
                                affected.append("institution")
                    if clarification_degree:
                        degree = record.get("degree")
                        if degree:
                            if degree["value"].casefold() == clarification_degree.casefold():
                                _merge_fact_evidence(degree, ev)
                            else:
                                affected.append("degree")
                                record["degree"] = None
                    if clarification_study:
                        study = record.get("field_of_study")
                        if study and study["value"].casefold() == clarification_study.casefold():
                            _merge_fact_evidence(study, ev)
                        elif study:
                            affected.append("field_of_study")
                            record["field_of_study"] = None
                    if clarification_date:
                        parsed_date = _date_range(clarification_date)
                        if parsed_date and parsed_date[1] is not None:
                            for date_key, expected in (
                                ("start_date", parsed_date[0]),
                                ("end_date", parsed_date[1]),
                            ):
                                date_fact = record.get(date_key)
                                date_value = _fact_value(date_fact)
                                if date_value and date_value == expected.casefold():
                                    _merge_fact_evidence(date_fact, ev)
                                elif date_value:
                                    affected.append(date_key)
                                    record[date_key] = None
                        else:
                            _warn(
                                doc,
                                "ambiguous_education_date",
                                "Education clarification date " + clarification_date +
                                " is ambiguous; existing date endpoints were preserved.",
                            )
                            partial[0] = True
                if affected:
                    affected = sorted(set(affected))
                    _warn(
                        doc,
                        "conflicting_education_claim",
                        "Education conflict affects: " + ", ".join(affected) +
                        ". Resume evidence and clarification evidence remain separate; affected facts are unresolved.",
                    )
                    partial[0] = True
        elif section == "work_experience":
            fields = _split(text)
            if not resume["work_experience"]:
                title, employer = (fields[0], fields[1]) if len(fields) >= 2 else (text, None)
                dates = fields[2] if len(fields) >= 3 else None
                start, end = (None, None)
                if dates:
                    parsed = _date_range(dates)
                    if parsed:
                        start = _fact(parsed[0], [ev])
                        if parsed[1]:
                            end = _fact(parsed[1], [ev])
                    else:
                        _warn(doc, "ambiguous_work_date", "Work clarification date is ambiguous.")
                resume["work_experience"].append({
                    "id": "experience-" + str(len(resume["work_experience"]) + 1),
                    "employer": _fact(employer, [ev]) if employer else None,
                    "job_title": _fact(title, [ev]),
                    "location": None, "start_date": start, "end_date": end,
                    "is_current": _fact(True, [ev]) if end and end["value"].casefold() in {"present", "current", "now"} else None,
                    "responsibilities": [],
                })
            else:
                clarification_title = fields[0] if fields else text
                clarification_employer = fields[1] if len(fields) > 1 else None
                clarification_dates = fields[2] if len(fields) > 2 else None
                record = _identify_work_record(
                    resume["work_experience"],
                    clarification_title,
                    clarification_employer,
                )
                affected = []
                if record is None:
                    _warn(
                        doc,
                        "ambiguous_work_target",
                        "Work-experience clarification could not be matched confidently to one record; existing records were preserved.",
                    )
                    partial[0] = True
                else:
                    if clarification_title:
                        title = record.get("job_title")
                        if title:
                            if title["value"].casefold() == clarification_title.casefold():
                                _merge_fact_evidence(title, ev)
                            else:
                                record["job_title"] = None
                                affected.append("job_title")
                    if clarification_employer:
                        employer = record.get("employer")
                        if employer:
                            if employer["value"].casefold() == clarification_employer.casefold():
                                _merge_fact_evidence(employer, ev)
                            else:
                                record["employer"] = None
                                affected.append("employer")
                    if clarification_dates:
                        parsed = _date_range(clarification_dates)
                        if parsed and parsed[1] is None:
                            _warn(
                                doc,
                                "ambiguous_work_date",
                                "Single work-clarification date is ambiguous; date endpoints remain unresolved.",
                            )
                            partial[0] = True
                            clarification_value = parsed[0]
                            for date_key in ("start_date", "end_date"):
                                date_fact = record.get(date_key)
                                date_value = _fact_value(date_fact)
                                if date_value and clarification_value and date_value == clarification_value.casefold():
                                    _merge_fact_evidence(date_fact, ev)
                        elif parsed:
                            for date_key, expected in (
                                ("start_date", parsed[0]),
                                ("end_date", parsed[1]),
                            ):
                                date_fact = record.get(date_key)
                                date_value = _fact_value(date_fact)
                                if date_value and expected and date_value == expected.casefold():
                                    _merge_fact_evidence(date_fact, ev)
                                elif date_fact is not None and expected:
                                    record[date_key] = None
                                    affected.append(date_key)
                        else:
                            _warn(
                                doc,
                                "ambiguous_work_date",
                                "Work-clarification date could not be parsed safely; date endpoints were preserved.",
                            )
                            partial[0] = True
                    if affected:
                        affected = sorted(set(affected))
                        _warn(
                            doc,
                            "conflicting_work_claim",
                            "Work experience conflict affects: " + ", ".join(affected) +
                            ". Resume evidence and clarification evidence remain separate; affected facts are unresolved.",
                        )
                        partial[0] = True
        elif section == "projects":
            match = re.match(r"^(.+?)\s*(?:\||-|\u2014|\u2013|:)\s*(.+)$", text)
            name = match.group(1).strip() if match else text
            description = match.group(2).strip() if match else None
            existing = [item for item in resume["projects"] if item["name"]["value"].casefold() == name.casefold()]
            if existing:
                _merge_fact_evidence(existing[0]["name"], ev)
                if description and existing[0]["description"] is None:
                    existing[0]["description"] = _fact(description, [ev])
                elif description and existing[0]["description"]["value"].casefold() != description.casefold():
                    _warn(doc, "conflicting_project_claim", "Project clarification conflicts with resume evidence.")
                    existing[0]["description"] = None
                    partial[0] = True
                elif description:
                    _merge_fact_evidence(existing[0]["description"], ev)
            else:
                resume["projects"].append({
                    "id": "project-" + str(len(resume["projects"]) + 1),
                    "name": _fact(name, [ev]), "role": None,
                    "description": _fact(description, [ev]) if description else None,
                    "start_date": None, "end_date": None, "technologies": [],
                })
        elif section == "certifications":
            fields = _split(text)
            name = fields[0]
            existing = [item for item in resume["certifications"] if item["name"]["value"].casefold() == name.casefold()]
            if existing:
                _merge_fact_evidence(existing[0]["name"], ev)
                if len(fields) > 1 and existing[0]["issuing_organization"] is None:
                    existing[0]["issuing_organization"] = _fact(fields[1], [ev])
                elif len(fields) > 1:
                    if existing[0]["issuing_organization"]["value"].casefold() == fields[1].casefold():
                        _merge_fact_evidence(existing[0]["issuing_organization"], ev)
                    else:
                        existing[0]["issuing_organization"] = None
                        _warn(doc, "conflicting_certification_claim", "Certification issuer conflicts with resume evidence.")
                        partial[0] = True
            else:
                resume["certifications"].append({
                    "name": _fact(name, [ev]),
                    "issuing_organization": _fact(fields[1], [ev]) if len(fields) > 1 else None,
                    "issue_date": None, "expiry_date": None,
                    "credential_id": None, "credential_url": None,
                })
        elif section == "achievements":
            existing = [item for item in resume["achievements"] if item["description"]["value"].casefold() == text.casefold()]
            if existing:
                _merge_fact_evidence(existing[0]["description"], ev)
            else:
                resume["achievements"].append({
                    "description": _fact(text, [ev]), "date": None,
                    "related_experience_id": None,
                })


def extract_resume(resume_text, user_clarifications=None, input_format="txt"):
    doc = _blank()
    meta = doc["extraction_metadata"]
    meta["input_format"] = input_format if isinstance(input_format, str) else "unknown"
    doc["user_clarifications"] = _clarifications(user_clarifications, doc)
    partial = [False]
    if not isinstance(resume_text, str):
        _err(doc, "invalid_resume_text", "resume_text must be a string.")
    elif meta["input_format"] != "txt":
        _err(doc, "unsupported_input_format", "Only TXT input is supported.")
    elif "\x00" in resume_text:
        _err(doc, "malformed_text", "Input contains NUL characters.")
    elif not resume_text.strip():
        _err(doc, "empty_input", "Resume input is empty.")
    if meta["validation_errors"]:
        meta["validation_status"] = "invalid"
        return doc

    lines = resume_text.splitlines()
    sections = _sections(lines)
    doc["resume"]["contact_information"] = _contact(
        lines, doc["user_clarifications"], doc, partial
    )
    doc["resume"]["professional_summary"] = _summary(sections["professional_summary"])
    doc["resume"]["skills"] = _skills(sections["skills"], doc)
    doc["resume"]["education"] = _education(sections["education"], doc, partial)
    doc["resume"]["work_experience"] = _work(sections["work_experience"], doc, partial)
    doc["resume"]["projects"] = _projects(sections["projects"], doc)
    doc["resume"]["certifications"] = _certifications(sections["certifications"], doc, partial)
    doc["resume"]["achievements"] = _achievements(sections["achievements"])
    _apply_section_clarifications(
        doc, doc["resume"], doc["user_clarifications"], partial
    )

    resume = doc["resume"]
    contact = resume["contact_information"]
    has_data = any(contact[key] is not None for key in CONTACT_LABELS.values())
    has_data = has_data or resume["professional_summary"] is not None
    has_data = has_data or any(resume[key] for key in (
        "skills", "education", "work_experience", "projects", "certifications", "achievements"
    ))
    if not has_data:
        meta["extraction_status"] = "failed"
        _err(doc, "no_resume_content_recognized", "No resume facts or sections recognized.")
    else:
        meta["extraction_status"] = "partial" if partial[0] else "complete"
    if meta["validation_errors"]:
        meta["validation_status"] = "invalid"
    elif meta["warnings"]:
        meta["validation_status"] = "not_run"
    return doc


def main():
    try:
        request = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        doc = _blank()
        doc["extraction_metadata"]["validation_status"] = "invalid"
        _err(doc, "malformed_request", "Expected a UTF-8 JSON request.")
    else:
        if not isinstance(request, dict):
            doc = _blank()
            doc["extraction_metadata"]["validation_status"] = "invalid"
            _err(doc, "malformed_request", "Request must be a JSON object.")
        else:
            doc = extract_resume(
                request.get("resume_text"),
                request.get("user_clarifications", []),
                request.get("input_format", "txt"),
            )
    sys.stdout.write(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    return 1 if doc["extraction_metadata"]["validation_status"] == "invalid" else 0


if __name__ == "__main__":
    sys.exit(main())
