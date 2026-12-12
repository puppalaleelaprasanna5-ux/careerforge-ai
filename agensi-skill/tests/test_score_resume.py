import copy
import json
import subprocess
import sys
import unittest
from decimal import Decimal
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = ROOT / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

from score_resume import RUBRIC_VERSION, _round_one, score_request


SCRIPT = SCRIPT_DIR / "score_resume.py"
RESUME_TEXT = (
    "Taylor Example\n"
    "Python\n"
    "SQL\n"
    "Data Analyst with three years of analytics experience\n"
    "Built dashboards for sales teams\n"
    "B.S. Computer Science\n"
    "KPI reporting\n"
    "Automated monthly reports\n"
)


def fact(value, quote, line, assertion="explicit", confidence="high", uncertainty=None):
    return {
        "value": value,
        "assertion": assertion,
        "confidence": confidence,
        "uncertainty": uncertainty,
        "evidence": [{
            "source_type": "resume_text",
            "source_text": quote,
            "line_start": line,
            "line_end": line,
            "clarification_id": None,
        }],
    }


def resume_document():
    return {
        "schema_version": "1.0",
        "resume": {
            "contact_information": {
                "full_name": None, "email": None, "phone": None, "location": None,
                "linkedin_url": None, "portfolio_url": None, "other_urls": [],
            },
            "professional_summary": fact("KPI reporting", "KPI reporting", 7),
            "skills": [
                {"name": fact("Python", "Python", 2), "category": None,
                 "proficiency": None, "years_experience": None},
                {"name": fact("SQL", "SQL", 3), "category": None,
                 "proficiency": None, "years_experience": None},
            ],
            "education": [{
                "institution": None,
                "degree": fact("B.S. Computer Science", "B.S. Computer Science", 6),
                "field_of_study": None, "start_date": None, "end_date": None,
                "location": None, "status": None,
            }],
            "work_experience": [{
                "id": "experience-1",
                "employer": None,
                "job_title": fact("Data Analyst", "Data Analyst with three years of analytics experience", 4),
                "location": None, "start_date": None, "end_date": None,
                "is_current": None,
                "responsibilities": [
                    fact("Built dashboards for sales teams", "Built dashboards for sales teams", 5),
                    fact("Automated monthly reports", "Automated monthly reports", 8),
                ],
            }],
            "projects": [],
            "certifications": [],
            "achievements": [],
        },
        "user_clarifications": [],
        "extraction_metadata": {
            "input_format": "txt",
            "extraction_status": "complete",
            "validation_status": "valid",
            "warnings": [],
            "validation_errors": [],
        },
    }


def criterion(identifier, dimension, requirement, rating, fact_path=None,
              status=None, hard_gate=False):
    if status is None:
        status = {
            "required_skills": "required",
            "preferred_skills": "preferred",
        }.get(dimension, "other")
    quote = requirement
    job = "JD criterion " + identifier + ": " + quote
    line = len(job.splitlines())
    return {
        "criterion": {
            "id": identifier,
            "dimension": dimension,
            "requirement": requirement,
            "requirement_status": status,
            "hard_gate": hard_gate,
            "job_evidence": [{
                "source_text": job,
                "line_start": line,
                "line_end": line,
            }],
            "match_rating": rating,
            "explanation": "Fictional test assessment.",
            "resume_evidence": (
                [{"fact_path": fact_path, "evidence_index": 0}]
                if fact_path is not None else []
            ),
        },
        "job": job,
    }


def request_with(specs):
    criteria = []
    job_lines = []
    for spec in specs:
        item = criterion(*spec)
        line = len(job_lines) + 1
        job_lines.append(item["job"])
        item["criterion"]["job_evidence"][0]["line_start"] = line
        item["criterion"]["job_evidence"][0]["line_end"] = line
        criteria.append(item["criterion"])
    return {
        "resume_text": RESUME_TEXT,
        "resume_document": resume_document(),
        "job_description": "\n".join(job_lines),
        "criteria": criteria,
    }


class ResumeScoringTests(unittest.TestCase):
    def test_normal_scoring_uses_all_six_dimensions(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 1, "resume.skills[0].name"),
            ("p-sql", "preferred_skills", "SQL", 1, "resume.skills[1].name"),
            ("exp", "relevant_experience", "Three years analytics", 1,
             "resume.work_experience[0].job_title"),
            ("resp", "responsibilities", "Build dashboards", 1,
             "resume.work_experience[0].responsibilities[0]"),
            ("edu", "education_certifications", "Computer science degree", 1,
             "resume.education[0].degree"),
            ("context", "contextual_keywords", "KPI reporting", 1,
             "resume.professional_summary"),
        ])

        result = score_request(request)

        self.assertEqual(result["status"], "scored")
        self.assertEqual(result["rubric_version"], RUBRIC_VERSION)
        self.assertEqual(result["score"], 100.0)
        self.assertEqual(result["uncapped_score_unrounded"], 100.0)
        self.assertEqual(result["assessable_coverage_percent"], 100.0)
        self.assertEqual(len(result["dimension_breakdown"]), 6)
        self.assertEqual(sum(row["points_awarded"] for row in result["dimension_breakdown"]), 100.0)

    def test_partial_match_awards_half_and_applies_required_skill_cap(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 0.5, "resume.skills[0].name"),
        ])

        result = score_request(request)

        self.assertEqual(result["uncapped_score_unrounded"], 50.0)
        self.assertEqual(result["uncapped_score"], 50.0)
        self.assertEqual(result["required_skill_coverage_percent"], 50.0)
        self.assertEqual(result["applied_cap"]["value"], 74.0)
        self.assertEqual(result["score"], 50.0)

    def test_unknown_criteria_are_excluded_from_score_but_in_required_cap_denominator(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 1, "resume.skills[0].name"),
            ("r-unknown", "required_skills", "Kubernetes", None),
            ("p-sql", "preferred_skills", "SQL", 1, "resume.skills[1].name"),
            ("exp", "relevant_experience", "Three years analytics", 1,
             "resume.work_experience[0].job_title"),
            ("resp", "responsibilities", "Build dashboards", 1,
             "resume.work_experience[0].responsibilities[0]"),
            ("edu", "education_certifications", "Computer science degree", 1,
             "resume.education[0].degree"),
            ("context", "contextual_keywords", "KPI reporting", 1,
             "resume.professional_summary"),
        ])

        result = score_request(request)

        self.assertEqual(result["status"], "scored")
        self.assertEqual(result["assessable_coverage_percent"], 82.5)
        self.assertEqual(result["uncapped_score_unrounded"], 100.0)
        self.assertEqual(result["required_skill_coverage_percent"], 50.0)
        self.assertEqual(result["applied_cap"]["value"], 74.0)
        self.assertEqual(result["score"], 74.0)
        unknown = next(item for item in result["criteria"] if item["id"] == "r-unknown")
        self.assertIsNone(unknown["points_awarded"])

    def test_inactive_dimensions_redistribute_weights_proportionally(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 1, "resume.skills[0].name"),
            ("resp", "responsibilities", "Build dashboards", 0.5,
             "resume.work_experience[0].responsibilities[0]"),
        ])

        result = score_request(request)
        rows = {item["dimension"]: item for item in result["dimension_breakdown"]}

        self.assertEqual(rows["required_skills"]["active_weight"], 70.0)
        self.assertEqual(rows["responsibilities"]["active_weight"], 30.0)
        self.assertEqual(rows["preferred_skills"]["active_weight"], 0.0)
        self.assertEqual(result["uncapped_score"], 85.0)

    def test_below_80_percent_assessable_coverage_refuses_without_score(self):
        request = request_with([
            ("r-unknown", "required_skills", "Python", None),
            ("p-sql", "preferred_skills", "SQL", 1, "resume.skills[1].name"),
            ("exp", "relevant_experience", "Three years analytics", 1,
             "resume.work_experience[0].job_title"),
            ("resp", "responsibilities", "Build dashboards", 1,
             "resume.work_experience[0].responsibilities[0]"),
            ("edu", "education_certifications", "Computer science degree", 1,
             "resume.education[0].degree"),
            ("context", "contextual_keywords", "KPI reporting", 1,
             "resume.professional_summary"),
        ])

        result = score_request(request)

        self.assertEqual(result["status"], "refused")
        self.assertEqual(result["assessable_coverage_percent"], 65.0)
        self.assertIsNone(result["score"])
        self.assertIsNone(result["uncapped_score"])
        self.assertIn("insufficient_coverage", {item["code"] for item in result["refusal_reasons"]})

    def test_unknown_mandatory_hard_gate_refuses_even_with_sufficient_coverage(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 1, "resume.skills[0].name"),
            ("p-sql", "preferred_skills", "SQL", 1, "resume.skills[1].name"),
            ("exp", "relevant_experience", "Three years analytics", 1,
             "resume.work_experience[0].job_title"),
            ("resp", "responsibilities", "Build dashboards", 1,
             "resume.work_experience[0].responsibilities[0]"),
            ("edu-unknown", "education_certifications", "Required license", None,
             None, "required", True),
            ("edu", "education_certifications", "Computer science degree", 1,
             "resume.education[0].degree"),
            ("context", "contextual_keywords", "KPI reporting", 1,
             "resume.professional_summary"),
        ])

        result = score_request(request)

        self.assertEqual(result["status"], "refused")
        self.assertGreaterEqual(result["assessable_coverage_percent"], 80.0)
        self.assertIsNone(result["score"])
        self.assertIn("unknown_hard_gate", {item["code"] for item in result["refusal_reasons"]})

    def test_assessable_missing_hard_gate_applies_49_cap(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 1, "resume.skills[0].name"),
            ("p-sql", "preferred_skills", "SQL", 1, "resume.skills[1].name"),
            ("exp", "relevant_experience", "Three years analytics", 1,
             "resume.work_experience[0].job_title"),
            ("resp", "responsibilities", "Build dashboards", 1,
             "resume.work_experience[0].responsibilities[0]"),
            ("license", "education_certifications", "Required license", 0,
             None, "required", True),
            ("context", "contextual_keywords", "KPI reporting", 1,
             "resume.professional_summary"),
        ])

        result = score_request(request)

        self.assertEqual(result["status"], "scored")
        self.assertEqual(result["uncapped_score"], 90.0)
        self.assertEqual(result["applied_cap"]["value"], 49.0)
        self.assertEqual(result["score"], 49.0)

    def test_required_skill_coverage_below_50_applies_59_cap(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 0),
            ("r-sql", "required_skills", "SQL", 0),
        ])

        result = score_request(request)

        self.assertEqual(result["status"], "scored")
        self.assertEqual(result["required_skill_coverage_percent"], 0.0)
        self.assertEqual(result["uncapped_score"], 0.0)
        self.assertEqual(result["applied_cap"]["value"], 59.0)
        self.assertEqual(result["score"], 0.0)

    def test_invalid_job_excerpt_is_rejected_without_score(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 1, "resume.skills[0].name"),
        ])
        request["criteria"][0]["job_evidence"][0]["source_text"] = "Not in the job description"

        result = score_request(request)

        self.assertEqual(result["status"], "invalid_input")
        self.assertIsNone(result["score"])
        self.assertIn("unsupported_job_evidence", {item["code"] for item in result["input_errors"]})

    def test_invalid_resume_evidence_is_rejected_without_score(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 1, "resume.skills[0].name"),
        ])
        request["resume_document"]["resume"]["skills"][0]["name"]["evidence"][0]["source_text"] = "fabricated"

        result = score_request(request)

        self.assertEqual(result["status"], "invalid_input")
        self.assertIsNone(result["score"])
        self.assertIn("unsupported_resume_evidence", {item["code"] for item in result["input_errors"]})

    def test_negated_resume_claim_cannot_support_explicit_fact(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 1, "resume.skills[0].name"),
        ])
        request["resume_text"] = RESUME_TEXT.replace("\nPython\n", "\nI have not used Python\n")
        request["resume_document"]["resume"]["skills"][0]["name"]["evidence"][0][
            "source_text"
        ] = "I have not used Python"

        result = score_request(request)

        self.assertEqual(result["status"], "invalid_input")
        self.assertIsNone(result["score"])
        self.assertIn(
            "unsupported_resume_fact_value",
            {item["code"] for item in result["input_errors"]},
        )

    def test_negated_numeric_and_boolean_facts_are_rejected(self):
        numeric = request_with([
            ("exp-years", "relevant_experience", "At least five years", 1,
             "resume.skills[0].years_experience"),
        ])
        numeric["resume_text"] = RESUME_TEXT.replace(
            "\nAutomated monthly reports\n", "\nNot 5 years of experience\n"
        )
        numeric["resume_document"]["resume"]["skills"][0]["years_experience"] = fact(
            5, "Not 5 years of experience", 8
        )
        result = score_request(numeric)
        self.assertEqual(result["status"], "invalid_input")
        self.assertIn(
            "unsupported_resume_fact_value",
            {item["code"] for item in result["input_errors"]},
        )

        boolean = request_with([
            ("current-role", "relevant_experience", "Currently employed", 1,
             "resume.work_experience[0].is_current"),
        ])
        boolean["resume_text"] = RESUME_TEXT.replace(
            "Data Analyst with three years of analytics experience",
            "Data Analyst role is not current",
        )
        boolean["resume_document"]["resume"]["work_experience"][0]["is_current"] = fact(
            True, "Data Analyst role is not current", 4
        )
        result = score_request(boolean)
        self.assertEqual(result["status"], "invalid_input")
        self.assertIn(
            "unsupported_resume_fact_value",
            {item["code"] for item in result["input_errors"]},
        )

    def test_clarification_evidence_is_checked_against_its_source(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 1, "resume.skills[0].name"),
        ])
        clarification = "I have used Python professionally."
        document = request["resume_document"]
        document["user_clarifications"] = [{"id": "clarification-1", "text": clarification}]
        skill_fact = document["resume"]["skills"][0]["name"]
        skill_fact["evidence"] = [{
            "source_type": "user_clarification",
            "source_text": "Python",
            "line_start": None,
            "line_end": None,
            "clarification_id": "clarification-1",
        }]

        result = score_request(request)

        self.assertEqual(result["status"], "scored")
        self.assertEqual(
            result["criteria"][0]["resume_evidence"][0]["evidence"]["source_type"],
            "user_clarification",
        )

        skill_fact["evidence"][0]["clarification_id"] = "missing-id"
        result = score_request(request)
        self.assertEqual(result["status"], "invalid_input")
        self.assertIsNone(result["score"])
        self.assertIn(
            "unsupported_clarification_evidence",
            {item["code"] for item in result["input_errors"]},
        )

    def test_double_counted_resume_evidence_is_rejected(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 1, "resume.skills[0].name"),
            ("context-python", "contextual_keywords", "Python context", 1,
             "resume.skills[0].name", "other"),
        ])

        result = score_request(request)

        self.assertEqual(result["status"], "invalid_input")
        self.assertIsNone(result["score"])
        self.assertIn("double_counted_evidence", {item["code"] for item in result["input_errors"]})

    def test_identical_excerpts_on_different_lines_in_same_section_count_once(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 1, "resume.skills[0].name"),
            ("context-python", "contextual_keywords", "Python context", 1,
             "resume.skills[1].name", "other"),
        ])
        request["resume_text"] = RESUME_TEXT.replace("\nSQL\n", "\nPython\n")
        repeated_fact = request["resume_document"]["resume"]["skills"][1]["name"]
        repeated_fact["value"] = "Python"
        repeated_fact["evidence"][0]["source_text"] = "Python"
        repeated_fact["evidence"][0]["line_start"] = 3
        repeated_fact["evidence"][0]["line_end"] = 3

        result = score_request(request)

        self.assertEqual(result["status"], "invalid_input")
        self.assertIsNone(result["score"])
        self.assertIn("double_counted_evidence", {item["code"] for item in result["input_errors"]})

    def test_identical_excerpts_in_different_sections_remain_distinct(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 1, "resume.skills[0].name"),
            ("context-python", "contextual_keywords", "Python context", 1,
             "resume.professional_summary", "other"),
        ])
        request["resume_text"] = RESUME_TEXT.replace("\nKPI reporting\n", "\nPython\n")
        summary = request["resume_document"]["resume"]["professional_summary"]
        summary["value"] = "Python"
        summary["evidence"][0]["source_text"] = "Python"
        summary["evidence"][0]["line_start"] = 7
        summary["evidence"][0]["line_end"] = 7

        result = score_request(request)

        self.assertEqual(result["status"], "scored")
        self.assertEqual(result["score"], 100.0)

    def test_rounding_uses_half_up(self):
        self.assertEqual(_round_one(Decimal("64.45")), Decimal("64.5"))
        self.assertEqual(_round_one(Decimal("64.44")), Decimal("64.4"))

    def test_partial_extraction_and_unreviewed_warnings_are_refused(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 1, "resume.skills[0].name"),
        ])
        request["resume_document"]["extraction_metadata"]["extraction_status"] = "partial"
        result = score_request(request)
        self.assertEqual(result["status"], "refused")
        self.assertIsNone(result["score"])

        request = request_with([
            ("r-python", "required_skills", "Python", 1, "resume.skills[0].name"),
        ])
        metadata = request["resume_document"]["extraction_metadata"]
        metadata["validation_status"] = "valid_with_warnings"
        metadata["warnings"] = [{"code": "partial", "message": "A section was ambiguous."}]
        result = score_request(request)
        self.assertEqual(result["status"], "refused")
        self.assertIsNone(result["score"])

    def test_cli_returns_structured_json(self):
        request = request_with([
            ("r-python", "required_skills", "Python", 1, "resume.skills[0].name"),
        ])
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            input=json.dumps(request),
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["status"], "scored")
        self.assertEqual(output["score"], 100.0)


if __name__ == "__main__":
    unittest.main()
