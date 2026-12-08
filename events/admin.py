from django.contrib import admin

from .models import Event, TicketCategory

admin.site.register(Event)
admin.site.register(TicketCategory)
