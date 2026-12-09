import datetime

from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from builder.models import RegistrationField
from builder.services import ensure_event_builder
from config.testing import make_event, make_org
from events.models import Event, TicketCategory

from .models import Registration


class RegistrationTests(TestCase):
    def setUp(self):
        self.org = make_org()
        self.event = make_event(
            self.org,
            status=Event.Status.PUBLISHED,
            max_registrations=2,
        )
        ensure_event_builder(self.event)
        self.general = TicketCategory.objects.create(
            event=self.event, name="General", quantity=5
        )
        self.vip = TicketCategory.objects.create(
            event=self.event, name="VIP", quantity=1
        )
        self.name_field = self.event.registration_fields.get(
            system_key="name"
        )
        self.email_field = self.event.registration_fields.get(
            system_key="email"
        )
        self.url = reverse(
            "registrations:event_page", args=[self.event.slug]
        )

    def submit(self, email="pat@test.com", ticket=None, **extra):
        data = {
            "ticket_category": (ticket or self.general).id,
            f"field_{self.name_field.id}": "Pat",
            f"field_{self.email_field.id}": email,
        }
        data.update(extra)
        return self.client.post(self.url, data)

    def test_valid_registration_saved_and_email_sent(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.submit()
        self.assertEqual(response.status_code, 302)
        registration = Registration.objects.get()
        self.assertTrue(
            registration.registration_id.startswith("REG-")
        )
        self.assertEqual(registration.ticket_category, self.general)
        self.assertEqual(
            registration.participant_email, "pat@test.com"
        )
        self.assertEqual(registration.answers[0]["label"], "Full Name")
        self.assertEqual(len(mail.outbox), 1)

    def test_draft_event_is_not_public(self):
        self.event.status = Event.Status.DRAFT
        self.event.save()
        self.assertEqual(
            self.client.get(self.url).status_code, 404
        )
        self.assertEqual(self.submit().status_code, 404)
        self.assertEqual(Registration.objects.count(), 0)

    def test_duplicate_email_rejected_case_insensitive(self):
        self.submit("pat@test.com")
        self.submit("PAT@Test.com")
        self.assertEqual(Registration.objects.count(), 1)

    def test_event_capacity_enforced(self):
        self.submit("a@test.com")
        self.submit("b@test.com")
        self.submit("c@test.com", ticket=self.vip)
        self.assertEqual(Registration.objects.count(), 2)

    def test_ticket_category_capacity_enforced(self):
        self.event.max_registrations = 10
        self.event.save()
        self.submit("a@test.com", ticket=self.vip)
        self.submit("b@test.com", ticket=self.vip)
        self.assertEqual(Registration.objects.count(), 1)

    def test_manually_closed_registration_rejected(self):
        self.event.registrations_closed = True
        self.event.save()
        self.submit()
        self.assertEqual(Registration.objects.count(), 0)

    def test_expired_registration_rejected(self):
        self.event.registration_end = (
            timezone.now() - datetime.timedelta(days=1)
        )
        self.event.save()
        self.submit()
        self.assertEqual(Registration.objects.count(), 0)

    def test_registration_not_started_rejected(self):
        self.event.registration_start = (
            timezone.now() + datetime.timedelta(days=1)
        )
        self.event.save()
        self.submit()
        self.assertEqual(Registration.objects.count(), 0)

    def test_ticket_of_another_event_rejected(self):
        other_event = make_event(self.org, name="Other Fest")
        foreign = TicketCategory.objects.create(
            event=other_event, name="Foreign", quantity=5
        )
        self.submit(ticket=foreign)
        self.assertEqual(Registration.objects.count(), 0)

    def test_invalid_dropdown_option_rejected(self):
        field = RegistrationField.objects.create(
            event=self.event,
            label="Year",
            field_type="dropdown",
            options=["1st Year", "2nd Year"],
            is_required=True,
            position=5,
        )
        self.submit(
            "a@test.com", **{f"field_{field.id}": "Hacker"}
        )
        self.assertEqual(Registration.objects.count(), 0)
        self.submit(
            "a@test.com", **{f"field_{field.id}": "1st Year"}
        )
        self.assertEqual(Registration.objects.count(), 1)

    def test_required_field_enforced_and_optional_allowed(self):
        required = RegistrationField.objects.create(
            event=self.event,
            label="College",
            field_type="text",
            is_required=True,
            position=5,
        )
        RegistrationField.objects.create(
            event=self.event,
            label="Age",
            field_type="number",
            is_required=False,
            position=6,
        )
        self.submit("a@test.com")
        self.assertEqual(Registration.objects.count(), 0)
        self.submit(
            "a@test.com",
            **{f"field_{required.id}": "MIT"},
        )
        self.assertEqual(Registration.objects.count(), 1)

    def test_bad_email_and_number_rejected(self):
        number = RegistrationField.objects.create(
            event=self.event,
            label="Age",
            field_type="number",
            is_required=True,
            position=5,
        )
        self.submit(
            "not-an-email", **{f"field_{number.id}": "20"}
        )
        self.submit(
            "a@test.com", **{f"field_{number.id}": "abc"}
        )
        self.assertEqual(Registration.objects.count(), 0)

    def test_confirmation_page_needs_same_session(self):
        response = self.submit()
        self.assertEqual(
            self.client.get(response.url).status_code, 200
        )
        self.client.logout()
        self.client.cookies.clear()
        self.assertEqual(
            self.client.get(response.url).status_code, 404
        )
