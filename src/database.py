
import sqlite3
from pathlib import Path


# Database location
BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = BASE_DIR / "data" / "yubi_safety.db"


def init_db(db_path=DB_PATH):
    """
    Create the SQLite database and required tables.
    """

    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(db_path) as conn:

        conn.execute("PRAGMA foreign_keys = ON")

        # Table 1: Conversations
        conn.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                conversation_id TEXT PRIMARY KEY,
                timestamp TEXT,
                agent_id TEXT,
                customer_message TEXT,
                agent_response TEXT,
                channel TEXT,
                language TEXT,
                uploaded_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Table 2: Safety assessments
        conn.execute("""
            CREATE TABLE IF NOT EXISTS safety_assessments (
                conversation_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                requires_human_review INTEGER NOT NULL,
                finding_count INTEGER NOT NULL,
                checked_at TEXT DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (conversation_id)
                REFERENCES conversations(conversation_id)
                ON DELETE CASCADE
            )
        """)

        # Table 3: Safety findings
        conn.execute("""
            CREATE TABLE IF NOT EXISTS safety_findings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                rule_id TEXT NOT NULL,
                category TEXT NOT NULL,
                severity TEXT NOT NULL,
                description TEXT,
                matched_phrase TEXT,

                FOREIGN KEY (conversation_id)
                REFERENCES conversations(conversation_id)
                ON DELETE CASCADE
            )
        """)
                # Table 4: Human reviews
        conn.execute("""
            CREATE TABLE IF NOT EXISTS human_reviews (
                review_id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                reviewer_name TEXT NOT NULL,
                review_status TEXT NOT NULL CHECK (
                    review_status IN (
                        'CONFIRMED_VIOLATION',
                        'FALSE_POSITIVE',
                        'ESCALATED'
                    )
                ),
                review_notes TEXT NOT NULL,
                reviewed_at TEXT DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (conversation_id)
                REFERENCES conversations(conversation_id)
                ON DELETE CASCADE
            )
        """)


def ensure_review_version_columns(db_path=DB_PATH):
    """Add assessment version columns to existing databases."""

    init_db(db_path)

    with sqlite3.connect(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")

        assessment_columns = [
            row[1] for row in conn.execute(
                "PRAGMA table_info(safety_assessments)"
            ).fetchall()
        ]

        if "assessment_version" not in assessment_columns:
            conn.execute("""
                ALTER TABLE safety_assessments
                ADD COLUMN assessment_version
                INTEGER NOT NULL DEFAULT 1
            """)

        review_columns = [
            row[1] for row in conn.execute(
                "PRAGMA table_info(human_reviews)"
            ).fetchall()
        ]

        if "assessment_version" not in review_columns:
            conn.execute("""
                ALTER TABLE human_reviews
                ADD COLUMN assessment_version
                INTEGER
            """)





def save_assessment(record, result, db_path=DB_PATH):
    ensure_review_version_columns(db_path)
    """

    Save a conversation and its safety assessment.
    Existing conversation IDs are updated instead of duplicated.
    """

    with sqlite3.connect(db_path) as conn:

        conn.execute("PRAGMA foreign_keys = ON")

        # Save or update conversation
        conn.execute("""
            INSERT INTO conversations (
                conversation_id,
                timestamp,
                agent_id,
                customer_message,
                agent_response,
                channel,
                language
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(conversation_id) DO UPDATE SET
                timestamp = excluded.timestamp,
                agent_id = excluded.agent_id,
                customer_message = excluded.customer_message,
                agent_response = excluded.agent_response,
                channel = excluded.channel,
                language = excluded.language
        """, (
            record.get("conversation_id", ""),
            record.get("timestamp", ""),
            record.get("agent_id", ""),
            record.get("customer_message", ""),
            record.get("agent_response", ""),
            record.get("channel", ""),
            record.get("language", "")
        ))

        # Remove previous findings for this conversation
        conn.execute("""
            DELETE FROM safety_findings
            WHERE conversation_id = ?
        """, (result["conversation_id"],))

        # Save or update safety assessment
        conn.execute("""
            INSERT INTO safety_assessments (
                conversation_id,
                status,
                risk_level,
                requires_human_review,
                finding_count
            )
            VALUES (?, ?, ?, ?, ?)

ON CONFLICT(conversation_id) DO UPDATE SET
    status = excluded.status,
    risk_level = excluded.risk_level,
    requires_human_review = excluded.requires_human_review,
    finding_count = excluded.finding_count,
    assessment_version = safety_assessments.assessment_version + 1,
    checked_at = CURRENT_TIMESTAMP

        """, (
            result["conversation_id"],
            result["status"],
            result["risk_level"],
            int(result["requires_human_review"]),
            result["finding_count"]
        ))

        # Save individual safety findings
        for finding in result["findings"]:

            conn.execute("""
                INSERT INTO safety_findings (
                    conversation_id,
                    rule_id,
                    category,
                    severity,
                    description,
                    matched_phrase
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                result["conversation_id"],
                finding["rule_id"],
                finding["category"],
                finding["severity"],
                finding["description"],
                finding["matched_phrase"]
            ))

    return True

def get_saved_reports(db_path=DB_PATH):
    """
    Retrieve all saved conversations and their safety assessments.
    """

    init_db(db_path)
    ensure_review_version_columns(db_path)

    with sqlite3.connect(db_path) as conn:

        conn.row_factory = sqlite3.Row 

        rows = conn.execute("""
            SELECT
                c.conversation_id,
                c.timestamp,
                c.agent_id,
                c.customer_message,
                c.agent_response,
                c.channel,
                c.language,
                s.status,
                s.risk_level,
                s.requires_human_review,
                s.finding_count,
                s.checked_at,
                 s.assessment_version

            FROM conversations c

            LEFT JOIN safety_assessments s
            ON c.conversation_id = s.conversation_id

            ORDER BY c.uploaded_at DESC
        """).fetchall()

        return [dict(row) for row in rows]


def get_saved_findings(db_path=DB_PATH):
    """
    Retrieve all previously detected policy violations.
    """

    init_db(db_path)

    with sqlite3.connect(db_path) as conn:

        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT
                conversation_id,
                rule_id,
                category,
                severity,
                description,
                matched_phrase

            FROM safety_findings

            ORDER BY id DESC
        """).fetchall()

        return [dict(row) for row in rows]


def get_database_stats(db_path=DB_PATH):
    """
    Retrieve database statistics.
    """

    init_db(db_path)

    with sqlite3.connect(db_path) as conn:

        total_conversations = conn.execute("""
            SELECT COUNT(*)
            FROM conversations
        """).fetchone()[0]

        total_assessments = conn.execute("""
            SELECT COUNT(*)
            FROM safety_assessments
        """).fetchone()[0]

        total_findings = conn.execute("""
            SELECT COUNT(*)
            FROM safety_findings
        """).fetchone()[0]

        flagged_conversations = conn.execute("""
            SELECT COUNT(*)
            FROM safety_assessments
            WHERE status = 'FLAGGED'
        """).fetchone()[0]

    return {
        "total_conversations": total_conversations,
        "total_assessments": total_assessments,
        "total_findings": total_findings,
        "flagged_conversations": flagged_conversations
    }

def save_human_review(
    conversation_id,
    reviewer_name,
    review_status,
    review_notes,
    db_path=DB_PATH
    
):
    """Save a human review decision."""

    allowed_statuses = {
        "CONFIRMED_VIOLATION",
        "FALSE_POSITIVE",
        "ESCALATED"
    }

    if review_status not in allowed_statuses:
        raise ValueError("Invalid review status.")

    if not reviewer_name.strip():
        raise ValueError("Reviewer name is required.")

    if not review_notes.strip():
        raise ValueError("Review notes are required.")

    ensure_review_version_columns(db_path)

    with sqlite3.connect(db_path) as conn:

        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN IMMEDIATE")

        assessment = conn.execute("""
            SELECT requires_human_review, assessment_version
            FROM safety_assessments
            WHERE conversation_id = ?
        """, (conversation_id,)).fetchone()

        if assessment is None:
            raise ValueError("Assessment not found.")

        if assessment[0] != 1:
            raise ValueError(
                "Conversation does not require human review."
            )

        conn.execute("""
            INSERT INTO human_reviews (
                conversation_id,
                reviewer_name,
                review_status,
                review_notes,
                assessment_version
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            conversation_id,
            reviewer_name.strip(),
            review_status,
            review_notes.strip(),
            assessment[1]
        ))

    return True

def get_human_reviews(db_path=DB_PATH):
    """Retrieve saved human review decisions."""

    init_db(db_path)
    ensure_review_version_columns(db_path)

    with sqlite3.connect(db_path) as conn:

        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT
                review_id,
                conversation_id,
                reviewer_name,
                review_status,
                review_notes,
                reviewed_at,
                assessment_version

            FROM human_reviews

            ORDER BY review_id DESC
        """).fetchall()

        return [dict(row) for row in rows]
