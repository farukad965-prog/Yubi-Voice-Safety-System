import sqlite3

from src.database import init_db, save_assessment


def test_assessment_version_increment(tmp_path):

    db_path = tmp_path / "test.db"

    init_db(db_path)

    record = {
        "conversation_id": "VERSION001",
        "agent_response": "First response"
    }

    result = {
        "conversation_id": "VERSION001",
        "status": "NO_FINDINGS",
        "risk_level": "NONE",
        "requires_human_review": False,
        "finding_count": 0,
        "findings": []
    }

    # Save first assessment
    assert save_assessment(record, result, db_path) is True

    with sqlite3.connect(db_path) as conn:

        version = conn.execute("""
            SELECT assessment_version
            FROM safety_assessments
            WHERE conversation_id = ?
        """, ("VERSION001",)).fetchone()[0]

    assert version == 1

    # Save second assessment
    record["agent_response"] = "Second response"

    assert save_assessment(record, result, db_path) is True

    with sqlite3.connect(db_path) as conn:

        version = conn.execute("""
            SELECT assessment_version
            FROM safety_assessments
            WHERE conversation_id = ?
        """, ("VERSION001",)).fetchone()[0]

    assert version == 2

    # Save third assessment
    record["agent_response"] = "Third response"

    assert save_assessment(record, result, db_path) is True

    with sqlite3.connect(db_path) as conn:

        version = conn.execute("""
            SELECT assessment_version
            FROM safety_assessments
            WHERE conversation_id = ?
        """, ("VERSION001",)).fetchone()[0]

        count = conn.execute("""
            SELECT COUNT(*)
            FROM safety_assessments
            WHERE conversation_id = ?
        """, ("VERSION001",)).fetchone()[0]

    assert version == 3
    assert count == 1