from django.urls import path

from . import views

app_name = "builder"

urlpatterns = [
    path("events/<int:event_id>/page/", views.builder_page, name="page"),
    path("events/<int:event_id>/preview/", views.preview, name="preview"),
    path("events/<int:event_id>/page/sections/add/", views.section_add, name="section_add"),
    path("events/<int:event_id>/page/sections/<int:section_id>/edit/", views.section_edit, name="section_edit"),
    path("events/<int:event_id>/page/sections/<int:section_id>/delete/", views.section_delete, name="section_delete"),
    path("events/<int:event_id>/page/sections/<int:section_id>/toggle/", views.section_toggle, name="section_toggle"),
    path("events/<int:event_id>/page/sections/<int:section_id>/move/<str:direction>/", views.section_move, name="section_move"),
    path("events/<int:event_id>/page/sections/reorder/", views.section_reorder, name="section_reorder"),
    path("events/<int:event_id>/form/", views.form_builder, name="form"),
    path("events/<int:event_id>/form/fields/new/", views.field_create, name="field_create"),
    path("events/<int:event_id>/form/fields/preset/<slug:key>/", views.field_preset, name="field_preset"),
    path("events/<int:event_id>/form/fields/<int:field_id>/edit/", views.field_edit, name="field_edit"),
    path("events/<int:event_id>/form/fields/<int:field_id>/delete/", views.field_delete, name="field_delete"),
    path("events/<int:event_id>/form/fields/<int:field_id>/move/<str:direction>/", views.field_move, name="field_move"),
    path("events/<int:event_id>/form/fields/reorder/", views.field_reorder, name="field_reorder"),
]
