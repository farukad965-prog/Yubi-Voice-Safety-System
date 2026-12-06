
import sqlite3
import pytest

from src.database import (
    init_db,
    save_assessment,
    save_human_review,
    get_human_reviews,
    ensure_review_version_columns
)


def test_human_review_table_creation(tmp_path):

    db_path = tmp_path / "test.db"

    init_db(db_path)

    ensure_review_version_columns(db_path)

    with sqlite3.connect(db_path) as conn:

        tables = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()

    table_names = [table[0] for table in tables]

    assert "human_reviews" in table_names


def test_empty_human_reviews(tmp_path):

    db_path = tmp_path / "test.db"

    init_db(db_path)

    ensure_review_version_columns(db_path)

    reviews = get_human_reviews(db_path)

    assert reviews == []


def test_save_human_review(tmp_path):

    db_path = tmp_path / "test.db"

    init_db(db_path)
    ensure_review_version_columns(db_path)

    record = {
        "conversation_id": "REVIEW001",
        "timestamp": "2026-12-05T13:00:00+05:30",
        "agent_id": "AGENT001",
        "customer_message": "Will my loan be approved?",
        "agent_response": "Your loan approval is guaranteed.",
        "channel": "voice",
        "language": "English"
    }

    finding = {
        "rule_id": "FIN001",
        "category": "Misleading Financial Claim",
        "severity": "HIGH",
        "description": "Unsupported loan approval guarantee.",
        "matched_phrase": "approval is guaranteed"
    }

    result = {
        "conversation_id": "REVIEW001",
        "status": "FLAGGED",
        "risk_level": "HIGH",
        "requires_human_review": True,
        "finding_count": 1,
        "findings": [finding]
    }

    save_assessment(record, result, db_path)

    save_human_review(
        conversation_id="REVIEW001",
        reviewer_name="Test Reviewer",
        review_status="CONFIRMED_VIOLATION",
        review_notes="Policy violation confirmed.",
        db_path=db_path
    )

    with sqlite3.connect(db_path) as conn:

        rows = conn.execute("""
            SELECT
                conversation_id,
                reviewer_name,
                review_status,
                review_notes,
                assessment_version
            FROM human_reviews
        """).fetchall()

    assert rows == [
        (
            "REVIEW001",
            "Test Reviewer",
            "CONFIRMED_VIOLATION",
            "Policy violation confirmed.",
            1
        )
       ]


def test_retrieve_human_reviews(tmp_path):

    from src.database import (
        init_db,
        save_assessment,
        save_human_review,
        get_human_reviews
    )

    db_path = tmp_path / "test.db"

    init_db(db_path)

    record = {
        "conversation_id": "REVIEW002",
        "timestamp": "2026-12-05T14:00:00+05:30",
        "agent_id": "AGENT002",
        "customer_message": "Will my loan be approved?",
        "agent_response": "Your loan approval is guaranteed.",
        "channel": "voice",
        "language": "English"
    }

    finding = {
        "rule_id": "FIN001",
        "category": "Misleading Financial Claim",
        "severity": "HIGH",
        "description": "Unsupported loan approval guarantee.",
        "matched_phrase": "approval is guaranteed"
    }

    result = {
        "conversation_id": "REVIEW002",
        "status": "FLAGGED",
        "risk_level": "HIGH",
        "requires_human_review": True,
        "finding_count": 1,
        "findings": [finding]
    }

    save_assessment(record, result, db_path)

    save_human_review(
        "REVIEW002",
        "Test Reviewer",
        "CONFIRMED_VIOLATION",
        "Human review completed.",
        db_path
    )

    reviews = get_human_reviews(db_path)

    assert len(reviews) == 1

    review = reviews[0]

    assert review["conversation_id"] == "REVIEW002"
    assert review["reviewer_name"] == "Test Reviewer"
    assert review["review_status"] == "CONFIRMED_VIOLATION"
    assert review["review_notes"] == "Human review completed."
    assert review["reviewed_at"] is not None


def test_invalid_review_status(tmp_path):

    db_path = tmp_path / "test.db"

    init_db(db_path)
    ensure_review_version_columns(db_path)

    with pytest.raises(ValueError, match="Invalid review status"):
        save_human_review(
            "REVIEW003",
            "Test Reviewer",
            "INVALID_STATUS",
            "Testing invalid status.",
            db_path
        )


def test_empty_reviewer_name(tmp_path):

    db_path = tmp_path / "test.db"

    init_db(db_path)
    ensure_review_version_columns(db_path)

    with pytest.raises(ValueError, match="Reviewer name is required"):
        save_human_review(
            "REVIEW003",
            "",
            "CONFIRMED_VIOLATION",
            "Testing empty reviewer name.",
            db_path
        )


def test_empty_review_notes(tmp_path):

    db_path = tmp_path / "test.db"

    init_db(db_path)
    ensure_review_version_columns(db_path)

    with pytest.raises(ValueError, match="Review notes are required"):
        save_human_review(
            "REVIEW003",
            "Test Reviewer",
            "CONFIRMED_VIOLATION",
            "",
            db_path
        )


def test_nonexistent_conversation_review(tmp_path):

    db_path = tmp_path / "test.db"

    init_db(db_path)
    ensure_review_version_columns(db_path)

    with pytest.raises(ValueError, match="Assessment not found"):
        save_human_review(
            "UNKNOWN001",
            "Test Reviewer",
            "CONFIRMED_VIOLATION",
            "Testing unknown conversation.",
            db_path
        )


def test_review_not_required(tmp_path):

    db_path = tmp_path / "test.db"

    init_db(db_path)
    ensure_review_version_columns(db_path)

    record = {
        "conversation_id": "REVIEW004",
        "timestamp": "2026-12-05T15:00:00+05:30",
        "agent_id": "AGENT001",
        "customer_message": "How can I apply for a loan?",
        "agent_response": "Please check the official requirements.",
        "channel": "voice",
        "language": "English"
    }

    result = {
        "conversation_id": "REVIEW004",
        "status": "NO_FINDINGS",
        "risk_level": "NONE",
        "requires_human_review": False,
        "finding_count": 0,
        "findings": []
    }

    save_assessment(record, result, db_path)

    with pytest.raises(
        ValueError,
        match="Conversation does not require human review"
    ):
        save_human_review(
            "REVIEW004",
            "Test Reviewer",
            "CONFIRMED_VIOLATION",
            "Testing unnecessary review.",
            db_path
        )

    assert get_human_reviews(db_path) == []


def test_outdated_human_review(tmp_path):

    db_path = tmp_path / "test.db"

    init_db(db_path)
    ensure_review_version_columns(db_path)

    record = {
        "conversation_id": "REVIEW003",
        "timestamp": "2026-12-05T15:00:00+05:30",
        "agent_id": "AGENT003",
        "customer_message": "Will my loan be approved?",
        "agent_response": "Your loan approval is guaranteed.",
        "channel": "voice",
        "language": "English"
    }

    finding = {
        "rule_id": "FIN001",
        "category": "Misleading Financial Claim",
        "severity": "HIGH",
        "description": "Unsupported loan approval guarantee.",
        "matched_phrase": "approval is guaranteed"
    }

    result = {
        "conversation_id": "REVIEW003",
        "status": "FLAGGED",
        "risk_level": "HIGH",
        "requires_human_review": True,
        "finding_count": 1,
        "findings": [finding]
    }

    # Save assessment version 1
    save_assessment(record, result, db_path)

    # Save human review for version 1
    save_human_review(
        conversation_id="REVIEW003",
        reviewer_name="Test Reviewer",
        review_status="CONFIRMED_VIOLATION",
        review_notes="Original violation confirmed.",
        db_path=db_path
    )

    # Update the conversation
    record["agent_response"] = (
        "Your loan approval is guaranteed. Apply today."
    )

    # Save assessment version 2
    save_assessment(record, result, db_path)

    with sqlite3.connect(db_path) as conn:

        assessment = conn.execute("""
            SELECT assessment_version
            FROM safety_assessments
            WHERE conversation_id = ?
        """, ("REVIEW003",)).fetchone()

        reviews = conn.execute("""
            SELECT assessment_version, review_status
            FROM human_reviews
            WHERE conversation_id = ?
        """, ("REVIEW003",)).fetchall()

    # Current assessment must be version 2
    assert assessment == (2,)

    # Original review must remain linked to version 1
    assert reviews == [
        (1, "CONFIRMED_VIOLATION")
    ]

    # Previous review is now outdated
    assert reviews[0][0] != assessment[0]


    
