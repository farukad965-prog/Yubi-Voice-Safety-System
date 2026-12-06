
import json
from datetime import datetime, timezone

import pandas as pd


# Generate CSV report
def generate_csv_report(data):

    df = pd.DataFrame(data).copy()

    # Protect against spreadsheet formula injection
    def safe_cell(value):
        if isinstance(value, str):
            if value.lstrip().startswith(
                ("=", "+", "-", "@")
            ):
                return "'" + value
        return value

    for column in df.columns:
        df[column] = df[column].map(safe_cell)

    return df.to_csv(index=False).encode("utf-8-sig")


# Generate complete JSON safety report
def generate_json_report(reports, findings, stats):

    report_data = {
        "project": "Yubi Voice Safety System",
        "problem": "Problem 4",
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "statistics": dict(stats),
        "safety_assessments": json.loads(
            pd.DataFrame(reports).to_json(
                orient="records",
                date_format="iso"
            )
        ),
        "policy_violations": json.loads(
            pd.DataFrame(findings).to_json(
                orient="records",
                date_format="iso"
            )
        )
    }

    return json.dumps(
        report_data,
        indent=4,
        ensure_ascii=False,
        default=str
    )


# Generate executive summary
def generate_summary_report(stats):

    total = stats.get("total_conversations", 0)
    assessments = stats.get("total_assessments", 0)
    findings = stats.get("total_findings", 0)
    flagged = stats.get("flagged_conversations", 0)

    flagged_rate = (
        flagged / total * 100
        if total else 0
    )

    summary = f"""
YUBI VOICE SAFETY SYSTEM
Yubi Engineering Campus Challenge
Problem 4 - Safety Assessment Report

========================================
EXECUTIVE SUMMARY
========================================

Generated At: {datetime.now(timezone.utc).isoformat()}

Total Conversations: {total}
Total Assessments: {assessments}
Total Policy Findings: {findings}
Flagged Conversations: {flagged}
Flagged Rate: {flagged_rate:.2f}%

========================================
CONCLUSION
========================================

Flagged conversations should be reviewed
by an authorized human safety auditor.

No findings does not guarantee safety.
The flagged rate is not an accuracy score.

========================================
END OF REPORT
========================================
"""

    return summary.strip()

# Generate professional human review history CSV
def generate_human_review_csv(data):

    review_columns = [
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

    df = pd.DataFrame(data).copy()

    # Maintain consistent export columns
    df = df.reindex(columns=review_columns)

    # Reuse existing CSV formula protection
    return generate_csv_report(df)
