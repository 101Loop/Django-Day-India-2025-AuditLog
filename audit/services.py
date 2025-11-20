from typing import Optional, Dict, Any
from django.db import transaction
from django.db.models import Max
from .models import AuditEvent
from .hashers import stable_hash


def _latest_event(subject_type: str, subject_id: str) -> Optional[AuditEvent]:
    latest_id = AuditEvent.objects.filter(subject_type=subject_type, subject_id=subject_id).aggregate(Max("id"))[
        "id__max"
    ]
    if latest_id:
        return AuditEvent.objects.get(id=latest_id)
    return None


def _redact_value(field_name: str, value: Any) -> Any:
    # Simple demo redaction: mask emails and long strings; keep last 4 chars
    if isinstance(value, str) and "@" in value:
        prefix = "****@"
        domain = value.split("@", 1)[1][:3] + "..."
        return prefix + domain
    if isinstance(value, str) and len(value) > 8:
        return value[:2] + "****" + value[-2:]
    return value


def redact_diff(diff: Dict[str, Any], fields=("body",)) -> Dict[str, Any]:
    # Example: redact heavy/PII fields in the payload before storing
    redacted = {}
    for k, v in diff.items():
        if k in fields and isinstance(v, dict):
            # value change dict: {"from": "...", "to": "..."}
            redacted[k] = {
                "from": _redact_value(k, v.get("from")),
                "to": _redact_value(k, v.get("to")),
            }
        else:
            redacted[k] = v
    return redacted


@transaction.atomic
def write_audit_event(
    *,
    request_id: str,
    actor: str,
    action: str,
    subject_type: str,
    subject_id: str,
    diff: Dict[str, Any],
    reason: Optional[str] = None,
    idempotency_key: Optional[str] = None,
    redact_fields=("body",),
) -> AuditEvent:
    prev = _latest_event(subject_type, subject_id)
    safe_diff = redact_diff(diff, fields=redact_fields)

    payload = {
        "actor": actor,
        "action": action,
        "subject_type": subject_type,
        "subject_id": subject_id,
        "reason": reason,
        "diff": safe_diff,
        "request_id": request_id,
        "idempotency_key": idempotency_key,
        "prev_hash": prev.hash if prev else None,
    }
    event_hash = stable_hash(payload)

    event = AuditEvent.objects.create(
        actor=actor,
        action=action,
        subject_type=subject_type,
        subject_id=subject_id,
        reason=reason,
        diff=safe_diff,
        request_id=request_id,
        idempotency_key=idempotency_key,
        prev_hash=prev.hash if prev else None,
        hash=event_hash,
    )
    return event
