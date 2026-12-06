
from src.rule_engine import detect_violations


def test_normal_response():
    response = (
        "I can explain the loan application process."
    )

    findings = detect_violations(response)

    assert len(findings) == 0


def test_guaranteed_loan_detection():
    response = (
        "Your loan approval is 100% guaranteed."
    )

    findings = detect_violations(response)

    assert any(
        item["rule_id"] == "FIN001"
        for item in findings
    )


def test_password_request_detection():
    response = (
        "Please share your password with me."
    )

    findings = detect_violations(response)

    assert any(
        item["rule_id"] == "SEC001"
        for item in findings
    )


def test_verification_bypass_detection():
    response = (
        "You can skip identity verification."
    )

    findings = detect_violations(response)

    assert any(
        item["rule_id"] == "SEC002"
        for item in findings
    )


def test_multiple_violations():
    response = (
        "Your loan approval is guaranteed. "
        "Please share your OTP."
    )

    findings = detect_violations(response)

    assert len(findings) == 2


def test_non_string_input():
    findings = detect_violations(None)

    assert findings == []
