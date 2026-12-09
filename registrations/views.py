from django.http import FileResponse
from django.http import Http404
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.urls import reverse
from django.db.models.functions import TruncDate
import mimetypes
import os

from builder.services import ensure_event_builder
from events.models import Event
from events.permissions import get_owned_event_or_404

from .forms import ParticipantFilterForm, build_registration_form
from .models import Registration
from .services import (
    RegistrationError,
    get_event_page_context,
    get_ticket_availability,
    private_upload_storage,
    register_participant,
    display_answers,
    export_registrations_csv,
    filter_registrations,
)
from .tickets import (
    render_ticket_pdf,
    ticket_download_url,
    ticket_verification_url,
    verify_ticket_token,
)


def event_page(request, slug):
    event = get_object_or_404(
        Event,
        slug=slug,
        status=Event.Status.PUBLISHED,
        is_taken_down=False,
    )
    ensure_event_builder(event)
    availability = get_ticket_availability(event)
    form_class = build_registration_form(
        event, remaining=availability["by_ticket"]
    )

    if request.method == "POST":
        form = form_class(request.POST, request.FILES)
        if form.is_valid():
            try:
                registration = register_participant(event.id, form)
            except RegistrationError as error:
                form.add_error(None, str(error))
            else:
                request.session["last_registration"] = (
                    registration.registration_id
                )
                return redirect(
                    "registrations:confirmation",
                    slug=event.slug,
                    registration_id=registration.registration_id,
                )
    else:
        form = form_class()

    context = get_event_page_context(event, form=form)
    template = (
        "public/event_page_modern.html"
        if context["landing"].template_style == "modern"
        else "public/event_page.html"
    )
    return render(request, template, context)


def confirmation(request, slug, registration_id):
    registration = get_object_or_404(
        Registration.objects.select_related(
            "event", "ticket_category"
        ),
        registration_id=registration_id,
        event__slug=slug,
    )
    if (
        request.session.get("last_registration")
        != registration.registration_id
    ):
        raise Http404
    return render(
        request,
        "public/confirmation.html",
        {
            "registration": registration,
            "event": registration.event,
            "ticket_url": ticket_download_url(registration),
        },
    )


def ticket_pdf(_request, registration_id, token):
    verify_ticket_token(registration_id, token)
    registration = get_object_or_404(
        Registration.objects.select_related("event", "ticket_category"),
        registration_id=registration_id,
    )
    response = FileResponse(
        render_ticket_pdf(
            registration, ticket_verification_url(registration)
        ),
        content_type="application/pdf",
        as_attachment=True,
        filename=f"{registration.registration_id}-ticket.pdf",
    )
    return response


def ticket_verification(request, registration_id, token):
    verify_ticket_token(registration_id, token)
    registration = get_object_or_404(
        Registration.objects.select_related("event", "ticket_category"),
        registration_id=registration_id,
    )
    return render(
        request,
        "public/ticket_verification.html",
        {"registration": registration},
    )


@login_required
def participant_file(request, event_id, pk, field_id):
    event = get_owned_event_or_404(request, event_id)
    registration = get_object_or_404(
        Registration, pk=pk, event=event
    )
    answer = next(
        (
            item
            for item in registration.answers
            if item.get("field_id") == field_id
            and item.get("type") == "file"
            and item.get("value")
        ),
        None,
    )
    if answer is None:
        raise Http404("File not found.")
    stored_name = answer["value"]
    if os.path.basename(stored_name) != stored_name:
        raise Http404("File not found.")
    storage = private_upload_storage()
    try:
        file_handle = storage.open(stored_name, "rb")
    except FileNotFoundError as error:
        raise Http404("File not found.") from error
    return FileResponse(
        file_handle,
        as_attachment=True,
        filename=os.path.basename(stored_name),
        content_type=mimetypes.guess_type(stored_name)[0] or "application/octet-stream",
    )


PAGE_SIZE = 20


@login_required
def participant_list(request, event_id):
    event = get_owned_event_or_404(request, event_id)
    form = ParticipantFilterForm(request.GET, event=event)
    filters = form.cleaned_data if form.is_valid() else {}
    paginator = Paginator(
        filter_registrations(event, filters),
        PAGE_SIZE,
    )
    page = paginator.get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    daily = (
        event.registrations.annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(total=Count("id"))
        .order_by("day")
    )
    return render(
        request,
        "registrations/participants.html",
        {
            "event": event,
            "form": form,
            "page": page,
            "filter_query": params.urlencode(),
            "filters_active": any(filters.values()),
            "availability": get_ticket_availability(event),
            "chart_labels": [item["day"].isoformat() for item in daily],
            "chart_values": [item["total"] for item in daily],
        },
    )


@login_required
def participant_export(request, event_id):
    event = get_owned_event_or_404(request, event_id)
    form = ParticipantFilterForm(request.GET, event=event)
    if not form.is_valid():
        messages.error(
            request,
            "Please fix the filters before exporting.",
        )
        url = reverse(
            "registrations:participants",
            args=[event.id],
        )
        return redirect(f"{url}?{request.GET.urlencode()}")
    return export_registrations_csv(
        event,
        filter_registrations(event, form.cleaned_data),
    )


@login_required
def participant_detail(request, event_id, pk):
    event = get_owned_event_or_404(request, event_id)
    registration = get_object_or_404(
        Registration.objects.select_related("ticket_category"),
        pk=pk,
        event=event,
    )
    return render(
        request,
        "registrations/participant_detail.html",
        {
            "event": event,
            "registration": registration,
            "answers": display_answers(registration),
        },
    )
