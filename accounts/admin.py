from django.contrib import admin

from .models import Organization


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("org_name", "email", "is_active", "date_joined")
    search_fields = ("org_name", "email")
