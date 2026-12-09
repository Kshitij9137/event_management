from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from builder.services import ensure_event_builder
from events.models import Event

from .forms import build_registration_form
from .models import Registration
from .services import (
    RegistrationError,
    get_event_page_context,
    get_ticket_availability,
    register_participant,
)


def event_page(request, slug):
    event = get_object_or_404(
        Event, slug=slug, status=Event.Status.PUBLISHED
    )
    ensure_event_builder(event)
    availability = get_ticket_availability(event)
    form_class = build_registration_form(
        event, remaining=availability["by_ticket"]
    )

    if request.method == "POST":
        form = form_class(request.POST)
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

    return render(
        request,
        "public/event_page.html",
        get_event_page_context(event, form=form),
    )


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
        },
    )
