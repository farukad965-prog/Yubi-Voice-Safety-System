
from src.rule_engine import detect_violations


def evaluate_conversation(record):
    """
    Evaluate one validated conversation for safety risks.
    """

    conversation_id = record.get("conversation_id", "")

    agent_response = record.get("agent_response", "")

    findings = detect_violations(agent_response)

    # Determine the highest risk level
    severity_order = {
        "LOW": 1,
        "MEDIUM": 2,
        "HIGH": 3,
        "CRITICAL": 4
    }

    if findings:
        risk_level = max(
            findings,
            key=lambda item: severity_order[item["severity"]]
        )["severity"]

        status = "FLAGGED"
        requires_human_review = True

    else:
        risk_level = "NONE"
        status = "NO_FINDINGS"
        requires_human_review = False

    result = {
        "conversation_id": conversation_id,
        "status": status,
        "risk_level": risk_level,
        "requires_human_review": requires_human_review,
        "findings": findings,
        "finding_count": len(findings)
    }

    return result


def verify_invariants(result):
    """
    Check important safety result invariants.

    Return a list of invariant failures.
    """

    errors = []

    required_fields = [
        "conversation_id",
        "status",
        "risk_level",
        "requires_human_review",
        "findings",
        "finding_count"
    ]

    # Check required result fields
    for field in required_fields:
        if field not in result:
            errors.append(f"Missing result field: {field}")

    if errors:
        return errors

    # Check result status
    if result["status"] not in ["FLAGGED", "NO_FINDINGS"]:
        errors.append("Invalid safety status")

    # Check finding count
    if result["finding_count"] != len(result["findings"]):
        errors.append("Finding count mismatch")

    # Check whether flagged results require human review
    if result["status"] == "FLAGGED":
        if not result["requires_human_review"]:
            errors.append("Flagged result must require human review")

    # Check whether results without findings are consistent
    if result["status"] == "NO_FINDINGS":
        if result["findings"]:
            errors.append("NO_FINDINGS result contains findings")

        if result["requires_human_review"]:
            errors.append("Unexpected human review requirement")

    # Check individual finding structure
    for finding in result["findings"]:

        for field in [
            "rule_id",
            "category",
            "severity",
            "description",
            "matched_phrase"
        ]:
            if field not in finding:
                errors.append(
                    f"Finding missing required field: {field}"
                )

        if finding.get("severity") not in [
            "LOW", "MEDIUM", "HIGH", "CRITICAL"
        ]:
            errors.append("Invalid finding severity")

    return errors
