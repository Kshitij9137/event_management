from django.shortcuts import get_object_or_404

from .models import Event, TicketCategory


def get_owned_event_or_404(request, event_id):
    return get_object_or_404(Event, id=event_id, organization=request.user)


def get_event_ticket_or_404(event, ticket_id):
    return get_object_or_404(TicketCategory, id=ticket_id, event=event)
