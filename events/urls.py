from django.urls import path

from . import views

app_name = "events"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("events/", views.event_list, name="list"),
    path("events/new/", views.event_create, name="create"),
    path(
        "events/new/<int:event_id>/step/<int:step>/",
        views.event_create_step,
        name="create_step",
    ),
    path(
        "events/<int:event_id>/images/<int:image_id>/delete/",
        views.event_image_delete,
        name="image_delete",
    ),
    path("events/<int:event_id>/", views.event_detail, name="detail"),
    path("events/<int:event_id>/edit/", views.event_edit, name="edit"),
    path("events/<int:event_id>/delete/", views.event_delete, name="delete"),
    path(
        "events/<int:event_id>/action/<slug:action>/",
        views.event_action,
        name="action",
    ),
    path(
        "events/<int:event_id>/tickets/new/",
        views.ticket_create,
        name="ticket_create",
    ),
    path(
        "events/<int:event_id>/tickets/<int:ticket_id>/edit/",
        views.ticket_edit,
        name="ticket_edit",
    ),
    path(
        "events/<int:event_id>/tickets/<int:ticket_id>/delete/",
        views.ticket_delete,
        name="ticket_delete",
    ),
]
