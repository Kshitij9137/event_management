from django.contrib import admin

from .models import Registration


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = (
        "registration_id",
        "participant_name",
        "participant_email",
        "event",
        "ticket_category",
    )
    search_fields = ("participant_name", "participant_email", "registration_id")
