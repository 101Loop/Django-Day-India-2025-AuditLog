import hashlib
import json
import datetime
import decimal
import uuid
from typing import Any


def _to_serializable(obj: Any):
    # Normalize common Django/Python types to stable strings
    if isinstance(obj, (datetime.datetime, datetime.date, datetime.time)):
        # Always UTC ISO8601 without microseconds jitter in hashing
        if isinstance(obj, datetime.datetime) and obj.tzinfo is not None:
            obj = obj.astimezone(datetime.timezone.utc)
        # isoformat() is stable; strip microseconds for consistency
        iso = obj.isoformat()
        if isinstance(obj, datetime.datetime) and obj.microsecond:
            iso = obj.replace(microsecond=0).isoformat()
        return iso
    if isinstance(obj, (decimal.Decimal,)):
        # Use plain string to avoid float rounding
        return str(obj)
    if isinstance(obj, (uuid.UUID,)):
        return str(obj)
    # Django model Choices/Enums often subclass str/int; default handles them.
    # Fallback for objects with __str__
    try:
        return str(obj)
    except Exception:
        return repr(obj)


def stable_hash(payload: dict) -> str:
    # canonicalize with sort_keys and a stable serializer
    data = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        default=_to_serializable,
    ).encode("utf-8")
    return hashlib.sha256(data).hexdigest()
