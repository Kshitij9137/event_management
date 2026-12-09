from django import forms

from builder.models import RegistrationField
from config.common import BootstrapFormMixin, validate_phone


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
        return forms.CharField(max_length=255, **kwargs)
    if field_type == "textarea":
        return forms.CharField(
            max_length=2000,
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
            min_value=-10**9, max_value=10**9, **kwargs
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
