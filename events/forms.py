from django import forms
from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage

from config.common import (
    BootstrapFormMixin,
    MultipleImageField,
    check_image,
    validate_phone,
)

from .models import Event, EventImage, TicketCategory

DT_FORMAT = "%Y-%m-%dT%H:%M"
MAX_GALLERY_IMAGES = 8

STEP_FIELDS = {
    1: [
        "name",
        "description",
        "category",
        "event_date",
        "start_time",
        "end_time",
        "is_online",
        "venue",
    ],
    2: [
        "organizer_name",
        "contact_email",
        "contact_phone",
        "banner",
        "logo",
        "gallery",
        "promo_video_url",
    ],
    3: [
        "max_registrations",
        "registration_start",
        "registration_end",
    ],
}


class EventForm(BootstrapFormMixin, forms.ModelForm):
    gallery = MultipleImageField(
        required=False,
        label="Extra event images",
        help_text=(
            f"Optional. Select several images at once "
            f"(max {MAX_GALLERY_IMAGES} in total)."
        ),
    )

    class Meta:
        model = Event
        fields = [
            "name",
            "description",
            "category",
            "event_date",
            "start_time",
            "end_time",
            "is_online",
            "venue",
            "organizer_name",
            "contact_email",
            "contact_phone",
            "banner",
            "logo",
            "promo_video_url",
            "max_registrations",
            "registration_start",
            "registration_end",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "event_date": forms.DateInput(attrs={"type": "date"}),
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
            "registration_start": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format=DT_FORMAT
            ),
            "registration_end": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format=DT_FORMAT
            ),
        }
        labels = {
            "is_online": "This is an online event",
            "venue": "Venue / location (or meeting link)",
            "promo_video_url": "Promotional video link (optional)",
        }

    def __init__(self, *args, only=None, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ("registration_start", "registration_end"):
            self.fields[field_name].input_formats = [DT_FORMAT]
        if only:
            for name in list(self.fields):
                if name not in only:
                    del self.fields[name]
            self.order_fields(only)

    def clean_contact_phone(self):
        return validate_phone(self.cleaned_data.get("contact_phone", ""))

    def clean_banner(self):
        return check_image(self.cleaned_data.get("banner"))

    def clean_logo(self):
        return check_image(self.cleaned_data.get("logo"))

    def clean_promo_video_url(self):
        url = self.cleaned_data.get("promo_video_url", "").strip()
        if url and not url.lower().startswith(("http://", "https://")):
            raise ValidationError(
                "Please use a link starting with http:// or https://"
            )
        return url

    def clean_max_registrations(self):
        value = self.cleaned_data["max_registrations"]
        if self.instance.pk:
            current = self.instance.registrations.count()
            if value < current:
                raise ValidationError(
                    f"{current} people have already registered, "
                    "so the limit can't be lower than that."
                )
        return value

    def clean_gallery(self):
        files = self.cleaned_data.get("gallery") or []
        existing = self.instance.images.count() if self.instance.pk else 0
        if existing + len(files) > MAX_GALLERY_IMAGES:
            raise ValidationError(
                f"An event can have at most {MAX_GALLERY_IMAGES} extra "
                f"images ({existing} already uploaded)."
            )
        return files

    def clean(self):
        cleaned = super().clean()
        if "start_time" in self.fields and "end_time" in self.fields:
            start, end = cleaned.get("start_time"), cleaned.get("end_time")
            if start and end and end <= start:
                self.add_error(
                    "end_time", "End time must be after start time."
                )
        if (
            "registration_start" in self.fields
            and "registration_end" in self.fields
        ):
            start = cleaned.get("registration_start")
            end = cleaned.get("registration_end")
            if start and end and end <= start:
                self.add_error(
                    "registration_end",
                    "Registration end must be after registration start.",
                )
        if "is_online" in self.fields and "venue" in self.fields:
            if not cleaned.get("is_online") and not cleaned.get("venue"):
                self.add_error(
                    "venue", "Venue is required for offline events."
                )
        return cleaned

    def save(self, commit=True):
        event = super().save(commit=commit)
        if commit:
            self.save_gallery(event)
        return event

    def save_gallery(self, event):
        saved = []
        try:
            for upload in self.cleaned_data.get("gallery") or []:
                image = EventImage(event=event)
                image.image.save(upload.name, upload, save=False)
                try:
                    image.save()
                except Exception:
                    image.image.delete(save=False)
                    raise
                saved.append(image)
        except Exception:
            for image in saved:
                default_storage.delete(image.image.name)
                image.delete()
            raise


class TicketCategoryForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = TicketCategory
        fields = ["name", "description", "quantity"]

    def __init__(self, *args, event=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.event = event

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        categories = TicketCategory.objects.filter(
            event=self.event, name__iexact=name
        )
        if self.instance.pk:
            categories = categories.exclude(pk=self.instance.pk)
        if categories.exists():
            raise forms.ValidationError(
                "This event already has a ticket category with that name."
            )
        return name

    def clean_quantity(self):
        value = self.cleaned_data["quantity"]
        if self.instance.pk:
            used = self.instance.registrations.count()
            if value < used:
                raise forms.ValidationError(
                    f"{used} seats are already taken, so the quantity "
                    "can't be lower than that."
                )
        return value
