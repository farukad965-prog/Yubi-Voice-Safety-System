
from src.database import (
    init_db,
    save_assessment,
    get_saved_reports,
    get_saved_findings,
    get_database_stats
)


def test_database_retrieval(tmp_path):

    db_path = tmp_path / "test.db"

    init_db(db_path)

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

    save_assessment(record, result, db_path)

    reports = get_saved_reports(db_path)
    findings = get_saved_findings(db_path)
    stats = get_database_stats(db_path)

    assert len(reports) == 1
    assert reports[0]["conversation_id"] == "SAFE001"
    assert reports[0]["risk_level"] == "HIGH"

    assert len(findings) == 1
    assert findings[0]["rule_id"] == "FIN001"

    assert stats["total_conversations"] == 1
    assert stats["total_assessments"] == 1
    assert stats["total_findings"] == 1
    assert stats["flagged_conversations"] == 1
