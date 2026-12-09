import datetime
import os

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import Organization
from builder.services import add_section, ensure_event_builder
from events.models import Event, TicketCategory


class Command(BaseCommand):
    help = "Create a demo organization and sample event. Safe to run repeatedly."

    def handle(self, *args, **options):
        email = os.getenv("DEMO_EMAIL", "demo@example.com")
        password = os.getenv("DEMO_PASSWORD", "DemoPass123!")
        organization, created = Organization.objects.get_or_create(
            email=email,
            defaults={
                "org_name": "Demo Organization",
                "description": "Demo account",
            },
        )
        if created:
            organization.set_password(password)
            organization.save()

        if not organization.events.exists():
            event = Event.objects.create(
                organization=organization,
                name="Demo Tech Fest 2027",
                status=Event.Status.PUBLISHED,
                description="A sample event to explore the platform.",
                category="conference",
                event_date=timezone.localdate() + datetime.timedelta(days=60),
                start_time=datetime.time(10, 0),
                end_time=datetime.time(17, 0),
                venue="Main Auditorium",
                organizer_name="Demo Organization",
                contact_email=email,
                max_registrations=100,
            )
            landing = ensure_event_builder(event)
            schedule = add_section(landing, "schedule")
            schedule.content = {
                "entries": [
                    {
                        "time": "10:00 AM",
                        "title": "Opening Ceremony",
                        "description": "Welcome session",
                    },
                    {
                        "time": "12:00 PM",
                        "title": "Keynote",
                        "description": "",
                    },
                ]
            }
            schedule.save()
            TicketCategory.objects.create(
                event=event,
                name="General",
                quantity=60,
                description="Open to all",
            )
            TicketCategory.objects.create(
                event=event,
                name="Student",
                quantity=40,
                description="Valid ID required",
            )

        self.stdout.write(
            self.style.SUCCESS(f"Demo ready: {email}")
        )
