from functools import wraps
from typing import Optional
from django.db import transaction
from audit.services import write_audit_event


def audited_admin_save(
    *, action: str, subject_type: str, subject_id: Optional[str] = None, request, instance, change, form
):
    """
    Use inside ModelAdmin.save_model; captures form diffs with business context.
    """
    with transaction.atomic():
        is_create = not change
        before = {} if is_create else {k: form.initial.get(k) for k in form.changed_data}
        # let admin save first to get instance.pk
        result = super(instance.__class__, instance).save()
        after = {k: getattr(instance, k) for k in form.changed_data}

        # compute field-level diff
        diff = {k: {"from": before.get(k), "to": after.get(k)} for k in after.keys()}

        write_audit_event(
            request_id=getattr(request, "request_id", "no-req"),
            actor=getattr(request, "actor", "anonymous"),
            action=action if not is_create else "admin.create_post",
            subject_type=subject_type,
            subject_id=str(subject_id or instance.pk),
            diff=diff or {"_": "no_changes"},
            reason="admin_form_save",
            idempotency_key=None,  # could pass e.g., f"admin:{instance.pk}:{instance.updated_at.isoformat()}"
        )
        return result


def audited_api(action: str, subject_type: str, id_getter):
    """
    Decorator for API views that mutate resources.
    `id_getter(request, obj)` must return subject_id as str.
    """

    def outer(fn):
        @wraps(fn)
        def inner(request, *args, **kwargs):
            before_state = {}
            result = fn(request, *args, **kwargs)  # execute write path inside
            obj = result if not hasattr(result, "data") else kwargs.get("obj") or None
            # You can adapt based on your API pattern—below is a minimal example.

            # Compute diff from request payload (demo-level)
            payload = getattr(request, "data", {}) or getattr(request, "POST", {})
            diff = {k: {"from": None, "to": v} for k, v in payload.items()}

            subject_id = id_getter(request, obj) if obj else str(kwargs.get("pk"))
            write_audit_event(
                request_id=getattr(request, "request_id", "no-req"),
                actor=getattr(request, "actor", "anonymous"),
                action=action,
                subject_type=subject_type,
                subject_id=str(subject_id),
                diff=diff or {"_": "no_changes"},
                reason="api_mutation",
            )
            return result

        return inner

    return outer
