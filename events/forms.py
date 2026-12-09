from django import forms

from config.common import BootstrapFormMixin, check_image, validate_phone

from .models import Event, TicketCategory

DT_FORMAT = "%Y-%m-%dT%H:%M"


class EventForm(BootstrapFormMixin, forms.ModelForm):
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
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ("registration_start", "registration_end"):
            self.fields[field_name].input_formats = [DT_FORMAT]

    def clean_contact_phone(self):
        return validate_phone(self.cleaned_data.get("contact_phone", ""))

    def clean_banner(self):
        return check_image(self.cleaned_data.get("banner"))

    def clean_logo(self):
        return check_image(self.cleaned_data.get("logo"))

    def clean_max_registrations(self):
        value = self.cleaned_data["max_registrations"]
        if self.instance.pk:
            current = self.instance.registrations.count()
            if value < current:
                raise forms.ValidationError(
                    f"{current} people have already registered, so the limit can't be lower than that."
                )
        return value

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get("start_time")
        end = cleaned.get("end_time")
        if start and end and end <= start:
            self.add_error("end_time", "End time must be after start time.")

        registration_start = cleaned.get("registration_start")
        registration_end = cleaned.get("registration_end")
        if (
            registration_start
            and registration_end
            and registration_end <= registration_start
        ):
            self.add_error(
                "registration_end",
                "Registration end must be after registration start.",
            )

        if not cleaned.get("is_online") and not cleaned.get("venue"):
            self.add_error("venue", "Venue is required for offline events.")
        return cleaned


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
                    f"{used} seats are already taken, so the quantity can't be lower than that."
                )
        return value
