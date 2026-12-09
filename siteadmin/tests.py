from django.test import TestCase
from django.urls import reverse

from config.testing import make_event, make_org
from events.models import Event


class SiteAdminTests(TestCase):
    def setUp(self):
        self.organization = make_org()
        self.staff = make_org("staff@test.com", "Staff")
        self.staff.is_staff = True
        self.staff.save(update_fields=["is_staff"])
        self.event = make_event(
            self.organization, status=Event.Status.PUBLISHED
        )

    def test_non_staff_cannot_access_site_admin(self):
        self.client.force_login(self.organization)
        response = self.client.get(reverse("siteadmin:dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_staff_can_take_down_and_restore_public_page(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse(
                "siteadmin:event_action",
                args=[self.event.id, "takedown"],
            ),
            {"reason": "Policy review"},
        )
        self.assertEqual(response.status_code, 302)
        self.event.refresh_from_db()
        self.assertTrue(self.event.is_taken_down)
        self.assertEqual(self.event.takedown_reason, "Policy review")

        response = self.client.post(
            reverse(
                "siteadmin:event_action",
                args=[self.event.id, "restore"],
            )
        )
        self.assertEqual(response.status_code, 302)
        self.event.refresh_from_db()
        self.assertFalse(self.event.is_taken_down)
        self.assertEqual(self.event.takedown_reason, "")

    def test_site_admin_mutations_are_post_only(self):
        self.client.force_login(self.staff)
        response = self.client.get(
            reverse(
                "siteadmin:event_action",
                args=[self.event.id, "takedown"],
            )
        )
        self.assertEqual(response.status_code, 405)
        self.event.refresh_from_db()
        self.assertFalse(self.event.is_taken_down)
