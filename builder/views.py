from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from events.permissions import get_owned_event_or_404
from registrations.services import get_event_page_context

from . import services
from .forms import (
    SECTION_CONFIG,
    EventMediaForm,
    LandingPageForm,
    RegistrationFieldForm,
    SectionMetaForm,
    make_item_formset,
)
from .models import PageSection, RegistrationField


def _get_section(event, section_id):
    return get_object_or_404(
        PageSection, id=section_id, landing_page__event=event
    )


def _get_field(event, field_id):
    return get_object_or_404(RegistrationField, id=field_id, event=event)


@login_required
def builder_page(request, event_id):
    event = get_owned_event_or_404(request, event_id)
    landing = services.ensure_event_builder(event)
    is_post = request.method == "POST"
    data = request.POST if is_post else None
    files = request.FILES if is_post else None
    page_form = LandingPageForm(data, instance=landing, prefix="page")
    media_form = EventMediaForm(data, files, instance=event, prefix="media")

    if is_post:
        page_ok = page_form.is_valid()
        media_ok = media_form.is_valid()
        if page_ok and media_ok:
            page_form.save()
            media_form.save()
            messages.success(request, "Landing page saved.")
            return redirect("builder:page", event_id=event.id)

    rows = [
        {"obj": section, "empty": not services.section_has_content(section)}
        for section in landing.sections.all()
    ]
    return render(
        request,
        "builder/page.html",
        {
            "event": event,
            "landing": landing,
            "page_form": page_form,
            "media_form": media_form,
            "section_rows": rows,
            "section_types": [
                (key, config["label"])
                for key, config in SECTION_CONFIG.items()
            ],
        },
    )


@login_required
def preview(request, event_id):
    event = get_owned_event_or_404(request, event_id)
    context = get_event_page_context(event, is_preview=True)
    template = (
        "public/event_page_modern.html"
        if context["landing"].template_style == "modern"
        else "public/event_page.html"
    )
    return render(
        request,
        template,
        context,
    )


@login_required
@require_POST
def section_add(request, event_id):
    event = get_owned_event_or_404(request, event_id)
    landing = services.ensure_event_builder(event)
    section_type = request.POST.get("section_type")
    if section_type not in SECTION_CONFIG:
        raise Http404("Unknown section type")
    section = services.add_section(landing, section_type)
    messages.success(request, "Section added. Fill in its content below.")
    return redirect(
        "builder:section_edit",
        event_id=event.id,
        section_id=section.id,
    )


@login_required
def section_edit(request, event_id, section_id):
    event = get_owned_event_or_404(request, event_id)
    section = _get_section(event, section_id)
    config = SECTION_CONFIG[section.section_type]
    is_post = request.method == "POST"
    data = request.POST if is_post else None
    files = request.FILES if is_post else None
    meta_form = SectionMetaForm(data, instance=section)
    content_form = formset = None

    if config["kind"] == "single":
        content_form = config["form"](data, initial=section.content)
    else:
        entries = section.content.get("entries", [])
        FormSet = make_item_formset(
            config["form"], has_items=bool(entries)
        )
        formset = FormSet(
            data,
            files,
            initial=[
                {**entry, "existing_image": entry.get("image", "")}
                for entry in entries
            ],
        )

    if is_post:
        meta_ok = meta_form.is_valid()
        content_ok = (
            content_form.is_valid()
            if content_form
            else formset.is_valid()
        )
        if meta_ok and content_ok:
            section = meta_form.save(commit=False)
            section.content = services.build_section_content(
                section, config, content_form, formset
            )
            section.save()
            messages.success(request, "Section saved.")
            return redirect("builder:page", event_id=event.id)

    return render(
        request,
        "builder/section_form.html",
        {
            "event": event,
            "section": section,
            "meta_form": meta_form,
            "content_form": content_form,
            "formset": formset,
        },
    )


@login_required
@require_POST
def section_move(request, event_id, section_id, direction):
    if direction not in ("up", "down"):
        raise Http404
    event = get_owned_event_or_404(request, event_id)
    section = _get_section(event, section_id)
    services.move_item(section, section.landing_page.sections, direction)
    return redirect("builder:page", event_id=event.id)


@login_required
@require_POST
def section_reorder(request, event_id):
    event = get_owned_event_or_404(request, event_id)
    try:
        ordered_ids = [
            int(value)
            for value in request.POST.get("ordered_ids", "").split(",")
            if value
        ]
        services.reorder_items(
            event.landing_page.sections, ordered_ids
        )
    except ValueError:
        messages.error(request, "The section order was invalid. Please retry.")
    return redirect("builder:page", event_id=event.id)


@login_required
@require_POST
def section_toggle(request, event_id, section_id):
    event = get_owned_event_or_404(request, event_id)
    section = _get_section(event, section_id)
    section.is_visible = not section.is_visible
    section.save(update_fields=["is_visible"])
    return redirect("builder:page", event_id=event.id)


@login_required
def section_delete(request, event_id, section_id):
    event = get_owned_event_or_404(request, event_id)
    section = _get_section(event, section_id)
    if request.method == "POST":
        section.delete()
        messages.success(request, "Section deleted.")
        return redirect("builder:page", event_id=event.id)
    return render(
        request,
        "confirm_delete.html",
        {
            "title": "Delete section?",
            "message": f'"{section.title}" will be removed from the page.',
            "cancel_url": f"/dashboard/events/{event.id}/page/",
        },
    )


@login_required
def form_builder(request, event_id):
    event = get_owned_event_or_404(request, event_id)
    services.ensure_event_builder(event)
    existing_labels = {
        field.label.lower() for field in event.registration_fields.all()
    }
    presets = [
        (key, spec[0])
        for key, spec in services.PRESET_FIELDS.items()
        if spec[0].lower() not in existing_labels
    ]
    return render(
        request,
        "builder/form_builder.html",
        {
            "event": event,
            "fields": event.registration_fields.all(),
            "presets": presets,
            "registered_count": event.registrations.count(),
        },
    )


@login_required
def field_create(request, event_id):
    event = get_owned_event_or_404(request, event_id)
    if event.registration_fields.count() >= services.MAX_REGISTRATION_FIELDS:
        messages.error(
            request,
            f"You can have at most {services.MAX_REGISTRATION_FIELDS} fields.",
        )
        return redirect("builder:form", event_id=event.id)

    if request.method == "POST":
        form = RegistrationFieldForm(request.POST)
        if form.is_valid():
            field = form.save(commit=False)
            field.event = event
            field.position = services.next_position(event.registration_fields)
            field.save()
            messages.success(request, "Field added.")
            return redirect("builder:form", event_id=event.id)
    else:
        form = RegistrationFieldForm()
    return render(
        request,
        "form_page.html",
        {
            "title": "Add a form field",
            "submit_label": "Add field",
            "form": form,
            "cancel_url": f"/dashboard/events/{event.id}/form/",
        },
    )


@login_required
@require_POST
def field_preset(request, event_id, key):
    event = get_owned_event_or_404(request, event_id)
    spec = services.PRESET_FIELDS.get(key)
    if spec is None:
        raise Http404("Unknown preset")
    label, field_type, required, options = spec
    if event.registration_fields.filter(label__iexact=label).exists():
        messages.error(request, f'"{label}" is already in your form.')
    elif event.registration_fields.count() >= services.MAX_REGISTRATION_FIELDS:
        messages.error(request, "Maximum number of fields reached.")
    else:
        RegistrationField.objects.create(
            event=event,
            label=label,
            field_type=field_type,
            is_required=required,
            options=options,
            position=services.next_position(event.registration_fields),
        )
        messages.success(request, f'Added "{label}".')
    return redirect("builder:form", event_id=event.id)


@login_required
def field_edit(request, event_id, field_id):
    event = get_owned_event_or_404(request, event_id)
    field = _get_field(event, field_id)
    if request.method == "POST":
        form = RegistrationFieldForm(request.POST, instance=field)
        if form.is_valid():
            form.save()
            messages.success(request, "Field updated.")
            return redirect("builder:form", event_id=event.id)
    else:
        form = RegistrationFieldForm(instance=field)
    return render(
        request,
        "form_page.html",
        {
            "title": f"Edit field: {field.label}",
            "submit_label": "Save field",
            "form": form,
            "cancel_url": f"/dashboard/events/{event.id}/form/",
        },
    )


@login_required
def field_delete(request, event_id, field_id):
    event = get_owned_event_or_404(request, event_id)
    field = _get_field(event, field_id)
    if field.system_key:
        messages.error(
            request,
            "The default Name and Email fields cannot be removed.",
        )
        return redirect("builder:form", event_id=event.id)
    if request.method == "POST":
        field.delete()
        messages.success(request, "Field removed.")
        return redirect("builder:form", event_id=event.id)
    return render(
        request,
        "confirm_delete.html",
        {
            "title": "Remove this field?",
            "message": (
                f'"{field.label}" will be removed from the form. '
                "Answers already submitted stay saved with the participants."
            ),
            "cancel_url": f"/dashboard/events/{event.id}/form/",
        },
    )


@login_required
@require_POST
def field_move(request, event_id, field_id, direction):
    if direction not in ("up", "down"):
        raise Http404
    event = get_owned_event_or_404(request, event_id)
    field = _get_field(event, field_id)
    services.move_item(field, event.registration_fields, direction)
    return redirect("builder:form", event_id=event.id)


@login_required
@require_POST
def field_reorder(request, event_id):
    event = get_owned_event_or_404(request, event_id)
    try:
        ordered_ids = [
            int(value)
            for value in request.POST.get("ordered_ids", "").split(",")
            if value
        ]
        services.reorder_items(event.registration_fields, ordered_ids)
    except ValueError:
        messages.error(request, "The field order was invalid. Please retry.")
    return redirect("builder:form", event_id=event.id)
