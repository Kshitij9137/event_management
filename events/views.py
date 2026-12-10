from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, RestrictedError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from builder.services import ensure_event_builder
from registrations.models import Registration
from registrations.services import get_ticket_availability

from . import services
from .forms import (
    MAX_GALLERY_IMAGES,
    EventForm,
    STEP_FIELDS,
    TicketCategoryForm,
)
from .models import Event, EventImage
from .permissions import get_event_ticket_or_404, get_owned_event_or_404


def _save_event_form(form, event, user):
    with transaction.atomic():
        event = Event.objects.select_for_update().get(
            pk=event.pk, organization=user
        )
        uploads = form.cleaned_data.get("gallery") or []
        if event.images.count() + len(uploads) > MAX_GALLERY_IMAGES:
            form.add_error(
                "gallery",
                f"An event can have at most {MAX_GALLERY_IMAGES} extra images.",
            )
            return None
        for field_name in form._meta.fields:
            if field_name in form.cleaned_data:
                value = form.cleaned_data[field_name]
                if field_name in ("banner", "logo") and value is False:
                    value = None
                setattr(event, field_name, value)
        form.instance = event
        return form.save()


@login_required
def dashboard(request):
    today = timezone.localdate()
    events = Event.objects.filter(organization=request.user)
    regs = Registration.objects.filter(event__organization=request.user)
    context = {
        "total_events": events.count(),
        "active_events": events.filter(
            status=Event.Status.PUBLISHED,
            event_date__gte=today,
            is_taken_down=False,
        ).count(),
        "upcoming_events": (
            events.exclude(status=Event.Status.CANCELLED)
            .filter(event_date__gte=today)
            .order_by("event_date")[:5]
        ),
        "past_events": events.filter(event_date__lt=today).order_by("-event_date")[
            :5
        ],
        "total_registrations": regs.count(),
        "recent_registrations": regs.select_related(
            "event", "ticket_category"
        )[:8],
    }
    return render(request, "dashboard/dashboard.html", context)


@login_required
def event_list(request):
    events = Event.objects.filter(organization=request.user).annotate(
        ticket_count=Count("ticket_categories")
    )
    return render(request, "events/event_list.html", {"events": events})


@login_required
def event_create(request):
    if request.method == "POST":
        form = EventForm(request.POST, request.FILES, only=STEP_FIELDS[1])
        if form.is_valid():
            event = form.save(commit=False)
            event.organization = request.user
            event.organizer_name = request.user.org_name
            event.contact_email = request.user.email
            event.save()
            ensure_event_builder(event)
            return redirect(
                "events:create_step", event_id=event.id, step=2
            )
    else:
        form = EventForm(only=STEP_FIELDS[1])
    return render(
        request,
        "events/wizard_form.html",
        {
            "title": "Create event",
            "step": 1,
            "steps": (1, 2, 3),
            "submit_label": "Save and continue",
            "form": form,
            "cancel_url": "/dashboard/events/",
        },
    )


@login_required
def event_create_step(request, event_id, step):
    if step not in (2, 3):
        raise Http404("Unknown event creation step")
    event = get_owned_event_or_404(request, event_id)
    if request.method == "POST":
        form = EventForm(
            request.POST,
            request.FILES,
            instance=event,
            only=STEP_FIELDS[step],
        )
        if form.is_valid():
            saved_event = _save_event_form(form, event, request.user)
            if saved_event:
                event = saved_event
                if step == 2:
                    return redirect(
                        "events:create_step", event_id=event.id, step=3
                    )
                messages.success(
                    request,
                    "Event created. Add tickets and publish it when ready.",
                )
                return redirect("events:detail", event_id=event.id)
    else:
        form = EventForm(instance=event, only=STEP_FIELDS[step])
    return render(
        request,
        "events/wizard_form.html",
        {
            "title": f"Create event - step {step}",
            "event": event,
            "step": step,
            "steps": (1, 2, 3),
            "form": form,
            "gallery": event.images.all(),
            "submit_label": (
                "Save and continue" if step == 2 else "Finish event setup"
            ),
            "cancel_url": f"/dashboard/events/{event.id}/",
        },
    )


@login_required
@require_POST
def event_image_delete(request, event_id, image_id):
    event = get_owned_event_or_404(request, event_id)
    image = get_object_or_404(EventImage, pk=image_id, event=event)
    image.image.delete(save=False)
    image.delete()
    messages.success(request, "Gallery image removed.")
    return redirect("events:create_step", event_id=event.id, step=2)


@login_required
def event_detail(request, event_id):
    event = get_owned_event_or_404(request, event_id)
    return render(
        request,
        "events/event_detail.html",
        {
            "event": event,
            "availability": get_ticket_availability(event),
            "block_reason": services.get_registration_block_reason(event),
        },
    )


@login_required
def event_edit(request, event_id):
    event = get_owned_event_or_404(request, event_id)
    if request.method == "POST":
        form = EventForm(request.POST, request.FILES, instance=event)
        if form.is_valid():
            saved_event = _save_event_form(form, event, request.user)
            if saved_event:
                messages.success(request, "Event updated.")
                return redirect("events:detail", event_id=event.id)
    else:
        form = EventForm(instance=event)
    return render(
        request,
        "form_page.html",
        {
            "title": f"Edit: {event.name}",
            "submit_label": "Save changes",
            "form": form,
            "cancel_url": f"/dashboard/events/{event.id}/",
        },
    )


@login_required
def event_delete(request, event_id):
    event = get_owned_event_or_404(request, event_id)
    if request.method == "POST":
        event.delete()
        messages.success(request, "Event deleted.")
        return redirect("events:list")
    count = event.registrations.count()
    warning = (
        f'"{event.name}" and its ticket categories will be permanently deleted.'
    )
    if count:
        warning += f" This also deletes {count} participant registration(s)."
    return render(
        request,
        "confirm_delete.html",
        {
            "title": "Delete event?",
            "message": warning,
            "cancel_url": f"/dashboard/events/{event.id}/",
        },
    )


EVENT_ACTIONS = {
    "publish": services.publish_event,
    "unpublish": services.unpublish_event,
    "close": services.close_registrations,
    "reopen": services.reopen_registrations,
    "cancel": services.cancel_event,
    "takedown": services.take_down_event,
}


@login_required
@require_POST
def event_action(request, event_id, action):
    handler = EVENT_ACTIONS.get(action)
    if handler is None:
        raise Http404("Unknown action")
    event = get_owned_event_or_404(request, event_id)
    succeeded, message = handler(event)
    (messages.success if succeeded else messages.error)(request, message)
    return redirect("events:detail", event_id=event.id)


@login_required
def ticket_create(request, event_id):
    event = get_owned_event_or_404(request, event_id)
    if request.method == "POST":
        form = TicketCategoryForm(request.POST, event=event)
        if form.is_valid():
            ticket = form.save(commit=False)
            ticket.event = event
            ticket.save()
            messages.success(request, "Ticket category added.")
            return redirect("events:detail", event_id=event.id)
    else:
        form = TicketCategoryForm(event=event)
    return render(
        request,
        "form_page.html",
        {
            "title": f"Add ticket category: {event.name}",
            "submit_label": "Add category",
            "form": form,
            "cancel_url": f"/dashboard/events/{event.id}/",
        },
    )


@login_required
def ticket_edit(request, event_id, ticket_id):
    event = get_owned_event_or_404(request, event_id)
    ticket = get_event_ticket_or_404(event, ticket_id)
    if request.method == "POST":
        form = TicketCategoryForm(request.POST, instance=ticket, event=event)
        if form.is_valid():
            form.save()
            messages.success(request, "Ticket category updated.")
            return redirect("events:detail", event_id=event.id)
    else:
        form = TicketCategoryForm(instance=ticket, event=event)
    return render(
        request,
        "form_page.html",
        {
            "title": f"Edit ticket category: {ticket.name}",
            "submit_label": "Save",
            "form": form,
            "cancel_url": f"/dashboard/events/{event.id}/",
        },
    )


@login_required
def ticket_delete(request, event_id, ticket_id):
    event = get_owned_event_or_404(request, event_id)
    ticket = get_event_ticket_or_404(event, ticket_id)
    if request.method == "POST":
        try:
            ticket.delete()
            messages.success(request, "Ticket category deleted.")
        except RestrictedError:
            messages.error(
                request,
                "This ticket category already has registrations, so it can't be deleted.",
            )
        return redirect("events:detail", event_id=event.id)
    return render(
        request,
        "confirm_delete.html",
        {
            "title": "Delete ticket category?",
            "message": f'"{ticket.name}" will be permanently deleted.',
            "cancel_url": f"/dashboard/events/{event.id}/",
        },
    )
