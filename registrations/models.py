import uuid

from django.db import models


def generate_registration_id():
    return "REG-" + uuid.uuid4().hex[:10].upper()


class Registration(models.Model):
    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="registrations"
    )
    ticket_category = models.ForeignKey(
        "events.TicketCategory",
        on_delete=models.RESTRICT,
        related_name="registrations",
    )
    registration_id = models.CharField(
        max_length=20,
        unique=True,
        default=generate_registration_id,
        editable=False,
    )
    participant_name = models.CharField(max_length=200)
    participant_email = models.EmailField()
    participant_phone = models.CharField(max_length=30, blank=True)
    answers = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "participant_email"],
                name="unique_participant_email_per_event",
            )
        ]

    def __str__(self):
        return f"{self.registration_id} - {self.participant_name}"
