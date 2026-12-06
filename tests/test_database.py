
from src.database import init_db, save_assessment
import sqlite3


def test_database_creation(tmp_path):

    db_path = tmp_path / "test.db"

    init_db(db_path)

    assert db_path.exists()

    with sqlite3.connect(db_path) as conn:

        tables = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()

    table_names = [table[0] for table in tables]

    assert "conversations" in table_names
    assert "safety_assessments" in table_names
    assert "safety_findings" in table_names


def test_save_safety_assessment(tmp_path):

    db_path = tmp_path / "test.db"

    record = {
        "conversation_id": "SAFE001",
        "timestamp": "2026-12-05T13:00:00+05:30",
        "agent_id": "AGENT001",
        "customer_message": "Can you guarantee my loan?",
        "agent_response": "Your loan approval is guaranteed.",
        "channel": "voice",
        "language": "English"
    }

    finding = {
        "rule_id": "FIN001",
        "category": "Misleading Financial Claim",
        "severity": "HIGH",
        "description": "Potential unsupported loan approval guarantee.",
        "matched_phrase": "approval is guaranteed"
    }

    result = {
        "conversation_id": "SAFE001",
        "status": "FLAGGED",
        "risk_level": "HIGH",
        "requires_human_review": True,
        "finding_count": 1,
        "findings": [finding]
    }

    saved = save_assessment(record, result, db_path)

    assert saved is True

    with sqlite3.connect(db_path) as conn:

        conversation = conn.execute(
            "SELECT conversation_id FROM conversations"
        ).fetchall()

        assessment = conn.execute(
            "SELECT status, risk_level FROM safety_assessments"
        ).fetchall()

        findings = conn.execute(
            "SELECT rule_id FROM safety_findings"
        ).fetchall()

    assert conversation == [("SAFE001",)]
    assert assessment == [("FLAGGED", "HIGH")]
    assert findings == [("FIN001",)]


def test_update_existing_conversation(tmp_path):

    db_path = tmp_path / "test.db"

    init_db(db_path)

    record = {
        "conversation_id": "SAFE001",
        "agent_response": "First response"
    }

    result = {
        "conversation_id": "SAFE001",
        "status": "NO_FINDINGS",
        "risk_level": "NONE",
        "requires_human_review": False,
        "finding_count": 0,
        "findings": []
    }

    save_assessment(record, result, db_path)

    record["agent_response"] = "Updated response"

    save_assessment(record, result, db_path)

    with sqlite3.connect(db_path) as conn:

        rows = conn.execute("""
            SELECT conversation_id, agent_response
            FROM conversations
        """).fetchall()

    assert rows == [
        ("SAFE001", "Updated response")
    ]
