import csv
import datetime
import io
import os
import uuid

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.urls import reverse
from django.utils import timezone

from builder import services as builder_services
from config.common import validate_upload_image
from events.models import Event, TicketCategory
from events.services import get_registration_block_reason

from .emails import send_confirmation_email
from .forms import build_registration_form
from .models import Registration


class RegistrationError(Exception):
    pass


def private_upload_storage():
    return FileSystemStorage(location=settings.PRIVATE_UPLOAD_ROOT)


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


def _extract_answers(form, saved_uploads):
    name = email = phone = ""
    answers = []
    for registration_field in form.registration_fields:
        value = form.cleaned_data.get(f"field_{registration_field.id}")
        if registration_field.field_type == "file":
            value = saved_uploads.get(registration_field.id, "")
        elif isinstance(value, datetime.date):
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
    saved_uploads = {}
    storage = private_upload_storage()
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

            name, email, phone, _ = _extract_answers(form, saved_uploads)
            if event.registrations.filter(
                participant_email=email
            ).exists():
                raise RegistrationError(
                    "This email is already registered for this event."
                )

            for registration_field in form.registration_fields:
                if registration_field.field_type != "file":
                    continue
                upload = form.cleaned_data.get(
                    f"field_{registration_field.id}"
                )
                if upload:
                    validate_upload_image(upload)
                    extension = os.path.splitext(upload.name)[1].lower()
                    filename = f"{uuid.uuid4().hex}{extension}"
                    saved_uploads[registration_field.id] = storage.save(
                        filename, upload
                    )

            name, email, phone, answers = _extract_answers(
                form, saved_uploads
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
        for name in saved_uploads.values():
            storage.delete(name)
        raise RegistrationError(
            "This email is already registered for this event."
        )
    except OperationalError:
        for name in saved_uploads.values():
            storage.delete(name)
        raise RegistrationError(
            "We're very busy right now. Please try again in a moment."
        )
    except Exception:
        for name in saved_uploads.values():
            storage.delete(name)
        raise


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


def filter_registrations(event, filters):
    queryset = event.registrations.select_related("ticket_category")
    query = (filters.get("q") or "").strip()
    if query:
        queryset = queryset.filter(
            Q(participant_name__icontains=query)
            | Q(participant_email__icontains=query)
            | Q(participant_phone__icontains=query)
            | Q(registration_id__icontains=query)
        )
    if filters.get("ticket"):
        queryset = queryset.filter(ticket_category=filters["ticket"])
    if filters.get("date_from"):
        queryset = queryset.filter(
            created_at__date__gte=filters["date_from"]
        )
    if filters.get("date_to"):
        queryset = queryset.filter(created_at__date__lte=filters["date_to"])
    return queryset.order_by("-created_at", "-id")


def display_answers(registration):
    rows = []
    for answer in registration.answers:
        value = answer.get("value")
        if isinstance(value, list):
            value = ", ".join(str(item) for item in value)
        rows.append(
            {
                "label": answer.get("label", ""),
                "value": (
                    "Uploaded image"
                    if answer.get("type") == "file" and value
                    else value
                    if value not in (None, "")
                    else "-"
                ),
                "download_url": (
                    reverse(
                        "registrations:participant_file",
                        args=[
                            registration.event_id,
                            registration.id,
                            answer.get("field_id"),
                        ],
                    )
                    if answer.get("type") == "file" and value
                    else ""
                ),
            }
        )
    return rows


CSV_DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def safe_csv_value(value):
    if value is None:
        value = ""
    elif isinstance(value, (list, tuple)):
        value = "; ".join(str(item) for item in value)
    else:
        value = str(value)
    if value.startswith(CSV_DANGEROUS_PREFIXES):
        return "'" + value
    return value


def export_registrations_csv(event, queryset):
    registrations = list(queryset)
    system_ids = set(
        event.registration_fields.exclude(system_key="")
        .values_list("id", flat=True)
    )
    columns = {}
    for field in (
        event.registration_fields
        .filter(system_key="")
        .order_by("position", "id")
    ):
        columns[field.id] = field.label
    for registration in registrations:
        for answer in registration.answers:
            field_id = answer.get("field_id")
            if field_id not in system_ids and field_id not in columns:
                columns[field_id] = answer.get("label", "")

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            safe_csv_value(header)
            for header in [
                "Registration ID",
                "Name",
                "Email",
                "Phone",
                "Ticket",
                "Registered at",
                *columns.values(),
            ]
        ]
    )
    for registration in registrations:
        answers = {
            answer.get("field_id"): (
                "Uploaded image"
                if answer.get("type") == "file" and answer.get("value")
                else answer.get("value")
            )
            for answer in registration.answers
        }
        registered_at = timezone.localtime(
            registration.created_at
        ).strftime("%Y-%m-%d %H:%M")
        writer.writerow(
            [
                safe_csv_value(value)
                for value in [
                    registration.registration_id,
                    registration.participant_name,
                    registration.participant_email,
                    registration.participant_phone,
                    registration.ticket_category.name,
                    registered_at,
                    *[
                        answers.get(field_id, "") for field_id in columns
                    ],
                ]
            ]
        )

    response = HttpResponse(
        buffer.getvalue().encode("utf-8-sig"),
        content_type="text/csv; charset=utf-8",
    )
    response["Content-Disposition"] = (
        f'attachment; filename="{event.slug}-participants.csv"'
    )
    return response
