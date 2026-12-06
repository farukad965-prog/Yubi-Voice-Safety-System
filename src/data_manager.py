
import json
from datetime import datetime


REQUIRED_FIELDS = [
    "conversation_id",
    "timestamp",
    "agent_id",
    "customer_message",
    "agent_response",
    "channel",
    "language"
]


def validate_conversation(record):
    """
    Validate one conversation record.
    Returns an error message if invalid.
    """

    if not isinstance(record, dict):
        return "Record must be a JSON object"

    # Check required fields
    for field in REQUIRED_FIELDS:
        if field not in record:
            return f"Missing required field: {field}"

        if not isinstance(record[field], str):
            return f"Invalid data type for field: {field}"

        if not record[field].strip():
            return f"Empty required field: {field}"

    # Validate timestamp
    try:
        timestamp = datetime.fromisoformat(
            record["timestamp"].replace("Z", "+00:00")
        )

        if timestamp.tzinfo is None:
            return "Timestamp must include a timezone"

    except ValueError:
        return "Invalid timestamp format"

    # Validate communication channel
    if record["channel"].strip().lower() != "voice":
        return "Unsupported communication channel"

    
    # Normalize string fields
    normalized_record = dict(record)

    for key in REQUIRED_FIELDS:
        normalized_record[key] = record[key].strip()

    normalized_record["channel"] = "voice"

    return normalized_record


def process_conversations(data):
    """
    Process multiple conversation records.
    Separate valid and invalid records.
    """

    valid_records = []
    invalid_records = []
    seen_ids = set()

    if not isinstance(data, list):
        return [], [{
            "record": "input",
            "error": "Input must be a JSON array"
        }]

    for index, record in enumerate(data):

        result = validate_conversation(record)

        if isinstance(result, str):
            invalid_records.append({
                "record": index + 1,
                "error": result
            })
            continue

        conversation_id = result["conversation_id"]

        # Check duplicate conversation IDs
        if conversation_id in seen_ids:
            invalid_records.append({
                "record": index + 1,
                "error": "Duplicate conversation ID"
            })
            continue

        seen_ids.add(conversation_id)
        valid_records.append(result)

    return valid_records, invalid_records


def load_conversations(file_path):
    """
    Load conversation data from a JSON file.
    """

    try:
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)

        return process_conversations(data)

    except FileNotFoundError:
        return [], [{
            "record": "file",
            "error": "Conversation file not found"
        }]

    except json.JSONDecodeError:
        return [], [{
            "record": "file",
            "error": "Invalid JSON file"
        }]
