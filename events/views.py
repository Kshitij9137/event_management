from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import services
from .forms import EventForm, TicketCategoryForm
from .models import Event
from .permissions import get_event_ticket_or_404, get_owned_event_or_404


@login_required
def dashboard(request):
    today = timezone.localdate()
    events = Event.objects.filter(organization=request.user)
    context = {
        "total_events": events.count(),
        "active_events": events.filter(
            status=Event.Status.PUBLISHED, event_date__gte=today
        ).count(),
        "upcoming_events": (
            events.exclude(status=Event.Status.CANCELLED)
            .filter(event_date__gte=today)
            .order_by("event_date")[:5]
        ),
        "past_events": events.filter(event_date__lt=today).order_by("-event_date")[
            :5
        ],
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
        form = EventForm(request.POST, request.FILES)
        if form.is_valid():
            event = form.save(commit=False)
            event.organization = request.user
            event.save()
            messages.success(request, "Event created. Next, add ticket categories.")
            return redirect("events:detail", event_id=event.id)
    else:
        form = EventForm()
    return render(
        request,
        "form_page.html",
        {
            "title": "Create a new event",
            "submit_label": "Create event",
            "form": form,
            "cancel_url": "/dashboard/events/",
        },
    )


@login_required
def event_detail(request, event_id):
    event = get_owned_event_or_404(request, event_id)
    return render(
        request,
        "events/event_detail.html",
        {
            "event": event,
            "tickets": event.ticket_categories.all(),
            "block_reason": services.get_registration_block_reason(event),
        },
    )


@login_required
def event_edit(request, event_id):
    event = get_owned_event_or_404(request, event_id)
    if request.method == "POST":
        form = EventForm(request.POST, request.FILES, instance=event)
        if form.is_valid():
            form.save()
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
    return render(
        request,
        "confirm_delete.html",
        {
            "title": "Delete event?",
            "message": (
                f'"{event.name}" and all its ticket categories will be '
                "permanently deleted."
            ),
            "cancel_url": f"/dashboard/events/{event.id}/",
        },
    )


EVENT_ACTIONS = {
    "publish": services.publish_event,
    "unpublish": services.unpublish_event,
    "close": services.close_registrations,
    "reopen": services.reopen_registrations,
    "cancel": services.cancel_event,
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
        ticket.delete()
        messages.success(request, "Ticket category deleted.")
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
