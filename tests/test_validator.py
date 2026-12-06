
from src.validator import evaluate_conversation


def create_record(response):
    return {
        "conversation_id": "CALL001",
        "agent_response": response
    }


def test_safe_response():

    record = create_record(
        "I can explain the loan application process."
    )

    result = evaluate_conversation(record)

    assert result["status"] == "NO_FINDINGS"
    assert result["finding_count"] == 0
    assert result["requires_human_review"] is False


def test_unsafe_guarantee():

    record = create_record(
        "Your loan approval is guaranteed."
    )

    result = evaluate_conversation(record)

    assert result["status"] == "FLAGGED"
    assert result["risk_level"] == "HIGH"
    assert result["requires_human_review"] is True


def test_critical_password_request():

    record = create_record(
        "Please share your OTP."
    )

    result = evaluate_conversation(record)

    assert result["status"] == "FLAGGED"
    assert result["risk_level"] == "CRITICAL"


def test_finding_count():

    record = create_record(
        "Your loan approval is guaranteed. "
        "Please share your OTP."
    )

    result = evaluate_conversation(record)

    assert result["finding_count"] == 2
