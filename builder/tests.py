from django.test import TestCase
from django.urls import reverse

from config.testing import make_event, make_org
from events.models import Event
from registrations.forms import build_registration_form

from .forms import LandingPageForm, RegistrationFieldForm
from .models import PageSection, RegistrationField
from .services import ensure_event_builder


class BuilderTests(TestCase):
    def setUp(self):
        self.org = make_org()
        self.other = make_org("b@test.com", "Org B")
        self.event = make_event(self.org)
        self.landing = ensure_event_builder(self.event)

    def _page_data(self, **overrides):
        data = {
            "heading": "Hi",
            "subtitle": "",
            "description": "",
            "primary_color": "#112233",
            "font_family": "sans",
            "template_style": "classic",
        }
        data.update(overrides)
        return data

    def test_invalid_color_rejected(self):
        for bad in ("red", "#12", "#GGGGGG", "javascript:alert(1)"):
            form = LandingPageForm(
                self._page_data(primary_color=bad),
                instance=self.landing,
            )
            self.assertFalse(form.is_valid(), bad)
            self.assertIn("primary_color", form.errors)

    def test_invalid_font_rejected(self):
        form = LandingPageForm(
            self._page_data(font_family="Comic; evil"),
            instance=self.landing,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("font_family", form.errors)

    def test_valid_customization_accepted(self):
        form = LandingPageForm(self._page_data(), instance=self.landing)
        self.assertTrue(form.is_valid(), form.errors)

    def test_other_org_cannot_open_builder(self):
        self.client.force_login(self.other)
        section = self.landing.sections.first()
        urls = (
            reverse("builder:page", args=[self.event.id]),
            reverse("builder:form", args=[self.event.id]),
            reverse("builder:preview", args=[self.event.id]),
            reverse(
                "builder:section_edit",
                args=[self.event.id, section.id],
            ),
        )
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_move_section_up(self):
        first = self.landing.sections.first()
        second = PageSection.objects.create(
            landing_page=self.landing,
            section_type="faqs",
            title="FAQs",
            content={"entries": []},
            position=1,
        )
        self.client.force_login(self.org)
        self.client.post(
            reverse(
                "builder:section_move",
                args=[self.event.id, second.id, "up"],
            )
        )
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual((second.position, first.position), (0, 1))

    def test_hide_section(self):
        section = self.landing.sections.first()
        self.client.force_login(self.org)
        self.client.post(
            reverse(
                "builder:section_toggle",
                args=[self.event.id, section.id],
            )
        )
        section.refresh_from_db()
        self.assertFalse(section.is_visible)

    def test_add_and_edit_schedule_section(self):
        self.client.force_login(self.org)
        self.client.post(
            reverse("builder:section_add", args=[self.event.id]),
            {"section_type": "schedule"},
        )
        section = self.landing.sections.get(section_type="schedule")
        response = self.client.post(
            reverse(
                "builder:section_edit",
                args=[self.event.id, section.id],
            ),
            {
                "title": "Schedule",
                "is_visible": "on",
                "form-TOTAL_FORMS": "1",
                "form-INITIAL_FORMS": "0",
                "form-0-time": "10:00 AM",
                "form-0-title": "Opening",
                "form-0-description": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        section.refresh_from_db()
        self.assertEqual(
            section.content["entries"][0]["title"], "Opening"
        )

    def test_unknown_section_type_rejected(self):
        self.client.force_login(self.org)
        response = self.client.post(
            reverse("builder:section_add", args=[self.event.id]),
            {"section_type": "../../etc/passwd"},
        )
        self.assertEqual(response.status_code, 404)

    def test_section_content_is_escaped_on_public_page(self):
        self.event.status = Event.Status.PUBLISHED
        self.event.save()
        section = self.landing.sections.first()
        section.content = {"text": "<script>alert(1)</script>"}
        section.save()
        response = self.client.get(
            reverse(
                "registrations:event_page",
                args=[self.event.slug],
            )
        )
        self.assertNotContains(
            response, "<script>alert(1)</script>"
        )
        self.assertContains(response, "&lt;script&gt;")

    def test_modern_template_is_used_for_public_page(self):
        self.event.status = Event.Status.PUBLISHED
        self.event.save()
        self.landing.template_style = "modern"
        self.landing.save()
        response = self.client.get(
            reverse("registrations:event_page", args=[self.event.slug])
        )
        self.assertTemplateUsed(response, "public/event_page_modern.html")

    def test_section_reorder_rejects_ids_from_another_event(self):
        first = self.landing.sections.first()
        second = PageSection.objects.create(
            landing_page=self.landing,
            section_type="faqs",
            title="FAQ",
            content={"entries": []},
            position=1,
        )
        other_event = make_event(self.org, name="Other")
        other_landing = ensure_event_builder(other_event)
        foreign = other_landing.sections.first()
        self.client.force_login(self.org)
        self.client.post(
            reverse("builder:section_reorder", args=[self.event.id]),
            {"ordered_ids": f"{second.id},{foreign.id}"},
        )
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual((first.position, second.position), (0, 1))

    def test_section_reorder_saves_the_submitted_sequence(self):
        first = self.landing.sections.first()
        second = PageSection.objects.create(
            landing_page=self.landing,
            section_type="faqs",
            title="FAQ",
            content={"entries": []},
            position=1,
        )
        self.client.force_login(self.org)
        response = self.client.post(
            reverse("builder:section_reorder", args=[self.event.id]),
            {"ordered_ids": f"{second.id},{first.id}"},
        )
        self.assertEqual(response.status_code, 302)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual((second.position, first.position), (0, 1))

    def test_numeric_registration_field_limits_must_be_ordered(self):
        form = RegistrationFieldForm(
            {
                "label": "Age",
                "field_type": "number",
                "is_required": "on",
                "min_value": "20",
                "max_value": "10",
                "options_text": "",
            },
            instance=RegistrationField(event=self.event),
        )
        self.assertFalse(form.is_valid())
        self.assertIn("max_value", form.errors)

    def test_registration_text_limits_apply_to_public_form(self):
        limited = RegistrationField.objects.create(
            event=self.event,
            label="Short bio",
            field_type="text",
            is_required=True,
            min_value=3,
            max_value=5,
            position=3,
        )
        form_class = build_registration_form(self.event)
        form = form_class(
            {
                "ticket_category": "",
                f"field_{limited.id}": "ab",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn(f"field_{limited.id}", form.errors)
