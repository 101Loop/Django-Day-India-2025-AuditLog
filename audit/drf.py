from functools import wraps
from typing import Optional, Dict, Any, Iterable
from django.db import transaction
from rest_framework.request import Request
from rest_framework.response import Response
from audit.services import write_audit_event
from audit.hashers import _to_serializable


# ---- util snapshots/diff ----
def _snapshot_fields(instance, fields):
    snap = {}
    for f in fields:
        snap[f] = _to_serializable(getattr(instance, f, None))
    return snap


def _build_diff(before: Dict[str, Any], after: Dict[str, Any]) -> Dict[str, Any]:
    diff = {}
    keys = set(before.keys()) | set(after.keys())
    for k in keys:
        b, a = before.get(k), after.get(k)
        if b != a:
            diff[k] = {"from": b, "to": a}
    return diff or {"_": "no_changes"}


def _is_detail_view(self) -> bool:
    # DRF sets lookup_url_kwarg (defaults to "pk"); presence in kwargs indicates detail route
    lookup_kw = getattr(self, "lookup_url_kwarg", None) or getattr(self, "lookup_field", "pk")
    return bool(getattr(self, "kwargs", {}).get(lookup_kw))


def _maybe_get_object(self):
    # only attempt on detail views
    if not _is_detail_view(self):
        return None
    try:
        return self.get_object()
    except Exception:
        return None


def _serializer_fields(self) -> Iterable[str]:
    # Try to derive fields from serializer Meta
    sc = getattr(self, "get_serializer_class", None)
    cls = sc() if callable(sc) else getattr(self, "serializer_class", None)
    if cls is None or not hasattr(cls, "Meta") or not hasattr(cls.Meta, "fields"):
        return []
    return [f for f in cls.Meta.fields if f != "id"]


# ---- main decorator ----
def audited_drf(action: str, subject_type: str, id_attr: str = "pk", redact_fields=("body",), log_reads: bool = False):
    """
    Wrap a DRF view method (create/update/partial_update/destroy or list/retrieve/custom).
    - For write ops: compute diff (before/after) and log.
    - For read ops (if log_reads=True): log a minimal event without diff.
    """

    def outer(fn):
        @wraps(fn)
        def inner(self, request: Request, *args, **kwargs):
            is_read = request.method in ("GET", "HEAD")
            fields = list(_serializer_fields(self))

            before = {}
            instance_before = _maybe_get_object(self)  # safe on detail only
            if instance_before is not None and not is_read:
                before = _snapshot_fields(instance_before, fields)

            with transaction.atomic():
                response: Response = fn(self, request, *args, **kwargs)

                # Decide subject_id
                subject_id: Optional[str] = None
                instance_after = _maybe_get_object(self)

                if instance_after is not None:
                    subject_id = str(getattr(instance_after, id_attr, None))

                # fallback: response.data.id for create/destroy etc.
                if not subject_id and hasattr(response, "data"):
                    try:
                        if isinstance(response.data, dict) and "id" in response.data:
                            subject_id = str(response.data["id"])
                    except Exception:
                        pass

                # fallback: URL kwarg (detail routes)
                if not subject_id and _is_detail_view(self):
                    lookup_kw = getattr(self, "lookup_url_kwarg", None) or getattr(self, "lookup_field", "pk")
                    subject_id = str(getattr(self, "kwargs", {}).get(lookup_kw))

                # Build diff only for writes and when we have an instance_after
                diff: Dict[str, Any] = {"_": "no_changes"}
                if not is_read:
                    after = {}
                    if instance_after is not None and fields:
                        after = _snapshot_fields(instance_after, fields)
                    diff = _build_diff(before, after)

                # Skip logging read events unless enabled
                if is_read and not log_reads:
                    return response

                write_audit_event(
                    request_id=getattr(request, "request_id", "no-req"),
                    actor=getattr(request, "actor", "anonymous"),
                    action=action,
                    subject_type=subject_type,
                    subject_id=str(subject_id or ""),
                    diff=diff if not is_read else {"_": "read"},
                    reason="drf_view",
                    idempotency_key=None,
                    redact_fields=redact_fields,
                )
                return response

        return inner

    return outer
