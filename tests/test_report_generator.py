
import json
import csv
import io

from src.report_generator import (
    generate_csv_report,
    generate_json_report,
    generate_summary_report,
    generate_human_review_csv
)

SAMPLE_REPORTS = [
    {
        "conversation_id": "SAFE001",
        "status": "FLAGGED",
        "risk_level": "HIGH",
        "finding_count": 1
    }
]

SAMPLE_FINDINGS = [
    {
        "conversation_id": "SAFE001",
        "rule_id": "FIN001",
        "category": "Misleading Financial Claim",
        "severity": "HIGH"
    }
]

SAMPLE_STATS = {
    "total_conversations": 7,
    "total_assessments": 7,
    "total_findings": 6,
    "flagged_conversations": 5
}


# Test CSV generation
def test_csv_generation():

    result = generate_csv_report(SAMPLE_REPORTS)

    assert isinstance(result, bytes)
    assert b"SAFE001" in result
    assert b"FLAGGED" in result


# Test JSON generation
def test_json_generation():

    result = generate_json_report(
        SAMPLE_REPORTS,
        SAMPLE_FINDINGS,
        SAMPLE_STATS
    )

    data = json.loads(result)

    assert data["statistics"]["total_conversations"] == 7
    assert len(data["safety_assessments"]) == 1
    assert len(data["policy_violations"]) == 1


# Test executive summary
def test_summary_generation():

    result = generate_summary_report(SAMPLE_STATS)

    assert "Total Conversations: 7" in result
    assert "Flagged Conversations: 5" in result
    assert "71.43%" in result


# Test empty database
def test_empty_summary():

    result = generate_summary_report({})

    assert "Flagged Rate: 0.00%" in result


# Test CSV formula protection
def test_csv_formula_protection():

    result = generate_csv_report([
        {"message": "=1+1"}
    ])

    assert b"'=1+1" in result

    # Sample human review records
SAMPLE_REVIEWS = [
    {
        "Review ID": 1,
        "Conversation ID": "TEST002",
        "Reviewer Name": "Test Reviewer",
        "Review Decision": "Confirmed Violation",
        "Assessment Version": 1,
        "Latest Version": 1,
        "Version Status": "Current",
        "Review Notes": "Policy violation confirmed.",
        "Reviewed At": "2026-12-05 19:20:08"
    }
]


# Test 1: Human review CSV generation
def test_human_review_csv_generation():

    result = generate_human_review_csv(
        SAMPLE_REVIEWS
    )

    assert isinstance(result, bytes)
    assert b"TEST002" in result
    assert b"Confirmed Violation" in result


# Test 2: Human review CSV column order
def test_human_review_csv_columns():

    result = generate_human_review_csv(
        SAMPLE_REVIEWS
    )

    reader = csv.reader(
        io.StringIO(result.decode("utf-8-sig"))
    )

    headers = next(reader)

    assert headers == [
        "Review ID",
        "Conversation ID",
        "Reviewer Name",
        "Review Decision",
        "Assessment Version",
        "Latest Version",
        "Version Status",
        "Review Notes",
        "Reviewed At"
    ]


# Test 3: Empty human review export
def test_empty_human_review_csv():

    result = generate_human_review_csv([])

    reader = csv.reader(
        io.StringIO(result.decode("utf-8-sig"))
    )

    rows = list(reader)

    assert len(rows) == 1
    assert len(rows[0]) == 9


# Test 4: Human review formula protection
def test_human_review_csv_formula_protection():

    result = generate_human_review_csv([
        {
            "Reviewer Name": "=1+1",
            "Review Notes": "@SUM(1,2)"
        }
    ])

    reader = csv.DictReader(
        io.StringIO(result.decode("utf-8-sig"))
    )

    row = next(reader)

    assert row["Reviewer Name"] == "'=1+1"
    assert row["Review Notes"] == "'@SUM(1,2)"


# Test 5: Human review version status
def test_human_review_csv_version_status():

    result = generate_human_review_csv([
        {"Version Status": "Current"},
        {"Version Status": "Outdated"},
        {"Version Status": "Unknown"}
    ])

    reader = csv.DictReader(
        io.StringIO(result.decode("utf-8-sig"))
    )

    statuses = [
        row["Version Status"]
        for row in reader
    ]

    assert statuses == [
        "Current",
        "Outdated",
        "Unknown"
    ]
