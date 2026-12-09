from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class Event(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        CANCELLED = "cancelled", "Cancelled"

    CATEGORY_CHOICES = [
        ("conference", "Conference"),
        ("workshop", "Workshop"),
        ("seminar", "Seminar"),
        ("hackathon", "Hackathon"),
        ("meetup", "Meetup"),
        ("webinar", "Webinar"),
        ("cultural", "Cultural"),
        ("sports", "Sports"),
        ("other", "Other"),
    ]

    organization = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="events"
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    description = models.TextField()
    category = models.CharField(
        max_length=30, choices=CATEGORY_CHOICES, default="other"
    )
    event_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    venue = models.CharField(max_length=255, blank=True)
    is_online = models.BooleanField(default=False)
    organizer_name = models.CharField(max_length=150)
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=20, blank=True)
    banner = models.ImageField(upload_to="events/banners/", blank=True, null=True)
    logo = models.ImageField(upload_to="events/logos/", blank=True, null=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT
    )
    registrations_closed = models.BooleanField(default=False)
    promo_video_url = models.URLField(blank=True)
    is_taken_down = models.BooleanField(default=False)
    takedown_reason = models.CharField(max_length=255, blank=True)
    registration_start = models.DateTimeField(null=True, blank=True)
    registration_end = models.DateTimeField(null=True, blank=True)
    max_registrations = models.PositiveIntegerField(
        default=100, validators=[MinValueValidator(1)]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-event_date"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = self._generate_unique_slug()
        super().save(*args, **kwargs)

    def _generate_unique_slug(self):
        base = slugify(self.name)[:200] or "event"
        slug = base
        suffix = 2
        while Event.objects.filter(slug=slug).exists():
            slug = f"{base}-{suffix}"
            suffix += 1
        return slug

    @property
    def is_past(self):
        return self.event_date < timezone.localdate()

    @property
    def is_active(self):
        return (
            self.status == self.Status.PUBLISHED
            and not self.is_past
            and not self.is_taken_down
        )


class EventImage(models.Model):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(upload_to="events/gallery/")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class TicketCategory(models.Model):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="ticket_categories"
    )
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=255, blank=True)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        verbose_name_plural = "ticket categories"
        constraints = [
            models.UniqueConstraint(
                fields=["event", "name"], name="unique_ticket_name_per_event"
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.event.name})"
