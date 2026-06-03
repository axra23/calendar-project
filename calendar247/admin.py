from django.contrib import admin
from .models import Event, Reminder, SharedEvent


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "start_time", "end_time", "is_recurring")
    search_fields = ("title", "description", "location")
    list_filter = ("is_recurring", "timezone")


@admin.register(Reminder)
class ReminderAdmin(admin.ModelAdmin):
    list_display = ("event", "reminder_time", "message")


@admin.register(SharedEvent)
class SharedEventAdmin(admin.ModelAdmin):
    list_display = ("event", "user", "permission")
    