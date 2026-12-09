import logging

from django.conf import settings
from django.core.mail import send_mail

from .tickets import ticket_download_url

logger = logging.getLogger(__name__)


def send_confirmation_email(registration):
    event = registration.event
    body = (
        f"Hi {registration.participant_name},\n\n"
        f"You're registered for {event.name}!\n\n"
        f"Registration ID: {registration.registration_id}\n"
        f"Ticket: {registration.ticket_category.name}\n"
        f"Date: {event.event_date:%d %B %Y}, "
        f"{event.start_time:%I:%M %p} to {event.end_time:%I:%M %p}\n"
        f"Venue: {'Online' if event.is_online else event.venue}\n\n"
        f"Download your ticket: {ticket_download_url(registration)}\n\n"
        f"Keep this registration ID safe.\n\n- {event.organizer_name}"
    )
    try:
        send_mail(
            f"Registration confirmed: {event.name}",
            body,
            settings.DEFAULT_FROM_EMAIL,
            [registration.participant_email],
        )
    except Exception:
        logger.exception(
            "Could not send confirmation email for %s",
            registration.registration_id,
        )
