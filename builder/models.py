from django.core.validators import RegexValidator
from django.db import models

from events.models import Event

HEX_COLOR_VALIDATOR = RegexValidator(
    r"^#[0-9A-Fa-f]{6}$", "Enter a valid hex color such as #2563EB."
)

FONT_STACKS = {
    "sans": "Helvetica, Arial, sans-serif",
    "serif": "Georgia, Times, serif",
    "mono": "Courier, monospace",
    "rounded": "Trebuchet MS, Verdana, sans-serif",
}
FONT_CHOICES = [
    ("sans", "Sans-serif"),
    ("serif", "Serif"),
    ("mono", "Monospace"),
    ("rounded", "Rounded"),
]
CHOICE_TYPES = ("dropdown", "radio", "checkbox")


class LandingPage(models.Model):
    TEMPLATE_CHOICES = [("classic", "Classic"), ("modern", "Modern")]

    event = models.OneToOneField(
        Event, on_delete=models.CASCADE, related_name="landing_page"
    )
    heading = models.CharField(max_length=200, blank=True)
    subtitle = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    primary_color = models.CharField(
        max_length=7, default="#2563EB", validators=[HEX_COLOR_VALIDATOR]
    )
    font_family = models.CharField(
        max_length=20, choices=FONT_CHOICES, default="sans"
    )
    template_style = models.CharField(
        max_length=20, choices=TEMPLATE_CHOICES, default="classic"
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Landing page for {self.event.name}"

    @property
    def font_stack(self):
        return FONT_STACKS.get(self.font_family, FONT_STACKS["sans"])

    @property
    def display_heading(self):
        return self.heading or self.event.name


class PageSection(models.Model):
    class SectionType(models.TextChoices):
        ABOUT = "about", "About the Event"
        HIGHLIGHTS = "highlights", "Highlights"
        SCHEDULE = "schedule", "Event Schedule"
        SPEAKERS = "speakers", "Speakers / Guests"
        SPONSORS = "sponsors", "Sponsors"
        VENUE = "venue", "Venue Details"
        FAQS = "faqs", "FAQs"
        CONTACT = "contact", "Contact Information"

    landing_page = models.ForeignKey(
        LandingPage, on_delete=models.CASCADE, related_name="sections"
    )
    title = models.CharField(max_length=150)
    section_type = models.CharField(max_length=20, choices=SectionType.choices)
    content = models.JSONField(default=dict, blank=True)
    position = models.PositiveIntegerField(default=0)
    is_visible = models.BooleanField(default=True)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return f"{self.title} ({self.section_type})"


class RegistrationField(models.Model):
    class FieldType(models.TextChoices):
        TEXT = "text", "Short text"
        TEXTAREA = "textarea", "Long text"
        EMAIL = "email", "Email"
        PHONE = "phone", "Phone"
        NUMBER = "number", "Number"
        DROPDOWN = "dropdown", "Dropdown"
        RADIO = "radio", "Radio buttons"
        CHECKBOX = "checkbox", "Checkboxes"
        DATE = "date", "Date"
        FILE = "file", "File upload (image)"

    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="registration_fields"
    )
    label = models.CharField(max_length=100)
    field_type = models.CharField(
        max_length=20, choices=FieldType.choices, default=FieldType.TEXT
    )
    is_required = models.BooleanField(default=True)
    options = models.JSONField(default=list, blank=True)
    min_value = models.IntegerField(null=True, blank=True)
    max_value = models.IntegerField(null=True, blank=True)
    position = models.PositiveIntegerField(default=0)
    system_key = models.CharField(max_length=10, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return f"{self.label} ({self.field_type})"

    @property
    def rule_summary(self):
        low, high = self.min_value, self.max_value
        if self.field_type == "file":
            return "Image (JPG/PNG/WEBP), max 2 MB"
        if low is None and high is None:
            return ""
        if self.field_type == "number":
            if low is not None and high is not None:
                return f"{low} to {high}"
            return f"min {low}" if low is not None else f"max {high}"
        parts = []
        if low is not None:
            parts.append(f"min {low}")
        if high is not None:
            parts.append(f"max {high}")
        return ", ".join(parts) + " characters"
