from django.urls import path

from . import views

app_name = "registrations"

urlpatterns = [
    path("event/<slug:slug>/", views.event_page, name="event_page"),
    path(
        "ticket/<str:registration_id>/<str:token>/",
        views.ticket_pdf,
        name="ticket_pdf",
    ),
    path(
        "ticket/<str:registration_id>/<str:token>/verify/",
        views.ticket_verification,
        name="ticket_verification",
    ),
    path(
        "event/<slug:slug>/registered/<str:registration_id>/",
        views.confirmation,
        name="confirmation",
    ),
    path(
        "dashboard/events/<int:event_id>/participants/",
        views.participant_list,
        name="participants",
    ),
    path(
        "dashboard/events/<int:event_id>/participants/export/",
        views.participant_export,
        name="participants_export",
    ),
    path(
        "dashboard/events/<int:event_id>/participants/<int:pk>/",
        views.participant_detail,
        name="participant_detail",
    ),
    path(
        "dashboard/events/<int:event_id>/participants/<int:pk>/files/<int:field_id>/",
        views.participant_file,
        name="participant_file",
    ),
]
