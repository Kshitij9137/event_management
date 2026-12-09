from django.urls import path

from . import views

app_name = "siteadmin"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("events/<int:event_id>/<str:action>/", views.event_action, name="event_action"),
]
