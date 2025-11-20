# audit/management/commands/verify_audit_chain.py
from django.core.management.base import BaseCommand
from django.db.models import F
from audit.models import AuditEvent
from audit.hashers import stable_hash


class Command(BaseCommand):
    help = "Verify tamper-evidence of AuditEvent chains per (subject_type, subject_id)."

    def add_arguments(self, parser):
        parser.add_argument("--subject-type", dest="subject_type")
        parser.add_argument("--subject-id", dest="subject_id")
        parser.add_argument("--limit", type=int, default=None)

    def handle(self, *args, **opts):
        qs = AuditEvent.objects.all().order_by("subject_type", "subject_id", "id")

        if opts["subject_type"]:
            qs = qs.filter(subject_type=opts["subject_type"])
        if opts["subject_id"]:
            qs = qs.filter(subject_id=opts["subject_id"])
        if opts["limit"]:
            qs = qs[: opts["limit"]]

        current_key = None
        prev_hash = None
        count_ok = 0

        for e in qs.iterator():
            key = (e.subject_type, e.subject_id)

            # new stream → reset expected chain head
            if key != current_key:
                current_key = key
                prev_hash = None  # first event in a stream must have prev_hash=None

            # recompute the expected hash using the stored prev_hash
            payload = {
                "actor": e.actor,
                "action": e.action,
                "subject_type": e.subject_type,
                "subject_id": e.subject_id,
                "reason": e.reason,
                "diff": e.diff,
                "request_id": e.request_id,
                "idempotency_key": e.idempotency_key,
                "prev_hash": prev_hash,
            }
            expected_hash = stable_hash(payload)

            # validate both the link and the node hash
            if e.prev_hash != prev_hash:
                self.stderr.write(
                    self.style.ERROR(
                        f"Chain BREAK at id={e.id} for stream {key} "
                        f"(expected prev={prev_hash}, got prev={e.prev_hash})"
                    )
                )
                return

            if e.hash != expected_hash:
                self.stderr.write(
                    self.style.ERROR(
                        f"Hash MISMATCH at id={e.id} for stream {key} "
                        f"(expected hash={expected_hash}, got hash={e.hash})"
                    )
                )
                return

            # advance
            prev_hash = e.hash
            count_ok += 1

        self.stdout.write(self.style.SUCCESS(f"All chains OK ({count_ok} events checked)"))
