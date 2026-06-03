from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Event, Reminder, SharedEvent, EventCategory
import re


#Event 

class EventForm(forms.ModelForm):
    REMINDER_CHOICES = [
        ("none", "No reminder"),
        ("1_day", "1 day before"),
        ("30_mins", "30 minutes before"),
        ("15_mins", "15 minutes before"),
        ("5_mins", "5 minutes before"),
        ("custom", "Custom"),
    ]

    reminder_option = forms.ChoiceField(
        choices=REMINDER_CHOICES,
        required=False,
        label="Reminder",
        widget=forms.Select(attrs={"id": "id_reminder_option"})
    )

    CUSTOM_UNIT_CHOICES = [
    ("minutes", "Minutes"),
    ("hours", "Hours"),
    ("days", "Days"),
    ("weeks", "Weeks"),
    ("months", "Months"),
    ]

    custom_reminder_value = forms.IntegerField(
        required=False,
        min_value=1,
        label="Custom reminder value"
    )

    custom_reminder_unit = forms.ChoiceField(
        choices=CUSTOM_UNIT_CHOICES,
        required=False,
        label="Custom reminder unit"
    )


    class Meta:
        model = Event
        fields = [
            "title",
            "description",
            "start_time",
            "end_time",
            "location",
            "timezone",
            "event_category",
            "is_recurring",
            "recurrence_type",
            "repeat_count",
            "repeat_until",
        ]

        labels = {
            "start_time": "Start date and time",
            "end_time": "End date and time",
            "is_recurring": "Recurring event",
            "recurrence_type": "Repeat",
            "repeat_count": "Repeat how many times",
            "repeat_until": "Repeat until",
        }
        
        widgets = {
            "start_time": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "end_time": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "repeat_until": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)

        super().__init__(*args, **kwargs)

        self.fields["start_time"].input_formats = ["%Y-%m-%dT%H:%M"]
        self.fields["end_time"].input_formats = ["%Y-%m-%dT%H:%M"]

        if user is not None:
            self.fields["event_category"].queryset = EventCategory.objects.filter(owner=user)

    def set_reminder_initial(self, reminder):
        if not reminder:
            self.initial["reminder_option"] = "none"
            return

        delta = self.instance.start_time - reminder.reminder_time
        minutes = int(delta.total_seconds() / 60)

        if minutes == 1440:
            self.initial["reminder_option"] = "1_day"
        elif minutes == 30:
            self.initial["reminder_option"] = "30_mins"
        elif minutes == 15:
            self.initial["reminder_option"] = "15_mins"
        elif minutes == 5:
            self.initial["reminder_option"] = "5_mins"
        else:
            self.initial["reminder_option"] = "custom"
            self.initial["custom_reminder_minutes"] = minutes

    def clean(self):
        cleaned_data = super().clean()
        start_time = cleaned_data.get("start_time")
        end_time = cleaned_data.get("end_time")
        reminder_option = cleaned_data.get("reminder_option")
        custom_reminder_minutes = cleaned_data.get("custom_reminder_minutes")

        if start_time and end_time and end_time <= start_time:
            raise forms.ValidationError(
                "End date and time must be later than the start date and time."
            )

        custom_value = cleaned_data.get("custom_reminder_value")
        custom_unit = cleaned_data.get("custom_reminder_unit")

        if reminder_option == "custom":
            if not custom_value or not custom_unit:
             raise forms.ValidationError(
                 "Please enter custom reminder value and unit."
        )
        
        recurrence_type = cleaned_data.get("recurrence_type")
        repeat_count = cleaned_data.get("repeat_count")
        repeat_until = cleaned_data.get("repeat_until")
    
        if recurrence_type != "none":
            if not repeat_count and not repeat_until:
                raise forms.ValidationError(
                    "Please enter either repeat count or repeat until date.")

        if repeat_count and repeat_until:
            raise forms.ValidationError(
            "Please choose either repeat count or repeat until date, not both.")

        return cleaned_data
    
# Event Category Form
    
class EventCategoryForm(forms.ModelForm):
    class Meta:
        model = EventCategory
        fields = ["name", "colour"]

        labels = {
            "name": "Category Name",
            "colour": "Category Colour",
        }

        widgets = {
            "colour": forms.TextInput(attrs={"type": "color"}),
        }

#Reminder Form

class ReminderForm(forms.ModelForm):
    class Meta:
        model = Reminder
        fields = ["event", "reminder_time", "message"]
        labels = {
            "reminder_time": "Reminder date and time",
        }
        widgets = {
            "reminder_time": forms.DateTimeInput(attrs={"type": "datetime-local"}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)

        super().__init__(*args, **kwargs)

        self.fields["reminder_time"].input_formats = ["%Y-%m-%dT%H:%M"]

        if user is not None:
            self.fields["event"].queryset = Event.objects.filter(owner=user)

    def clean(self):
        cleaned_data = super().clean()
        event = cleaned_data.get("event")
        reminder_time = cleaned_data.get("reminder_time")

        if event and reminder_time and reminder_time >= event.start_time:
            raise forms.ValidationError(
                "Reminder time must be earlier than the event start time."
            )

        return cleaned_data
    
# Shared Events

class ShareEventForm(forms.ModelForm):
    username = forms.CharField(
        max_length=150,
        label="Share with username"
    )

    class Meta:
        model = SharedEvent
        fields = ["username", "permission"]

    def clean_username(self):
        username = self.cleaned_data.get("username")

        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            raise forms.ValidationError("User does not exist.")

        return user

# Sign up form

class SignUpForm(UserCreationForm):
    first_name = forms.CharField(required=True, label="First Name")
    last_name = forms.CharField(required=True, label="Last Name")
    email = forms.EmailField(required=True, label="Email Address")

    class Meta:
        model = User
        fields = ["first_name", "last_name", "username", "email", "password1", "password2"]

    def clean_username(self):
        username = self.cleaned_data.get("username")

        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("User already exists. Please choose another username.")

        return username
    
# Password

    def clean_password1(self):
        password = self.cleaned_data.get("password1")

        if not re.search(r"[A-Z]", password):
            raise forms.ValidationError(
                "Password must contain at least 1 uppercase letter."
            )

        if not re.search(r"[a-z]", password):
            raise forms.ValidationError(
                "Password must contain at least 1 lowercase letter."
            )

        if not re.search(r"[0-9]", password):
            raise forms.ValidationError(
                "Password must contain at least 1 number."
            )

        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
            raise forms.ValidationError(
                "Password must contain at least 1 special character."
            )

        return password