from django.urls import path

from . import views

app_name = "registrations"

urlpatterns = [
    path("event/<slug:slug>/", views.event_page, name="event_page"),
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
]
