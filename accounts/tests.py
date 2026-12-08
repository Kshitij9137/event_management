from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class OrganizationAuthTests(TestCase):
    def test_signup_creates_and_authenticates_organization(self):
        response = self.client.post(
            reverse("accounts:signup"),
            {
                "org_name": "Example Org",
                "email": "Organizer@Example.com",
                "phone": "+1 555-123-4567",
                "description": "",
                "password1": "A-very-unique-passphrase-9!",
                "password2": "A-very-unique-passphrase-9!",
            },
        )

        self.assertRedirects(response, reverse("events:dashboard"))
        organization = get_user_model().objects.get(email="organizer@example.com")
        self.assertTrue(organization.check_password("A-very-unique-passphrase-9!"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), organization.pk)

    def test_signup_rejects_mismatched_passwords(self):
        response = self.client.post(
            reverse("accounts:signup"),
            {
                "org_name": "Example Org",
                "email": "organizer@example.com",
                "phone": "",
                "description": "",
                "password1": "A-very-unique-passphrase-9!",
                "password2": "Different-passphrase-8!",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Passwords do not match.")
        self.assertFalse(
            get_user_model().objects.filter(email="organizer@example.com").exists()
        )

    def test_signup_rejects_weak_passwords(self):
        response = self.client.post(
            reverse("accounts:signup"),
            {
                "org_name": "Example Org",
                "email": "organizer@example.com",
                "phone": "",
                "description": "",
                "password1": "123",
                "password2": "123",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "password")
        self.assertFalse(
            get_user_model().objects.filter(email="organizer@example.com").exists()
        )

    def test_login_accepts_email_case_insensitively(self):
        organization = get_user_model().objects.create_user(
            email="organizer@example.com",
            password="A-very-unique-passphrase-9!",
            org_name="Example Org",
        )

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "ORGANIZER@EXAMPLE.COM",
                "password": "A-very-unique-passphrase-9!",
            },
        )

        self.assertRedirects(response, reverse("events:dashboard"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), organization.pk)

    def test_logout_requires_post(self):
        organization = get_user_model().objects.create_user(
            email="organizer@example.com",
            password="A-very-unique-passphrase-9!",
            org_name="Example Org",
        )
        self.client.force_login(organization)

        response = self.client.get(reverse("accounts:logout"))

        self.assertEqual(response.status_code, 405)
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("home"))
        self.assertNotIn("_auth_user_id", self.client.session)
