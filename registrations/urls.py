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
]
