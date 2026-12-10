import datetime
import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils.datastructures import MultiValueDict
from PIL import Image

from accounts.models import Organization

from .forms import EventForm
from .forms import MAX_GALLERY_IMAGES
from .models import Event, EventImage


def gallery_upload(name):
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), color="blue").save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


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
        self.assertRedirects(
            response,
            reverse("events:create_step", args=[event.id, 2]),
        )
        self.assertEqual(event.organization, self.org_a)
        self.assertEqual(event.status, Event.Status.DRAFT)

        response = self.client.post(
            reverse("events:create_step", args=[event.id, 2]),
            {
                "organizer_name": "Org A",
                "contact_email": "a@test.com",
                "contact_phone": "",
                "promo_video_url": "",
            },
        )
        self.assertRedirects(
            response,
            reverse("events:create_step", args=[event.id, 3]),
        )
        response = self.client.post(
            reverse("events:create_step", args=[event.id, 3]),
            {
                "max_registrations": 50,
                "registration_start": "",
                "registration_end": "",
            },
        )
        self.assertRedirects(response, reverse("events:detail", args=[event.id]))
        event.refresh_from_db()
        self.assertEqual(event.organizer_name, "Org A")
        self.assertEqual(event.contact_email, "a@test.com")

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

    def test_takedown_hides_public_page(self):
        self.event.ticket_categories.create(name="General", quantity=5)
        self.event.status = Event.Status.PUBLISHED
        self.event.save()
        self.client.force_login(self.org_a)
        response = self.client.post(
            reverse("events:action", args=[self.event.id, "takedown"])
        )
        self.assertEqual(response.status_code, 302)
        self.event.refresh_from_db()
        self.assertTrue(self.event.is_taken_down)
        self.assertEqual(
            self.client.get(
                reverse("registrations:event_page", args=[self.event.slug])
            ).status_code,
            404,
        )

    def test_gallery_uploads_are_multiple_and_limited(self):
        files = MultiValueDict(
            {
                "gallery": [
                    gallery_upload("one.png"),
                    gallery_upload("two.png"),
                ]
            }
        )
        form = EventForm(
            data={},
            files=files,
            instance=self.event,
            only=["gallery"],
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(len(form.cleaned_data["gallery"]), 2)

        for index in range(MAX_GALLERY_IMAGES):
            EventImage.objects.create(
                event=self.event,
                image=f"events/gallery/existing-{index}.png",
            )
        limited_form = EventForm(
            data={},
            files=MultiValueDict(
                {"gallery": [gallery_upload("extra.png")]}
            ),
            instance=self.event,
            only=["gallery"],
        )
        self.assertFalse(limited_form.is_valid())
        self.assertIn("gallery", limited_form.errors)

    def test_edit_can_clear_banner_and_logo(self):
        self.event.banner.save("banner.png", gallery_upload("banner.png"))
        self.event.logo.save("logo.png", gallery_upload("logo.png"))
        self.client.force_login(self.org_a)

        response = self.client.post(
            reverse("events:edit", args=[self.event.id]),
            {
                "name": self.event.name,
                "description": self.event.description,
                "category": self.event.category,
                "event_date": self.event.event_date.isoformat(),
                "start_time": self.event.start_time.strftime("%H:%M"),
                "end_time": self.event.end_time.strftime("%H:%M"),
                "is_online": "",
                "venue": self.event.venue,
                "organizer_name": self.event.organizer_name,
                "contact_email": self.event.contact_email,
                "contact_phone": self.event.contact_phone,
                "banner-clear": "on",
                "logo-clear": "on",
                "max_registrations": self.event.max_registrations,
                "registration_start": "",
                "registration_end": "",
            },
        )

        self.assertRedirects(
            response, reverse("events:detail", args=[self.event.id])
        )
        self.event.refresh_from_db()
        self.assertFalse(self.event.banner)
        self.assertFalse(self.event.logo)
