import datetime

from django.test import TestCase
from django.urls import reverse

from accounts.models import Organization

from .forms import EventForm
from .models import Event


class OwnershipTests(TestCase):
    def setUp(self):
        self.org_a = Organization.objects.create_user(
            email="a@test.com",
            password="StrongPass123!",
            org_name="Org A",
        )
        self.org_b = Organization.objects.create_user(
            email="b@test.com",
            password="StrongPass123!",
            org_name="Org B",
        )
        self.event = Event.objects.create(
            organization=self.org_a,
            name="A Fest",
            description="Test",
            event_date=datetime.date.today() + datetime.timedelta(days=10),
            start_time=datetime.time(10, 0),
            end_time=datetime.time(12, 0),
            venue="Hall",
            organizer_name="A",
            contact_email="a@test.com",
            max_registrations=10,
        )

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(
            reverse("events:detail", args=[self.event.id])
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_other_org_cannot_access_event(self):
        self.client.force_login(self.org_b)
        for name in ("detail", "edit", "delete"):
            response = self.client.get(
                reverse(f"events:{name}", args=[self.event.id])
            )
            self.assertEqual(response.status_code, 404, name)

    def test_other_org_cannot_publish_or_delete(self):
        self.client.force_login(self.org_b)
        response = self.client.post(
            reverse("events:action", args=[self.event.id, "publish"])
        )
        self.assertEqual(response.status_code, 404)
        response = self.client.post(
            reverse("events:delete", args=[self.event.id])
        )
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Event.objects.filter(id=self.event.id).exists())

    def test_owner_can_view_event(self):
        self.client.force_login(self.org_a)
        response = self.client.get(
            reverse("events:detail", args=[self.event.id])
        )
        self.assertEqual(response.status_code, 200)

    def test_cannot_publish_without_tickets(self):
        self.client.force_login(self.org_a)
        self.client.post(
            reverse("events:action", args=[self.event.id, "publish"])
        )
        self.event.refresh_from_db()
        self.assertEqual(self.event.status, Event.Status.DRAFT)

    def test_event_creation_assigns_the_authenticated_organization(self):
        self.client.force_login(self.org_a)
        event_date = datetime.date.today() + datetime.timedelta(days=20)
        response = self.client.post(
            reverse("events:create"),
            {
                "name": "New event",
                "description": "Created by the organizer",
                "category": "conference",
                "event_date": event_date.isoformat(),
                "start_time": "10:00",
                "end_time": "12:00",
                "venue": "Main Hall",
                "organizer_name": "Org A",
                "contact_email": "a@test.com",
                "contact_phone": "",
                "max_registrations": 50,
                "registration_start": "",
                "registration_end": "",
            },
        )

        event = Event.objects.get(name="New event")
        self.assertRedirects(response, reverse("events:detail", args=[event.id]))
        self.assertEqual(event.organization, self.org_a)

    def test_other_org_cannot_modify_ticket_category(self):
        ticket = self.event.ticket_categories.create(name="General", quantity=50)
        self.client.force_login(self.org_b)

        response = self.client.post(
            reverse("events:ticket_delete", args=[self.event.id, ticket.id])
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(self.event.ticket_categories.filter(pk=ticket.pk).exists())

    def test_event_can_be_published_after_adding_ticket_category(self):
        self.event.ticket_categories.create(name="General", quantity=50)
        self.client.force_login(self.org_a)

        response = self.client.post(
            reverse("events:action", args=[self.event.id, "publish"])
        )

        self.assertRedirects(response, reverse("events:detail", args=[self.event.id]))
        self.event.refresh_from_db()
        self.assertEqual(self.event.status, Event.Status.PUBLISHED)

    def test_ticket_category_can_be_created_edited_and_deleted(self):
        self.client.force_login(self.org_a)
        response = self.client.post(
            reverse("events:ticket_create", args=[self.event.id]),
            {"name": "General", "description": "Standard access", "quantity": 50},
        )
        ticket = self.event.ticket_categories.get(name="General")
        self.assertRedirects(response, reverse("events:detail", args=[self.event.id]))

        response = self.client.post(
            reverse("events:ticket_edit", args=[self.event.id, ticket.id]),
            {"name": "VIP", "description": "Priority access", "quantity": 10},
        )
        self.assertRedirects(response, reverse("events:detail", args=[self.event.id]))
        ticket.refresh_from_db()
        self.assertEqual(ticket.name, "VIP")
        self.assertEqual(ticket.quantity, 10)

        response = self.client.post(
            reverse("events:ticket_delete", args=[self.event.id, ticket.id])
        )
        self.assertRedirects(response, reverse("events:detail", args=[self.event.id]))
        self.assertFalse(self.event.ticket_categories.exists())

    def test_event_form_requires_venue_and_end_time_after_start(self):
        form = EventForm(
            data={
                "name": "Invalid event",
                "description": "Test",
                "category": "conference",
                "event_date": (
                    datetime.date.today() + datetime.timedelta(days=1)
                ).isoformat(),
                "start_time": "12:00",
                "end_time": "11:00",
                "is_online": "",
                "venue": "",
                "organizer_name": "Org A",
                "contact_email": "a@test.com",
                "contact_phone": "",
                "max_registrations": 10,
                "registration_start": "",
                "registration_end": "",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("venue", form.errors)
        self.assertIn("end_time", form.errors)
