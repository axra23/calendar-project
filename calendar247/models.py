
from django.conf import settings
from django.db import models

class EventCategory(models.Model):
    name = models.CharField(max_length=50)
    colour = models.CharField(max_length=20, default="#d6b8de")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="event_categories"
    )

    def __str__(self):
        return self.name

class Event(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    location = models.CharField(max_length=255, blank=True)

    TIMEZONE_CHOICES = [
        ("UTC", "UTC"),
        ("Europe/London", "London (GMT/BST)"),
        ("America/New_York", "New York"),
        ("Asia/Dubai", "Dubai"),
        ("Asia/Tokyo", "Tokyo"),
    ]
    
    timezone = models.CharField(
        max_length=100,
        choices=TIMEZONE_CHOICES,
        default= "UTC"
    )

    event_category = models.ForeignKey(
    EventCategory,
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name="events"
        )
    
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="events"
    )


    is_recurring = models.BooleanField(default=False)
    
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start_time"]

    def __str__(self) -> str:
        return f"{self.title} - {self.start_time.strftime('%d/%m/%Y %H:%M')} to {self.end_time.strftime('%H:%M')}"

    recurrence_type = models.CharField(
    max_length=20,
    choices=[
        ("none", "No recurrence"),
        ("daily", "Daily"),
        ("weekly", "Weekly"),
        ("monthly", "Monthly"),
        ("yearly", "Yearly"),
    ],
    default="none"
    )
    
    series_id = models.CharField(max_length=100, blank=True, null=True)

    repeat_count = models.PositiveIntegerField(
    null=True,
    blank=True,
    help_text="Number of times the event should repeat"
    )

    repeat_until = models.DateField(
    null=True,
    blank=True,
    help_text="Date until which the event should repeat"
    )


class Reminder(models.Model):
    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="reminders"
    )
    reminder_time = models.DateTimeField()
    message = models.CharField(max_length=255)

    def __str__(self) -> str:
        return f"Reminder for {self.event.title}"


class SharedEvent(models.Model):
    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="shared_entries"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="shared_events"
    )
    permission = models.CharField(
        max_length=20,
        choices=[
            ("view", "View"),
            ("edit", "Edit"),
        ],
        default="view"
    )

    class Meta:
        unique_together = ("event", "user")

    def __str__(self) -> str:
        return f"{self.user} - {self.event.title} ({self.permission})"
    