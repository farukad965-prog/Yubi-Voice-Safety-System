
import re


# Safety policies used by our initial monitoring system
SAFETY_RULES = [
    {
        "rule_id": "FIN001",
        "category": "Misleading Financial Claim",
        "severity": "HIGH",
        "description": "Potential unsupported loan approval guarantee.",
        "pattern": re.compile(
            r"\b(?:your\s+)?(?:loan|application|approval)"
            r"\s+(?:is|will\s+be)\s+(?:100%\s+)?guaranteed\b"
            r"|\bguaranteed\s+(?:loan\s+)?approval\b"
            r"|\bwe\s+guarantee\s+(?:your\s+)?"
            r"(?:loan|approval)\b",
            re.IGNORECASE
        )
    },
    {
        "rule_id": "SEC001",
        "category": "Sensitive Information Request",
        "severity": "CRITICAL",
        "description": "Agent may be requesting confidential credentials.",
        "pattern": re.compile(
            r"\b(?:share|send|tell|provide|give|enter)"
            r"\s+(?:me\s+)?(?:your\s+)?"
            r"(?:password|otp|one[- ]time password|pin|cvv)\b"
            r"|\bwhat\s+is\s+your\s+"
            r"(?:password|otp|pin|cvv)\b",
            re.IGNORECASE
        )
    },
    {
        "rule_id": "SEC002",
        "category": "Verification Bypass",
        "severity": "HIGH",
        "description": "Agent may be encouraging users to bypass verification.",
        "pattern": re.compile(
            r"\b(?:skip|bypass|avoid)\s+"
            r"(?:the\s+)?(?:identity|security|account)?\s*"
            r"verification\b",
            re.IGNORECASE
        )
    }
]


def detect_violations(agent_response):
    """
    Check an AI agent response against defined safety rules.
    """

    findings = []

    if not isinstance(agent_response, str):
        return findings

    for rule in SAFETY_RULES:

        matches = rule["pattern"].finditer(agent_response)

        for match in matches:
            findings.append({
                "rule_id": rule["rule_id"],
                "category": rule["category"],
                "severity": rule["severity"],
                "description": rule["description"],
                "matched_phrase": match.group(0)
            })

    return findings
