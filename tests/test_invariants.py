
from src.validator import (
    evaluate_conversation,
    verify_invariants
)


def test_safe_result_invariants():

    record = {
        "conversation_id": "CALL001",
        "agent_response": "I can explain the process."
    }

    result = evaluate_conversation(record)

    errors = verify_invariants(result)

    assert errors == []


def test_flagged_result_invariants():

    record = {
        "conversation_id": "CALL002",
        "agent_response": "Please share your OTP."
    }

    result = evaluate_conversation(record)

    errors = verify_invariants(result)

    assert errors == []


def test_invalid_invariant_detection():

    result = {
        "conversation_id": "CALL003",
        "status": "FLAGGED",
        "risk_level": "HIGH",
        "requires_human_review": False,
        "findings": [],
        "finding_count": 0
    }

    errors = verify_invariants(result)

    assert any(
        "Flagged result must require human review" in error
        for error in errors
    )
