from django.http import JsonResponse
from django.views.decorators.http import require_GET
from .models import AuditEvent


@require_GET
def changes(request):
    subject_type = request.GET.get("subject_type")
    subject_id = request.GET.get("subject_id")
    after_id = request.GET.get("after_id")  # seek pagination
    limit = int(request.GET.get("limit", 20))

    qs = AuditEvent.objects.all()
    if subject_type:
        qs = qs.filter(subject_type=subject_type)
    if subject_id:
        qs = qs.filter(subject_id=subject_id)
    if after_id:
        qs = qs.filter(id__lt=after_id)  # seek backwards (newest first)
    qs = qs.order_by("-id")[:limit]

    items = [
        {
            "id": e.id,
            "ts": e.ts.isoformat(),
            "actor": e.actor,
            "action": e.action,
            "subject_type": e.subject_type,
            "subject_id": e.subject_id,
            "reason": e.reason,
            "diff": e.diff,
            "prev_hash": e.prev_hash,
            "hash": e.hash,
            "request_id": e.request_id,
        }
        for e in qs
    ]
    next_after_id = items[-1]["id"] if items else None
    return JsonResponse({"items": items, "next_after_id": next_after_id})
