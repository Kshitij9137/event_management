import datetime
import io
import tempfile
from urllib.parse import urlparse

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from builder.models import RegistrationField
from builder.services import ensure_event_builder
from config.testing import make_event, make_org
from events.models import Event, TicketCategory
from PIL import Image

from .models import Registration
from .services import private_upload_storage
from .tickets import ticket_download_url, ticket_verification_url


def png_upload(name="proof.png"):
    image = Image.new("RGB", (4, 4), color="blue")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return SimpleUploadedFile(name, output.getvalue(), content_type="image/png")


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
        self.assertIn("Download your ticket", mail.outbox[0].body)

    def test_signed_ticket_link_returns_pdf_and_rejects_bad_token(self):
        self.submit()
        registration = Registration.objects.get()
        url = ticket_download_url(registration)
        response = self.client.get(urlparse(url).path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(b"".join(response.streaming_content).startswith(b"%PDF"))
        response.close()

        verify_path = urlparse(
            ticket_verification_url(registration)
        ).path
        self.assertContains(
            self.client.get(verify_path), "Valid ticket"
        )
        invalid_path = urlparse(url).path.rsplit("/", 2)[0] + "/invalid/"
        self.assertEqual(self.client.get(invalid_path).status_code, 404)

    def test_registration_upload_is_private_and_owner_download_is_protected(self):
        field = RegistrationField.objects.create(
            event=self.event,
            label="ID image",
            field_type="file",
            is_required=True,
            position=5,
        )
        with tempfile.TemporaryDirectory() as private_root:
            with override_settings(PRIVATE_UPLOAD_ROOT=private_root):
                response = self.submit(
                    "image@test.com",
                    **{f"field_{field.id}": png_upload()},
                )
                self.assertEqual(response.status_code, 302)
                registration = Registration.objects.get()
                answer = next(
                    row
                    for row in registration.answers
                    if row["field_id"] == field.id
                )
                stored_name = answer["value"]
                self.assertTrue(private_upload_storage().exists(stored_name))

                file_url = reverse(
                    "registrations:participant_file",
                    args=[self.event.id, registration.id, field.id],
                )
                self.assertEqual(self.client.get(file_url).status_code, 302)
                self.client.force_login(self.org)
                download = self.client.get(file_url)
                self.assertEqual(download.status_code, 200)
                self.assertTrue(download["Content-Disposition"].startswith("attachment"))
                download.close()

                detail = self.client.get(
                    reverse(
                        "registrations:participant_detail",
                        args=[self.event.id, registration.id],
                    )
                )
                self.assertContains(detail, "Download uploaded image")
                self.assertNotContains(detail, stored_name)
                csv_response = self.client.get(
                    reverse(
                        "registrations:participants_export",
                        args=[self.event.id],
                    )
                )
                csv_text = csv_response.content.decode("utf-8-sig")
                self.assertIn("Uploaded image", csv_text)
                self.assertNotIn(stored_name, csv_text)

                other = make_org("other@test.com", "Other")
                self.client.force_login(other)
                self.assertEqual(self.client.get(file_url).status_code, 404)

    def test_invalid_registration_upload_is_rejected(self):
        field = RegistrationField.objects.create(
            event=self.event,
            label="ID image",
            field_type="file",
            is_required=True,
            position=5,
        )
        self.submit(
            "bad-image@test.com",
            **{
                f"field_{field.id}": SimpleUploadedFile(
                    "proof.txt", b"not an image", content_type="text/plain"
                )
            },
        )
        self.assertEqual(Registration.objects.count(), 0)

    def test_participant_chart_is_rendered(self):
        self.submit()
        self.client.force_login(self.org)
        response = self.client.get(
            reverse("registrations:participants", args=[self.event.id])
        )
        self.assertContains(response, "registration-chart")
        self.assertContains(response, "Registrations over time")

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
