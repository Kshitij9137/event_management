import datetime

from django.db import IntegrityError, OperationalError, transaction
from django.db.models import Count

from builder import services as builder_services
from events.models import Event, TicketCategory
from events.services import get_registration_block_reason

from .emails import send_confirmation_email
from .forms import build_registration_form
from .models import Registration


class RegistrationError(Exception):
    pass


def get_ticket_availability(event):
    counts = dict(
        Registration.objects.filter(event=event)
        .values_list("ticket_category_id")
        .annotate(total=Count("id"))
        .order_by()
    )
    total = sum(counts.values())
    event_remaining = max(event.max_registrations - total, 0)
    tickets = []
    by_ticket = {}
    for ticket in event.ticket_categories.all():
        used = counts.get(ticket.id, 0)
        remaining = min(max(ticket.quantity - used, 0), event_remaining)
        tickets.append(
            {"ticket": ticket, "used": used, "remaining": remaining}
        )
        by_ticket[ticket.id] = remaining
    return {
        "total": total,
        "event_remaining": event_remaining,
        "tickets": tickets,
        "by_ticket": by_ticket,
    }


def _extract_answers(form):
    name = email = phone = ""
    answers = []
    for registration_field in form.registration_fields:
        value = form.cleaned_data.get(f"field_{registration_field.id}")
        if isinstance(value, datetime.date):
            value = value.isoformat()
        elif isinstance(value, list):
            value = ", ".join(str(item) for item in value)
        elif value is None:
            value = ""
        answers.append(
            {
                "field_id": registration_field.id,
                "label": registration_field.label,
                "type": registration_field.field_type,
                "value": value,
            }
        )
        if registration_field.system_key == "name":
            name = str(value).strip()
        elif registration_field.system_key == "email":
            email = str(value).strip().lower()
        elif registration_field.field_type == "phone" and not phone:
            phone = str(value).strip()
    return name, email, phone, answers


def register_participant(event_id, form):
    try:
        with transaction.atomic():
            event = Event.objects.select_for_update().get(pk=event_id)
            ticket = (
                TicketCategory.objects.select_for_update()
                .filter(
                    pk=form.cleaned_data["ticket_category"].pk,
                    event=event,
                )
                .first()
            )
            if ticket is None:
                raise RegistrationError(
                    "Please choose a valid ticket category."
                )

            reason = get_registration_block_reason(event)
            if reason:
                raise RegistrationError(reason)
            if event.registrations.count() >= event.max_registrations:
                raise RegistrationError("Sorry, this event is full.")
            if ticket.registrations.count() >= ticket.quantity:
                raise RegistrationError(
                    f'Sorry, "{ticket.name}" tickets are sold out.'
                )

            name, email, phone, answers = _extract_answers(form)
            if event.registrations.filter(
                participant_email=email
            ).exists():
                raise RegistrationError(
                    "This email is already registered for this event."
                )

            registration = Registration.objects.create(
                event=event,
                ticket_category=ticket,
                participant_name=name,
                participant_email=email,
                participant_phone=phone,
                answers=answers,
            )
            transaction.on_commit(
                lambda: send_confirmation_email(registration)
            )
            return registration
    except IntegrityError:
        raise RegistrationError(
            "This email is already registered for this event."
        )
    except OperationalError:
        raise RegistrationError(
            "We're very busy right now. Please try again in a moment."
        )


def get_event_page_context(event, form=None, is_preview=False):
    landing = builder_services.ensure_event_builder(event)
    availability = get_ticket_availability(event)
    block_reason = get_registration_block_reason(event)
    if not block_reason:
        if not availability["tickets"]:
            block_reason = "Registration is not available yet."
        elif availability["event_remaining"] <= 0:
            block_reason = "Sorry, this event is full."
        elif all(
            ticket["remaining"] <= 0
            for ticket in availability["tickets"]
        ):
            block_reason = "All tickets are sold out."

    if form is None:
        form = build_registration_form(
            event, remaining=availability["by_ticket"]
        )()
    return {
        "event": event,
        "landing": landing,
        "form": form,
        "sections": builder_services.get_renderable_sections(landing),
        "availability": availability,
        "block_reason": block_reason,
        "is_preview": is_preview,
    }
