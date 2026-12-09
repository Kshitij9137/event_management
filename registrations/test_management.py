import csv
import datetime
import io

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from builder.services import ensure_event_builder
from builder.models import RegistrationField
from config.testing import make_event, make_org
from events.models import TicketCategory

from .models import Registration
from .services import safe_csv_value


class ParticipantManagementTests(TestCase):
    def setUp(self):
        self.org = make_org()
        self.other = make_org("b@test.com", "Org B")
        self.event = make_event(
            self.org, status="published", max_registrations=500
        )
        ensure_event_builder(self.event)
        self.general = TicketCategory.objects.create(
            event=self.event, name="General", quantity=100
        )
        self.vip = TicketCategory.objects.create(
            event=self.event, name="VIP", quantity=100
        )
        self.college = RegistrationField.objects.create(
            event=self.event,
            label="College",
            field_type="text",
            is_required=False,
            position=5,
        )
        self.alice = self.make_reg(
            "Alice Smith", "alice@test.com", "9876500001", self.general
        )
        self.bob = self.make_reg(
            "Bob Jones", "bob@test.com", "9876500002", self.vip
        )
        self.evil = self.make_reg(
            '=HYPERLINK("http://evil")',
            "evil@test.com",
            "",
            self.general,
        )
        self.client.force_login(self.org)
        self.list_url = reverse(
            "registrations:participants", args=[self.event.id]
        )
        self.export_url = reverse(
            "registrations:participants_export",
            args=[self.event.id],
        )

    def make_reg(self, name, email, phone, ticket, event=None):
        return Registration.objects.create(
            event=event or self.event,
            ticket_category=ticket,
            participant_name=name,
            participant_email=email,
            participant_phone=phone,
            answers=[
                {
                    "field_id": self.college.id
                    if hasattr(self, "college")
                    else 99998,
                    "label": "College",
                    "type": "text",
                    "value": "MIT",
                },
                {
                    "field_id": 99999,
                    "label": "Old Question",
                    "type": "text",
                    "value": "legacy answer",
                },
            ],
        )

    def names(self, response):
        return [
            registration.participant_name
            for registration in response.context["page"]
        ]

    def read_csv(self, response):
        text = response.content.decode("utf-8-sig")
        self.assertNotIn("\ufeff", text)
        return list(csv.reader(io.StringIO(text)))

    def test_other_org_cannot_see_participants_or_export(self):
        self.client.force_login(self.other)
        urls = (
            self.list_url,
            self.export_url,
            reverse(
                "registrations:participant_detail",
                args=[self.event.id, self.alice.id],
            ),
        )
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_registration_from_another_event_is_404(self):
        other_event = make_event(self.org, name="Second Fest")
        foreign_ticket = TicketCategory.objects.create(
            event=other_event, name="General", quantity=5
        )
        foreign = self.make_reg(
            "Zed",
            "zed@test.com",
            "",
            foreign_ticket,
            event=other_event,
        )
        response = self.client.get(
            reverse(
                "registrations:participant_detail",
                args=[self.event.id, foreign.id],
            )
        )
        self.assertEqual(response.status_code, 404)

    def test_anonymous_is_redirected(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.list_url).status_code, 302)
        self.assertEqual(self.client.get(self.export_url).status_code, 302)

    def test_search_and_ticket_filter(self):
        self.assertEqual(
            self.names(self.client.get(self.list_url, {"q": "alice"})),
            ["Alice Smith"],
        )
        self.assertEqual(
            self.names(
                self.client.get(self.list_url, {"q": "bob@test"})
            ),
            ["Bob Jones"],
        )
        self.assertEqual(
            self.names(
                self.client.get(self.list_url, {"ticket": self.vip.id})
            ),
            ["Bob Jones"],
        )

    def test_ticket_from_another_event_is_rejected(self):
        other_event = make_event(self.org, name="Second Fest")
        foreign = TicketCategory.objects.create(
            event=other_event, name="Foreign", quantity=5
        )
        response = self.client.get(
            self.list_url, {"ticket": foreign.id}
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("ticket", response.context["form"].errors)

    def test_filter_by_registration_date(self):
        Registration.objects.filter(pk=self.alice.pk).update(
            created_at=timezone.now() - datetime.timedelta(days=10)
        )
        today = timezone.localdate()
        recent = self.names(
            self.client.get(
                self.list_url, {"date_from": today.isoformat()}
            )
        )
        self.assertNotIn("Alice Smith", recent)

    def test_invalid_date_range_shows_error(self):
        response = self.client.get(
            self.list_url,
            {
                "date_from": "2030-02-01",
                "date_to": "2030-01-01",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("date_to", response.context["form"].errors)

    def test_pagination(self):
        for index in range(25):
            self.make_reg(
                f"Extra {index}",
                f"extra{index}@test.com",
                "",
                self.general,
            )
        page1 = self.client.get(self.list_url)
        self.assertEqual(len(page1.context["page"]), 20)
        page2 = self.client.get(self.list_url, {"page": 2})
        self.assertEqual(len(page2.context["page"]), 8)

    def test_detail_shows_saved_answers(self):
        response = self.client.get(
            reverse(
                "registrations:participant_detail",
                args=[self.event.id, self.alice.id],
            )
        )
        self.assertContains(response, "College")
        self.assertContains(response, "MIT")
        self.assertContains(response, "Old Question")

    def test_export_contains_correct_data(self):
        response = self.client.get(self.export_url)
        self.assertTrue(response["Content-Type"].startswith("text/csv"))
        self.assertTrue(response.content.startswith(b"\xef\xbb\xbf"))
        rows = self.read_csv(response)
        self.assertEqual(
            rows[0][:6],
            [
                "Registration ID",
                "Name",
                "Email",
                "Phone",
                "Ticket",
                "Registered at",
            ],
        )
        self.assertIn("College", rows[0])
        self.assertIn("Old Question", rows[0])
        bob = next(row for row in rows if row[2] == "bob@test.com")
        self.assertEqual(bob[1], "Bob Jones")
        self.assertEqual(bob[4], "VIP")

    def test_export_blocks_formula_injection(self):
        rows = self.read_csv(self.client.get(self.export_url))
        evil = next(row for row in rows if row[2] == "evil@test.com")
        self.assertTrue(evil[1].startswith("'="))

    def test_export_respects_filters(self):
        rows = self.read_csv(
            self.client.get(self.export_url, {"q": "alice"})
        )
        self.assertEqual(len(rows), 2)
        rows = self.read_csv(
            self.client.get(
                self.export_url, {"ticket": self.vip.id}
            )
        )
        self.assertEqual(
            [row[2] for row in rows[1:]], ["bob@test.com"]
        )

    def test_export_with_invalid_filters_redirects_back(self):
        response = self.client.get(
            self.export_url,
            {
                "date_from": "2030-02-01",
                "date_to": "2030-01-01",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/participants/", response.url)

    def test_safe_csv_value(self):
        for dangerous in (
            "=1+1",
            "+91 98765",
            "-5",
            "@SUM(A1)",
            "\tcmd",
            "\rcmd",
        ):
            self.assertEqual(
                safe_csv_value(dangerous), "'" + dangerous
            )
        self.assertEqual(safe_csv_value("Normal text"), "Normal text")
        self.assertEqual(safe_csv_value(None), "")
        self.assertEqual(safe_csv_value(["a", "b"]), "a; b")
