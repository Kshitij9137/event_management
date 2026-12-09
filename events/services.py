from django.utils import timezone

from .models import Event


def get_registration_block_reason(event, now=None):
    now = now or timezone.now()
    if event.is_taken_down:
        return "This event is no longer available."
    if event.status != Event.Status.PUBLISHED:
        return "This event is not open for registration."
    if event.is_past:
        return "This event has already taken place."
    if event.registrations_closed:
        return "Registrations have been closed by the organizer."
    if event.registration_start and now < event.registration_start:
        return "Registration has not started yet."
    if event.registration_end and now > event.registration_end:
        return "Registration has ended."
    return None


def publish_event(event):
    if event.status == Event.Status.CANCELLED:
        return False, "A cancelled event cannot be published."
    if not event.ticket_categories.exists():
        return False, "Add at least one ticket category before publishing."
    event.status = Event.Status.PUBLISHED
    event.save(update_fields=["status", "updated_at"])
    return True, "Event published."


def unpublish_event(event):
    event.status = Event.Status.DRAFT
    event.save(update_fields=["status", "updated_at"])
    return True, "Event unpublished and moved back to draft."


def close_registrations(event):
    event.registrations_closed = True
    event.save(update_fields=["registrations_closed", "updated_at"])
    return True, "Registrations closed."


def reopen_registrations(event):
    event.registrations_closed = False
    event.save(update_fields=["registrations_closed", "updated_at"])
    return True, "Registrations reopened."


def cancel_event(event):
    event.status = Event.Status.CANCELLED
    event.save(update_fields=["status", "updated_at"])
    return True, "Event cancelled."


def take_down_event(event):
    event.is_taken_down = True
    event.save(update_fields=["is_taken_down", "updated_at"])
    return True, "The public event page has been taken down."
