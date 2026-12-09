import os
import re

from django import forms
from django.core.exceptions import ValidationError

MAX_IMAGE_MB = 2
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
PHONE_RE = re.compile(r"^\+?[0-9][0-9\s\-]{6,18}$")


def validate_phone(value):
    if value and not PHONE_RE.match(value):
        raise ValidationError(
            "Enter a valid phone number (digits, spaces, dashes, optional leading +)."
        )
    return value


def check_image(upload):
    if not upload or not hasattr(upload, "content_type"):
        return upload
    extension = os.path.splitext(upload.name)[1].lower()
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError("Only JPG, PNG or WEBP images are allowed.")
    if upload.size > MAX_IMAGE_MB * 1024 * 1024:
        raise ValidationError(f"Image must be smaller than {MAX_IMAGE_MB} MB.")
    return upload


class BootstrapFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.HiddenInput):
                continue
            if isinstance(widget, (forms.CheckboxInput, forms.RadioSelect,
                                   forms.CheckboxSelectMultiple)):
                css_class = "form-check-input"
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                css_class = "form-select"
            else:
                css_class = "form-control"
            widget.attrs["class"] = (
                f"{widget.attrs.get('class', '')} {css_class}".strip()
            )


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    widget = MultipleFileInput

    def __init__(self, *args, **kwargs):
        kwargs.setdefault(
            "widget", MultipleFileInput(attrs={"multiple": True})
        )
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        if not data:
            return []
        uploads = data if isinstance(data, (list, tuple)) else [data]
        return [
            check_image(super(MultipleImageField, self).clean(upload, initial))
            for upload in uploads
        ]


def validate_upload_image(upload):
    check_image(upload)
