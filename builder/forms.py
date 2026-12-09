from django import forms
from django.forms import formset_factory

from config.common import BootstrapFormMixin, check_image, validate_phone
from events.models import Event

from .models import CHOICE_TYPES, LandingPage, PageSection, RegistrationField


class LandingPageForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = LandingPage
        fields = [
            "heading",
            "subtitle",
            "description",
            "primary_color",
            "font_family",
            "template_style",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "primary_color": forms.TextInput(
                attrs={"type": "color", "class": "form-control-color"}
            ),
        }
        help_texts = {"description": "A short intro shown under the banner."}


class EventMediaForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Event
        fields = ["banner", "logo"]

    def clean_banner(self):
        return check_image(self.cleaned_data.get("banner"))

    def clean_logo(self):
        return check_image(self.cleaned_data.get("logo"))


class SectionMetaForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = PageSection
        fields = ["title", "is_visible"]
        labels = {"is_visible": "Show this section on the page"}


class AboutContentForm(BootstrapFormMixin, forms.Form):
    text = forms.CharField(
        label="About text",
        widget=forms.Textarea(attrs={"rows": 6}),
        max_length=5000,
    )


class VenueContentForm(BootstrapFormMixin, forms.Form):
    address = forms.CharField(
        label="Venue details",
        widget=forms.Textarea(attrs={"rows": 3}),
        max_length=1000,
    )
    map_link = forms.URLField(label="Map link (optional)", required=False)


class ContactContentForm(BootstrapFormMixin, forms.Form):
    email = forms.EmailField(required=False)
    phone = forms.CharField(required=False, max_length=20)
    note = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
        max_length=500,
    )

    def clean_phone(self):
        return validate_phone(self.cleaned_data.get("phone", ""))


class HighlightItemForm(BootstrapFormMixin, forms.Form):
    text = forms.CharField(label="Highlight", max_length=200)


class ScheduleItemForm(BootstrapFormMixin, forms.Form):
    time = forms.CharField(max_length=30, help_text="e.g. 10:00 AM")
    title = forms.CharField(max_length=150)
    description = forms.CharField(required=False, max_length=255)


class FaqItemForm(BootstrapFormMixin, forms.Form):
    question = forms.CharField(max_length=255)
    answer = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 2}), max_length=2000
    )


class SpeakerItemForm(BootstrapFormMixin, forms.Form):
    name = forms.CharField(max_length=100)
    designation = forms.CharField(required=False, max_length=150)
    image = forms.ImageField(required=False, label="Photo")
    existing_image = forms.CharField(
        required=False, widget=forms.HiddenInput
    )

    def clean_image(self):
        return check_image(self.cleaned_data.get("image"))


class SponsorItemForm(BootstrapFormMixin, forms.Form):
    name = forms.CharField(max_length=100)
    website = forms.URLField(required=False)
    image = forms.ImageField(required=False, label="Logo")
    existing_image = forms.CharField(
        required=False, widget=forms.HiddenInput
    )

    def clean_image(self):
        return check_image(self.cleaned_data.get("image"))


def make_item_formset(item_form, has_items):
    return formset_factory(
        item_form,
        extra=0 if has_items else 1,
        can_delete=True,
        max_num=30,
        validate_max=True,
    )


SECTION_CONFIG = {
    "about": {"label": "About the Event", "kind": "single", "form": AboutContentForm},
    "highlights": {"label": "Highlights", "kind": "list", "form": HighlightItemForm},
    "schedule": {"label": "Event Schedule", "kind": "list", "form": ScheduleItemForm},
    "speakers": {"label": "Speakers / Guests", "kind": "list", "form": SpeakerItemForm, "upload_dir": "speakers"},
    "sponsors": {"label": "Sponsors", "kind": "list", "form": SponsorItemForm, "upload_dir": "sponsors"},
    "venue": {"label": "Venue Details", "kind": "single", "form": VenueContentForm},
    "faqs": {"label": "FAQs", "kind": "list", "form": FaqItemForm},
    "contact": {"label": "Contact Information", "kind": "single", "form": ContactContentForm},
}


class RegistrationFieldForm(BootstrapFormMixin, forms.ModelForm):
    options_text = forms.CharField(
        label="Options",
        required=False,
        widget=forms.Textarea(attrs={"rows": 4}),
        help_text="One option per line. Only used for dropdown, radio and checkbox fields.",
    )

    class Meta:
        model = RegistrationField
        fields = [
            "label",
            "field_type",
            "is_required",
            "min_value",
            "max_value",
        ]
        labels = {
            "is_required": "Mandatory field",
            "min_value": "Minimum length / value",
            "max_value": "Maximum length / value",
        }
        help_texts = {
            "min_value": "For text fields this is the minimum character count; for numbers, the minimum value.",
            "max_value": "For text fields this is the maximum character count; for numbers, the maximum value.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["options_text"].initial = "\n".join(
                self.instance.options or []
            )
            if self.instance.system_key:
                self.fields["field_type"].disabled = True
                self.fields["is_required"].disabled = True

    def clean(self):
        cleaned = super().clean()
        field_type = cleaned.get("field_type")
        options = []
        seen = set()
        for line in (cleaned.get("options_text") or "").splitlines():
            option = line.strip()
            if not option or option.lower() in seen:
                continue
            if len(option) > 100:
                self.add_error(
                    "options_text",
                    "Each option must be 100 characters or fewer.",
                )
                break
            seen.add(option.lower())
            options.append(option)

        if field_type in CHOICE_TYPES:
            minimum = 1 if field_type == "checkbox" else 2
            if len(options) < minimum:
                self.add_error(
                    "options_text",
                    f"Add at least {minimum} option(s), one per line.",
                )
            if len(options) > 20:
                self.add_error(
                    "options_text", "A maximum of 20 options is allowed."
                )
        else:
            options = []
        cleaned["options"] = options
        field_type = cleaned.get("field_type")
        minimum = cleaned.get("min_value")
        maximum = cleaned.get("max_value")
        if field_type not in ("text", "textarea", "number"):
            if minimum is not None or maximum is not None:
                self.add_error(
                    "min_value",
                    "Length or number limits are not supported for this field type.",
                )
        elif field_type in ("text", "textarea"):
            limit = 2000 if field_type == "textarea" else 255
            if minimum is not None and minimum < 0:
                self.add_error("min_value", "Minimum length cannot be negative.")
            if minimum is not None and minimum > limit:
                self.add_error(
                    "min_value",
                    f"Minimum length cannot exceed {limit}.",
                )
            if maximum is not None and not 1 <= maximum <= limit:
                self.add_error(
                    "max_value",
                    f"Maximum length must be between 1 and {limit}.",
                )
        elif field_type == "number":
            if minimum is not None and minimum > 10**9:
                self.add_error("min_value", "Minimum value is too large.")
            if maximum is not None and maximum < -(10**9):
                self.add_error("max_value", "Maximum value is too small.")
        if minimum is not None and maximum is not None and minimum > maximum:
            self.add_error(
                "max_value", "Maximum must be greater than or equal to minimum."
            )
        return cleaned

    def save(self, commit=True):
        field = super().save(commit=False)
        field.options = self.cleaned_data["options"]
        if commit:
            field.save()
        return field
