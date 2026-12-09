from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from events.models import Event
from registrations.models import Registration


@staff_member_required(login_url="accounts:login")
def dashboard(request):
    events = Event.objects.select_related("organization").annotate(
        registration_count=Count("registrations")
    )
    return render(
        request,
        "siteadmin/dashboard.html",
        {
            "events": events.order_by("-created_at")[:100],
            "event_count": Event.objects.count(),
            "registration_count": Registration.objects.count(),
            "taken_down_count": Event.objects.filter(
                is_taken_down=True
            ).count(),
        },
    )


@staff_member_required(login_url="accounts:login")
@require_POST
def event_action(request, event_id, action):
    event = get_object_or_404(Event, pk=event_id)
    if action == "takedown":
        event.is_taken_down = True
        event.takedown_reason = request.POST.get("reason", "").strip()[:255]
        message = f'"{event.name}" was taken down.'
    elif action == "restore":
        event.is_taken_down = False
        event.takedown_reason = ""
        message = f'"{event.name}" was restored.'
    else:
        raise Http404("Unknown site-admin action.")
    event.save(
        update_fields=["is_taken_down", "takedown_reason", "updated_at"]
    )
    messages.success(request, message)
    return redirect("siteadmin:dashboard")
