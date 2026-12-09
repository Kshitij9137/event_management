import os
import uuid

from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Max

from .forms import SECTION_CONFIG
from .models import LandingPage, PageSection, RegistrationField

SECTION_TEMPLATES = {
    "about": "public/sections/about.html",
    "highlights": "public/sections/highlights.html",
    "schedule": "public/sections/schedule.html",
    "speakers": "public/sections/speakers.html",
    "sponsors": "public/sections/sponsors.html",
    "venue": "public/sections/venue.html",
    "faqs": "public/sections/faqs.html",
    "contact": "public/sections/contact.html",
}

PRESET_FIELDS = {
    "phone": ("Phone Number", "phone", False, []),
    "college": ("College / University", "text", False, []),
    "course": ("Course / Branch", "text", False, []),
    "year": ("Year of Study", "dropdown", False,
             ["1st Year", "2nd Year", "3rd Year", "4th Year", "Other"]),
    "company": ("Company", "text", False, []),
    "designation": ("Designation", "text", False, []),
    "age": ("Age", "number", False, []),
    "gender": ("Gender", "radio", False,
               ["Male", "Female", "Other", "Prefer not to say"]),
    "address": ("Address", "textarea", False, []),
}
MAX_REGISTRATION_FIELDS = 25


def next_position(queryset):
    last = queryset.aggregate(last=Max("position"))["last"]
    return 0 if last is None else last + 1


def ensure_event_builder(event):
    landing, created = LandingPage.objects.get_or_create(
        event=event, defaults={"heading": event.name}
    )
    if created:
        PageSection.objects.create(
            landing_page=landing,
            section_type="about",
            title="About the Event",
            content={"text": event.description},
            position=0,
        )
    if not event.registration_fields.exists():
        RegistrationField.objects.create(
            event=event,
            label="Full Name",
            field_type="text",
            is_required=True,
            position=0,
            system_key="name",
        )
        RegistrationField.objects.create(
            event=event,
            label="Email",
            field_type="email",
            is_required=True,
            position=1,
            system_key="email",
        )
    return landing


def move_item(item, siblings, direction):
    items = list(siblings.order_by("position", "id"))
    index = next(i for i, obj in enumerate(items) if obj.pk == item.pk)
    target = index - 1 if direction == "up" else index + 1
    if 0 <= target < len(items):
        items[index], items[target] = items[target], items[index]
    with transaction.atomic():
        for position, obj in enumerate(items):
            if obj.position != position:
                obj.position = position
                obj.save(update_fields=["position"])


def reorder_items(siblings, ordered_ids):
    items = list(siblings.order_by("position", "id"))
    current_ids = [item.pk for item in items]
    if (
        len(ordered_ids) != len(current_ids)
        or len(set(ordered_ids)) != len(ordered_ids)
        or set(ordered_ids) != set(current_ids)
    ):
        raise ValueError("The submitted order does not match these items.")
    by_id = {item.pk: item for item in items}
    with transaction.atomic():
        for position, item_id in enumerate(ordered_ids):
            item = by_id[item_id]
            if item.position != position:
                item.position = position
                item.save(update_fields=["position"])


def add_section(landing, section_type):
    config = SECTION_CONFIG[section_type]
    content = {} if config["kind"] == "single" else {"entries": []}
    return PageSection.objects.create(
        landing_page=landing,
        section_type=section_type,
        title=config["label"],
        content=content,
        position=next_position(landing.sections),
    )


def save_section_image(upload, subdir):
    ext = os.path.splitext(upload.name)[1].lower()
    return default_storage.save(
        f"sections/{subdir}/{uuid.uuid4().hex}{ext}", upload
    )


def build_section_content(section, config, content_form=None, formset=None):
    if config["kind"] == "single":
        return dict(content_form.cleaned_data)

    old_images = {
        entry.get("image")
        for entry in section.content.get("entries", [])
        if entry.get("image")
    }
    has_image = "upload_dir" in config
    entries = []
    for form in formset:
        data = form.cleaned_data
        if not data or data.get("DELETE"):
            continue
        entry = {
            key: value
            for key, value in data.items()
            if key not in ("DELETE", "ORDER", "image", "existing_image")
        }
        if has_image:
            upload = data.get("image")
            if upload:
                entry["image"] = save_section_image(
                    upload, config["upload_dir"]
                )
            else:
                existing = data.get("existing_image", "")
                entry["image"] = existing if existing in old_images else ""
        entries.append(entry)
    return {"entries": entries}


def section_has_content(section):
    content = section.content or {}
    if SECTION_CONFIG[section.section_type]["kind"] == "list":
        return bool(content.get("entries"))
    return any(content.values())


def get_renderable_sections(landing):
    result = []
    for section in landing.sections.filter(is_visible=True).order_by(
        "position", "id"
    ):
        if section_has_content(section):
            result.append(
                {
                    "section": section,
                    "template": SECTION_TEMPLATES[section.section_type],
                }
            )
    return result
