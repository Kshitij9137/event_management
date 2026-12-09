from django import forms

from config.common import BootstrapFormMixin, check_image, validate_phone
from events.models import TicketCategory


class TicketChoiceField(forms.ModelChoiceField):
    def __init__(self, *args, remaining=None, **kwargs):
        self.remaining = remaining or {}
        super().__init__(*args, **kwargs)

    def label_from_instance(self, obj):
        left = self.remaining.get(obj.pk)
        if left is None:
            return obj.name
        return (
            f"{obj.name} - {left} left"
            if left > 0
            else f"{obj.name} - Sold out"
        )


class RegistrationImageField(forms.ImageField):
    def clean(self, value, initial=None):
        return check_image(super().clean(value, initial))


def _make_field(registration_field):
    kwargs = {
        "label": registration_field.label,
        "required": registration_field.is_required,
    }
    options = [
        (option, option) for option in (registration_field.options or [])
    ]
    field_type = registration_field.field_type

    if field_type == "text":
        return forms.CharField(
            min_length=registration_field.min_value,
            max_length=registration_field.max_value or 255,
            **kwargs,
        )
    if field_type == "textarea":
        return forms.CharField(
            min_length=registration_field.min_value,
            max_length=registration_field.max_value or 2000,
            widget=forms.Textarea(attrs={"rows": 3}),
            **kwargs,
        )
    if field_type == "email":
        return forms.EmailField(max_length=254, **kwargs)
    if field_type == "phone":
        return forms.CharField(
            max_length=20, validators=[validate_phone], **kwargs
        )
    if field_type == "number":
        return forms.IntegerField(
            min_value=(
                registration_field.min_value
                if registration_field.min_value is not None
                else -10**9
            ),
            max_value=(
                registration_field.max_value
                if registration_field.max_value is not None
                else 10**9
            ),
            **kwargs,
        )
    if field_type == "dropdown":
        return forms.ChoiceField(
            choices=[("", "-- Select --")] + options, **kwargs
        )
    if field_type == "radio":
        return forms.ChoiceField(
            choices=options, widget=forms.RadioSelect, **kwargs
        )
    if field_type == "checkbox":
        return forms.MultipleChoiceField(
            choices=options,
            widget=forms.CheckboxSelectMultiple,
            **kwargs,
        )
    if field_type == "date":
        return forms.DateField(
            widget=forms.DateInput(attrs={"type": "date"}), **kwargs
        )
    if field_type == "file":
        return RegistrationImageField(**kwargs)
    return forms.CharField(max_length=255, **kwargs)


def build_registration_form(event, remaining=None):
    fields = {
        "ticket_category": TicketChoiceField(
            queryset=event.ticket_categories.all(),
            widget=forms.RadioSelect,
            empty_label=None,
            label="Choose your ticket",
            remaining=remaining,
        )
    }
    registration_fields = list(
        event.registration_fields.order_by("position", "id")
    )
    for registration_field in registration_fields:
        fields[f"field_{registration_field.id}"] = _make_field(
            registration_field
        )

    form_class = type(
        "RegistrationForm",
        (BootstrapFormMixin, forms.Form),
        fields,
    )
    form_class.registration_fields = registration_fields
    return form_class


class ParticipantFilterForm(BootstrapFormMixin, forms.Form):
    q = forms.CharField(
        required=False,
        max_length=100,
        label="Search",
        widget=forms.TextInput(
            attrs={"placeholder": "Name, email, phone or ID"}
        ),
    )
    ticket = forms.ModelChoiceField(
        queryset=TicketCategory.objects.none(),
        required=False,
        empty_label="All tickets",
        label="Ticket",
    )
    date_from = forms.DateField(
        required=False,
        label="From",
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    date_to = forms.DateField(
        required=False,
        label="To",
        widget=forms.DateInput(attrs={"type": "date"}),
    )

    def __init__(self, *args, event, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["ticket"].queryset = event.ticket_categories.all()

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get("date_from")
        end = cleaned.get("date_to")
        if start and end and start > end:
            self.add_error(
                "date_to",
                "'To' date must be on or after the 'From' date.",
            )
        return cleaned
