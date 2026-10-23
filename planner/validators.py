import json
import uuid
from datetime import datetime, timezone

from .errors import NotFound, ValidationError

def ensure_unique(records, message, own_id=None, **match):
    """Raise ValidationError if another record has all the given field values."""
    for record_id, record in records.items():
        if record_id != own_id and all(record[k] == val for k, val in match.items()):
            raise ValidationError(message)

def parse(request):
    """Parse a JSON request string into a dict."""
    try:
        data = json.loads(request)
    except (TypeError, ValueError):
        raise ValidationError("request must be a valid JSON string")
    if not isinstance(data, dict):
        raise ValidationError("request must be a JSON object")
    return data


def text(data, key, max_len, required=True, default=None, allow_blank=False):
    """Return a trimmed string field, checking type, presence, blankness and length.

    A missing optional field gives `default`.
    """
    value = data.get(key)
    if value is None:
        if required:
            raise ValidationError(f"'{key}' is required")
        return default
    if not isinstance(value, str):
        raise ValidationError(f"'{key}' must be a string")
    value = value.strip()
    if not value and not allow_blank:
        raise ValidationError(f"'{key}' must not be empty")
    if len(value) > max_len:
        raise ValidationError(f"'{key}' can be max {max_len} characters")
    return value


def description(data, default=""):
    """Optional description, max 128 characters, may be blank."""
    return text(data, "description", 128, required=False, default=default, allow_blank=True)


def user_list(data, key, max_len):
    """Return a de-duplicated, non-empty list of ids."""
    value = data.get(key)
    if not isinstance(value, list) or not value:
        raise ValidationError(f"'{key}' must be a non-empty list")
    if len(value) > max_len:
        raise ValidationError(f"at most {max_len} '{key}' are allowed per request")
    if not all(isinstance(v, str) for v in value):
        raise ValidationError(f"'{key}' must contain only ids")
    return list(dict.fromkeys(value))


def get(collection, record_id, label):
    """Fetch a record by id or raise NotFound."""
    if not isinstance(record_id, str) or not record_id:
        raise ValidationError(f"{label} id is required")
    if record_id not in collection:
        raise NotFound(f"{label} not found")
    return collection[record_id]


def new_id():
    return uuid.uuid4().hex


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")