from django.db import models


class AuditEvent(models.Model):
    # identity
    id = models.BigAutoField(primary_key=True)
    ts = models.DateTimeField(auto_now_add=True)

    # who/what/why
    actor = models.CharField(max_length=200, blank=True, null=True)  # "user:<id>" or "service:<name>"
    action = models.CharField(max_length=200)  # e.g., "post.create", "post.update"
    subject_type = models.CharField(max_length=100)  # e.g., "Post"
    subject_id = models.CharField(max_length=100)  # e.g., "42"
    reason = models.CharField(max_length=300, blank=True, null=True)

    # business diff (small, typed JSON)
    diff = models.JSONField()  # field-level changes

    # request & idempotency
    request_id = models.CharField(max_length=64, db_index=True)  # trace or request UUID
    idempotency_key = models.CharField(max_length=100, blank=True, null=True)

    # tamper-evidence
    prev_hash = models.CharField(max_length=128, blank=True, null=True)
    hash = models.CharField(max_length=128, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=["subject_type", "subject_id", "-id"]),  # seek by id
            models.Index(fields=["action"]),
            models.Index(fields=["request_id"]),
        ]

    def __str__(self):
        return f"{self.id} {self.action} {self.subject_type}:{self.subject_id}"
