import calendar
from datetime import date, timedelta, timezone as dt_timezone
from dateutil.relativedelta import relativedelta
from django.shortcuts import render, redirect, get_object_or_404
from .models import Event, Reminder, SharedEvent, EventCategory
from .forms import EventForm, ReminderForm, ShareEventForm, SignUpForm,  EventCategoryForm
import uuid
from zoneinfo import ZoneInfo
from django.utils import timezone
from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import login_required 
from django.db.models import Q 
from django.contrib import messages
from django.contrib.auth import logout
import json
from django.http import JsonResponse
from django.http import HttpResponse



# Sign Up 

def signup(request):
    if request.method == "POST":
        form = SignUpForm(request.POST)

        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("event_list")
    else:
        form = SignUpForm()

    return render(request, "signup.html", {"form": form})

# Login

def login_view(request):

    if request.user.is_authenticated:
        return redirect("event_list")

    if request.method == "POST":

        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:

            login(request, user)
            return redirect("event_list")

        else:

            messages.error(
                request,
                "Account does not exist or password is incorrect."
            )

    return render(request, "login.html")


# convert timezone 

def convert_event_times_to_utc(event):
    event_timezone = ZoneInfo(event.timezone)

    event.start_time = event.start_time.replace(
        tzinfo=event_timezone
    ).astimezone(dt_timezone.utc)

    event.end_time = event.end_time.replace(
        tzinfo=event_timezone
    ).astimezone(dt_timezone.utc)

    return event


#  Recurring events

def create_recurring_events(event, form, reminder_time=None, reminder_message=""):
    if event.recurrence_type == "none":
        return

    event.is_recurring = True
    event.save()

    repeat_count = form.cleaned_data.get("repeat_count")
    repeat_until = form.cleaned_data.get("repeat_until")

    if repeat_count:
        repeat_count = int(repeat_count)

    occurrence_number = 1
    max_occurrences = 50

    while occurrence_number <= max_occurrences:
        if repeat_count and occurrence_number > repeat_count:
            break

        if event.recurrence_type == "daily":
            recurrence_delta = relativedelta(days=occurrence_number)
        elif event.recurrence_type == "weekly":
            recurrence_delta = relativedelta(weeks=occurrence_number)
        elif event.recurrence_type == "monthly":
            recurrence_delta = relativedelta(months=occurrence_number)
        elif event.recurrence_type == "yearly":
            recurrence_delta = relativedelta(years=occurrence_number)
        else:
            break

        new_start_time = event.start_time + recurrence_delta
        new_end_time = event.end_time + recurrence_delta

        if repeat_until and new_start_time.date() > repeat_until:
            break

        new_event = Event.objects.create(
            title=event.title,
            description=event.description,
            start_time=new_start_time,
            end_time=new_end_time,
            location=event.location,
            timezone=event.timezone,
            event_category=event.event_category,
            owner=event.owner,
            is_recurring=True,
            recurrence_type=event.recurrence_type,
            repeat_count=event.repeat_count,
            repeat_until=event.repeat_until,
            series_id=event.series_id,
        )

        if reminder_time:
            reminder_offset = event.start_time - reminder_time
            new_reminder_time = new_event.start_time - reminder_offset

            Reminder.objects.create(
                event=new_event,
                reminder_time=new_reminder_time,
                message=reminder_message
            )

        occurrence_number += 1

# Events 

@login_required

def event_list(request):
    display_timezone = request.GET.get("display_timezone", "Europe/London")
    display_tz = ZoneInfo(display_timezone)

    calendar_view = request.GET.get("view", "month")

    today = date.today()
    year = int(request.GET.get("year") or today.year)
    month = int(request.GET.get("month") or today.month)

    month_choices = [
    (1, "January"), (2, "February"), (3, "March"),
    (4, "April"), (5, "May"), (6, "June"),
    (7, "July"), (8, "August"), (9, "September"),
    (10, "October"), (11, "November"), (12, "December"),
    ]

    year_choices = range(today.year - 50, today.year + 51)

    selected_date = request.GET.get("selected_date")
    if selected_date:
        selected_date = date.fromisoformat(selected_date)
    else:
        selected_date = today

    events = Event.objects.filter(
        Q(owner=request.user) | Q(shared_entries__user=request.user)
    ).distinct().order_by("start_time")

    selected_category = request.GET.get("category")

    if selected_category:
        events = events.filter(event_category__name__iexact=selected_category)
    
    search_query = request.GET.get("search", "").strip()
    search_results = []

    if search_query:
        search_events = Event.objects.filter(
            Q(owner=request.user) |
            Q(shared_entries__user=request.user)
        ).filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(location__icontains=search_query)
        ).distinct().order_by("start_time")

        for event in search_events:
            converted_start = event.start_time.astimezone(display_tz)
            converted_end = event.end_time.astimezone(display_tz)

            shared_entry = event.shared_entries.filter(user=request.user).first()

            can_edit = event.owner == request.user or (
                shared_entry and shared_entry.permission == "edit"
            )

            search_results.append({
                "id": event.id,
                "title": event.title,
                "start_time": converted_start.strftime("%H:%M"),
                "end_time": converted_end.strftime("%H:%M"),
                "timezone": event.timezone,
                "category": event.event_category.name if event.event_category else "",
                "category_colour": event.event_category.colour if event.event_category else "#d6b8de",
                "description": event.description,
                "location": event.location,
                "recurrence_type": event.recurrence_type,
                "is_owner": event.owner == request.user,
                "owner_username": event.owner.username,
                "can_edit": can_edit,
                "event_date": converted_start.date(),
            })

            if search_results:
                first_result_date = search_results[0]["event_date"]
                year = first_result_date.year
                month = first_result_date.month
                selected_date = first_result_date
                
        

    calendar_weeks = calendar.Calendar(firstweekday=0).monthdatescalendar(year, month)

    mini_calendar = calendar.Calendar(firstweekday=0).monthdatescalendar(
    year,
    month
    )

    selected_week = []
    
    year_months = [
    (1, "January"),
    (2, "February"),
    (3, "March"),
    (4, "April"),
    (5, "May"),
    (6, "June"),
    (7, "July"),
    (8, "August"),
    (9, "September"),
    (10, "October"),
    (11, "November"),
    (12, "December"),
]

    for week in calendar_weeks:
        if selected_date in week:
            selected_week = week
            break

    event_days = {}

    for event in events:
        converted_start = event.start_time.astimezone(display_tz)
        converted_end = event.end_time.astimezone(display_tz)
        event_date = converted_start.date()

        if event_date not in event_days:
            event_days[event_date] = []

        shared_entry = event.shared_entries.filter(user=request.user).first()

        can_edit = event.owner == request.user or (
            shared_entry and shared_entry.permission == "edit"
        )

        event_days[event_date].append({
            "id": event.id,
            "title": event.title,
            "start_time": converted_start.strftime("%H:%M"),
            "end_time": event.end_time.astimezone(display_tz).strftime("%H:%M"),
            "timezone": event.timezone,
            "category": event.event_category.name if event.event_category else "",
            "category_colour": event.event_category.colour if event.event_category else "#d6b8de",
            "description": event.description,
            "recurrence_type": event.recurrence_type,
            "is_owner": event.owner == request.user,
            "owner_username": event.owner.username,
            "can_edit": can_edit,
            "start_hour": converted_start.hour,
            "top_position": 55 + (converted_start.hour * 42) + int((converted_start.minute / 60) * 42),
            "overlap_index": 0,
            "overlap_count": 1,

            "height": max(
                        52,
                        int(
                            (
                                (converted_end - converted_start).total_seconds()
                                / 3600
                            ) * 42
                        )
                    ),

        })

    for event_date, events_on_day in event_days.items():

        for current_event in events_on_day:

            overlapping_events = []

            for other_event in events_on_day:

                if (
                    current_event["start_time"] < other_event["end_time"]
                    and current_event["end_time"] > other_event["start_time"]
                ):
                    overlapping_events.append(other_event)

            current_event["overlap_count"] = len(overlapping_events)

            for index, overlap_event in enumerate(overlapping_events):

                if overlap_event["id"] == current_event["id"]:

                    current_event["overlap_index"] = index
                    break

    selected_events = event_days.get(selected_date, [])
    day_events = event_days.get(selected_date, [])

    previous_day = selected_date - timedelta(days=1)
    next_day = selected_date + timedelta(days=1)

    previous_week = selected_date - timedelta(days=7)
    next_week = selected_date + timedelta(days=7)

    timezone_choices = [
        ("UTC", "UTC"),
        ("Europe/London", "London"),
        ("America/New_York", "New York"),
        ("Asia/Dubai", "Dubai"),
        ("Asia/Tokyo", "Tokyo"),
    ]

    previous_month = month - 1
    previous_year = year
    if previous_month == 0:
        previous_month = 12
        previous_year -= 1

    next_month = month + 1
    next_year = year
    if next_month == 13:
        next_month = 1
        next_year += 1
    
    previous_calendar_year = year - 1
    next_calendar_year = year + 1

    due_soon_count = Reminder.objects.filter(
        event__owner=request.user,
        reminder_time__gte=timezone.now(),
        reminder_time__lte=timezone.now() + timedelta(hours=1)
    ).count()

    previous_month_number = month - 1
    previous_month_year = year

    if previous_month_number == 0:
        previous_month_number = 12
        previous_month_year -= 1

    next_month_number = month + 1
    next_month_year = year

    if next_month_number == 13:
        next_month_number = 1
        next_month_year += 1

    return render(request, "event_list.html", {
        "calendar_weeks": calendar_weeks,
        "event_days": event_days,
        "selected_date": selected_date,
        "selected_events": selected_events,
        "month_name": calendar.month_name[month],
        "year": year,
        "month": month,
        "previous_month": previous_month,
        "previous_year": previous_year,
        "next_month": next_month,
        "next_year": next_year,
        "timezone_choices": timezone_choices,
        "display_timezone": display_timezone,
        "month_choices": month_choices,
        "year_choices": year_choices,
        "selected_category": selected_category,
        "today": today,
        "calendar_view": calendar_view,
        "selected_week": selected_week,
        "hours": range(0, 24),
        "year_months": year_months,
        "search_query": search_query,
        "search_results": search_results,
        "day_events": day_events,
        "previous_day": previous_day,
        "next_day": next_day,
        "previous_week": previous_week,
        "next_week": next_week,
        "previous_calendar_year": previous_calendar_year,
        "next_calendar_year": next_calendar_year,
        "due_soon_count": due_soon_count,
        "mini_calendar": mini_calendar,
        "previous_month_number": previous_month_number,
        "previous_month_year": previous_month_year,
        "next_month_number": next_month_number,
        "next_month_year": next_month_year,
    })


# Create events 

def create_event(request):
    if request.method == "POST":
        form = EventForm(request.POST, user=request.user)

        if form.is_valid():
            event = form.save(commit=False)
            event.series_id = str(uuid.uuid4())
            event.owner = request.user
            event = convert_event_times_to_utc(event)

            if not event.event_category:
                default_category, created = EventCategory.objects.get_or_create(
                    owner=request.user,
                    name="Personal",
                    defaults={"colour": "#b57edc"}
                )

                event.event_category = default_category

            event.save()

            reminder_option = form.cleaned_data.get("reminder_option")
            custom_value = form.cleaned_data.get("custom_reminder_value")
            custom_unit = form.cleaned_data.get("custom_reminder_unit")

            reminder_time = None
            reminder_message = ""

            if reminder_option == "1_day":
                reminder_time = event.start_time - timedelta(days=1)
                reminder_message = "Reminder: 1 day before event"
            elif reminder_option == "30_mins":
                reminder_time = event.start_time - timedelta(minutes=30)
                reminder_message = "Reminder: 30 minutes before event"
            elif reminder_option == "15_mins":
                reminder_time = event.start_time - timedelta(minutes=15)
                reminder_message = "Reminder: 15 minutes before event"
            elif reminder_option == "5_mins":
                reminder_time = event.start_time - timedelta(minutes=5)
                reminder_message = "Reminder: 5 minutes before event"
            elif reminder_option == "custom" and custom_value:
                if custom_unit == "minutes":
                    reminder_delta = timedelta(minutes=custom_value)
                elif custom_unit == "hours":
                    reminder_delta = timedelta(hours=custom_value)
                elif custom_unit == "days":
                    reminder_delta = timedelta(days=custom_value)
                elif custom_unit == "weeks":
                    reminder_delta = timedelta(weeks=custom_value)
                elif custom_unit == "months":
                    reminder_delta = timedelta(days=30 * custom_value)

                reminder_time = event.start_time - reminder_delta
                reminder_message = f"Reminder: {custom_value} {custom_unit} before event"

            if reminder_time:
                Reminder.objects.create(
                    event=event,
                    reminder_time=reminder_time,
                    message=reminder_message
                )

            create_recurring_events(event, form, reminder_time, reminder_message)

            return redirect("event_list")

    else:
       
        selected_date = request.GET.get("selected_date")

        initial_data = {}

        if selected_date:
            initial_data["start_time"] = f"{selected_date}T09:00"
            initial_data["end_time"] = f"{selected_date}T10:00"

        form = EventForm(user=request.user, initial=initial_data)

    return render(request, "create_event.html", {"form": form})

# Event Create Category Form 

@login_required
def create_category(request):
    if request.method == "POST":
        form = EventCategoryForm(request.POST)

        if form.is_valid():
            category = form.save(commit=False)
            category.owner = request.user
            category.save()
            return redirect("create_event")
    else:
        form = EventCategoryForm()

    return render(request, "create_category.html", {"form": form})

# Edit Events 

@login_required
def edit_event(request, event_id):
    event = get_object_or_404(Event, id=event_id)

    shared_entry = event.shared_entries.filter(user=request.user).first()

    can_edit = event.owner == request.user or (
        shared_entry and shared_entry.permission == "edit"
    )

    if not can_edit:
        return redirect("event_list")

    original_series_id = event.series_id
    was_recurring = event.is_recurring or event.recurrence_type != "none"
    reminder = event.reminders.first()

    if request.method == "POST":
        form = EventForm(request.POST, instance=event, user=request.user)

        if form.is_valid():
            update_scope = request.POST.get("update_scope", "single")

            event = form.save(commit=False)

            event.owner = event.owner
            event.is_recurring = event.recurrence_type != "none"

            if not event.series_id:
                event.series_id = original_series_id or str(uuid.uuid4())

            if update_scope == "series" and original_series_id:
                event.series_id = original_series_id

            elif update_scope == "single" and was_recurring:
                event.series_id = str(uuid.uuid4())

            event = convert_event_times_to_utc(event)
            event.save()

            event.reminders.all().delete()

            reminder_option = form.cleaned_data.get("reminder_option")
            custom_value = form.cleaned_data.get("custom_reminder_value")
            custom_unit = form.cleaned_data.get("custom_reminder_unit")

            reminder_time = None
            reminder_message = ""

            if reminder_option == "1_day":
                reminder_time = event.start_time - timedelta(days=1)
                reminder_message = "Reminder: 1 day before event"
            elif reminder_option == "30_mins":
                reminder_time = event.start_time - timedelta(minutes=30)
                reminder_message = "Reminder: 30 minutes before event"
            elif reminder_option == "15_mins":
                reminder_time = event.start_time - timedelta(minutes=15)
                reminder_message = "Reminder: 15 minutes before event"
            elif reminder_option == "5_mins":
                reminder_time = event.start_time - timedelta(minutes=5)
                reminder_message = "Reminder: 5 minutes before event"
            elif reminder_option == "custom" and custom_value:
                if custom_unit == "minutes":
                    delta = timedelta(minutes=custom_value)
                elif custom_unit == "hours":
                    delta = timedelta(hours=custom_value)
                elif custom_unit == "days":
                    delta = timedelta(days=custom_value)
                elif custom_unit == "weeks":
                    delta = timedelta(weeks=custom_value)
                elif custom_unit == "months":
                    delta = timedelta(days=30 * custom_value)

                reminder_time = event.start_time - delta
                reminder_message = f"Reminder: {custom_value} {custom_unit} before event"

            if reminder_time:
                Reminder.objects.create(
                    event=event,
                    reminder_time=reminder_time,
                    message=reminder_message
                )

            if update_scope == "series" and original_series_id:
                Event.objects.filter(
                    owner=event.owner,
                    series_id=original_series_id
                ).exclude(id=event.id).delete()

                if event.recurrence_type != "none":
                    create_recurring_events(
                        event,
                        form,
                        reminder_time,
                        reminder_message
                    )

            elif not was_recurring and event.recurrence_type != "none":
                create_recurring_events(
                    event,
                    form,
                    reminder_time,
                    reminder_message
                )

            return redirect("event_list")

    else:
        form = EventForm(instance=event, user=request.user)
        form.set_reminder_initial(reminder)

    return render(request, "edit_event.html", {"form": form, "event": event})

# Share Event

def share_event(request, event_id):
    event = get_object_or_404(Event, id=event_id, owner=request.user)

    if request.method == "POST":
        form = ShareEventForm(request.POST)

        if form.is_valid():
            shared_user = form.cleaned_data["username"]
            permission = form.cleaned_data["permission"]

            shared_event, created = SharedEvent.objects.update_or_create(
                event=event,
                user=shared_user,
                defaults={"permission": permission}
            )

            if created:
                messages.success(
                    request,
                    f"Event shared with {shared_user.username} successfully."
                )
            else:
                messages.success(
                    request,
                    f"{shared_user.username}'s permission has been updated."
                )

            return redirect("share_event", event_id=event.id)

    else:
        form = ShareEventForm()

    return render(request, "share_event.html", {"form": form, "event": event})


# Delete event

def delete_event(request, event_id):
    event = get_object_or_404(Event, id=event_id, owner=request.user)

    if request.method == "POST":

        delete_type = request.POST.get("delete_type")

        if delete_type == "series" and event.series_id:
            Event.objects.filter(
                owner=request.user,
                series_id=event.series_id
            ).delete()
        else:
            event.delete()

        return redirect("event_list")

    return render(request, "delete_event.html", {"event": event})

# Move Events

@login_required
def move_event(request, event_id):

    if request.method == "POST":

        event = get_object_or_404(Event, id=event_id, owner=request.user)

        data = json.loads(request.body)

        new_date = data.get("new_date")

        old_start = event.start_time
        old_end = event.end_time

        event.start_time = old_start.replace(
            year=int(new_date.split("-")[0]),
            month=int(new_date.split("-")[1]),
            day=int(new_date.split("-")[2])
        )

        event.end_time = old_end.replace(
            year=int(new_date.split("-")[0]),
            month=int(new_date.split("-")[1]),
            day=int(new_date.split("-")[2])
        )

        event.save()

        return JsonResponse({"success": True})

    return JsonResponse({"success": False})

# Resize Event 

@login_required
def resize_event(request, event_id):

    if request.method == "POST":

        event = get_object_or_404(
            Event,
            id=event_id,
            owner=request.user
        )

        data = json.loads(request.body)

        new_height = int(data.get("height"))

        minutes = int((new_height / 42) * 60)

        event.end_time = (
            event.start_time + timedelta(minutes=minutes)
        )

        event.save()

        return JsonResponse({
            "success": True,
            "new_end_time": event.end_time.astimezone(ZoneInfo(event.timezone)).strftime("%H:%M")
        })

    return JsonResponse({"success": False})

# Export event 

@login_required
def export_event_ics(request, event_id):

    event = get_object_or_404(Event, id=event_id)
    shared_entry = event.shared_entries.filter(user=request.user).first()
    can_access = event.owner == request.user or shared_entry

    if not can_access:
        return redirect("event_list")

    def clean_ics_text(text):
        if not text:
            return ""
        return (
            str(text)
            .replace("\\", "\\\\")
            .replace(",", "\\,")
            .replace(";", "\\;")
            .replace("\n", "\\n")
            .replace("\r", "")
        )

    start_time = event.start_time.astimezone(dt_timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    end_time = event.end_time.astimezone(dt_timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    created_time = timezone.now().astimezone(dt_timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    title = clean_ics_text(event.title)
    description = clean_ics_text(event.description)
    location = clean_ics_text(event.location)

    ics_lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//24-7 Calendar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:event-{event.id}@247calendar",
        f"DTSTAMP:{created_time}",
        f"DTSTART:{start_time}",
        f"DTEND:{end_time}",
        f"SUMMARY:{title}",
        f"DESCRIPTION:{description}",
        f"LOCATION:{location}",
        "STATUS:CONFIRMED",
        "END:VEVENT",
        "END:VCALENDAR",
    ]

    ics_content = "\r\n".join(ics_lines) + "\r\n"

    safe_title = clean_ics_text(event.title)

    safe_filename = (
        event.title
        .replace(" ", "_")
        .replace("/", "-")
        .replace("\\", "-")
        .replace(":", "-")
        .replace("*", "")
        .replace("?", "")
        .replace('"', "")
        .replace("<", "")
        .replace(">", "")
        .replace("|", "")
    )

    safe_filename = f"{safe_filename}.ics"

    response = HttpResponse(
        ics_content,
        content_type="text/calendar; charset=utf-8"
    )

    response["Content-Disposition"] = f'attachment; filename="{safe_filename}"'

    return response

# Reminders 

def reminder_list(request):
    display_timezone = request.GET.get("display_timezone", "Europe/London")
    display_tz = ZoneInfo(display_timezone)

    now = timezone.now()
    due_soon_limit = now + timedelta(minutes=30)
    upcoming_limit = now + timedelta(hours=24)

    reminders = Reminder.objects.filter(
        Q(event__owner=request.user) |
        Q(event__shared_entries__user=request.user)
    ).select_related("event").distinct().order_by("reminder_time")

    due_soon_reminders = []
    upcoming_reminders = []
    later_reminders = []

    for reminder in reminders:
        converted_time = reminder.reminder_time.astimezone(display_tz)

        reminder_data = {
            "id": reminder.id,
            "event_title": reminder.event.title,
            "reminder_time": converted_time.strftime("%d %b %Y, %H:%M"),
            "message": reminder.message,
            "owner_username": reminder.event.owner.username,
            "is_owner": reminder.event.owner == request.user,
            "display_timezone": display_timezone,

        }

        if now <= reminder.reminder_time <= due_soon_limit:
            due_soon_reminders.append(reminder_data)
        elif now <= reminder.reminder_time <= upcoming_limit:
            upcoming_reminders.append(reminder_data)
        else:
            later_reminders.append(reminder_data)

    timezone_choices = [
        ("UTC", "UTC"),
        ("Europe/London", "London"),
        ("America/New_York", "New York"),
        ("Asia/Dubai", "Dubai"),
        ("Asia/Tokyo", "Tokyo"),
    ]

    return render(request, "reminder_list.html", {
        "due_soon_reminders": due_soon_reminders,
        "upcoming_reminders": upcoming_reminders,
        "later_reminders": later_reminders,
        "timezone_choices": timezone_choices,
        "display_timezone": display_timezone,
    })

# Create Reminder 

def create_reminder(request):
    if request.method == "POST":
        form = ReminderForm(request.POST, user=request.user)
        if form.is_valid():
            form.save()
            return redirect("reminder_list")
    else:
        form = ReminderForm(user=request.user)

    return render(request, "create_reminder.html", {"form": form})

# Delete Reminders

@login_required
def delete_reminder(request, reminder_id):
    reminder = get_object_or_404(
        Reminder,
        id=reminder_id,
        event__owner=request.user
    )

    if request.method == "POST":
        reminder.delete()

    return redirect("reminder_list")

#Delete category 

@login_required
def delete_category(request, category_id):
    category = get_object_or_404(
        EventCategory,
        id=category_id,
        owner=request.user
    )

    if request.method == "POST":
        category.delete()
        return redirect("event_list")

    return render(request, "delete_category.html", {"category": category})


#Profile settings 

@login_required
def profile_settings(request):
    if request.method == "POST":
        user = request.user

        user.first_name = request.POST.get("first_name")
        user.last_name = request.POST.get("last_name")
        user.email = request.POST.get("email")
        user.save()

        messages.success(request, "Profile updated successfully.")
        return redirect("profile_settings")

    return render(request, "profile_settings.html")

# Theme 

@login_required
def change_theme(request, theme):
    if theme in ["light", "dark"]:
        request.session["theme"] = theme

    return redirect(request.META.get("HTTP_REFERER", "event_list"))

# Delete Account

@login_required
def delete_account(request):
    if request.method == "POST":
        password = request.POST.get("password")

        if request.user.check_password(password):
            user = request.user
            logout(request)
            user.delete()
            return redirect("login")
        else:
            messages.error(request, "Incorrect password. Account was not deleted.")

    return render(request, "delete_account.html")


#Analytic Dashboard


@login_required
def analytics_dashboard(request):

    today = date.today()

    start_of_week = today - timedelta(days=today.weekday())
    end_of_week = start_of_week + timedelta(days=7)

    start_of_month = today.replace(day=1)

    user_events = Event.objects.filter(
        Q(owner=request.user) | Q(shared_entries__user=request.user)
    ).distinct()

    total_events = user_events.count()

    upcoming_events = user_events.filter(
            start_time__gte=timezone.now()
            ).count()

    past_events = user_events.filter(
        start_time__lt=timezone.now()
        ).count()

    events_this_week = user_events.filter(
        start_time__date__gte=start_of_week,
        start_time__date__lt=end_of_week
    ).count()

    events_this_month = user_events.filter(
        start_time__date__gte=start_of_month
    ).count()

    due_soon_count = Reminder.objects.filter(
        event__owner=request.user,
        reminder_time__gte=timezone.now(),
        reminder_time__lte=timezone.now() + timedelta(hours=1)
    ).count()

    category_counts = {}

    for event in user_events:
        if event.event_category:
            category_name = event.event_category.name
        else:
            category_name = "Uncategorised"

        category_counts[category_name] = category_counts.get(category_name, 0) + 1

    busiest_category = "None"

    if category_counts:
        busiest_category = max(category_counts, key=category_counts.get)


    day_counts = {}

    for event in user_events:
        day_name = event.start_time.strftime("%A")
        day_counts[day_name] = day_counts.get(day_name, 0) + 1

    busiest_day = "None"

    if day_counts:
        busiest_day = max(day_counts, key=day_counts.get)


    timezone_counts = {}

    for event in user_events:
        event_timezone = event.timezone
        timezone_counts[event_timezone] = timezone_counts.get(event_timezone, 0) + 1

    most_used_timezone = "None"

    if timezone_counts:
        most_used_timezone = max(timezone_counts, key=timezone_counts.get)


    return render(request, "analytics_dashboard.html", {
        "total_events": total_events,
        "events_this_week": events_this_week,
        "events_this_month": events_this_month,
        "due_soon_count": due_soon_count,
        "busiest_category": busiest_category,
        "category_counts": category_counts,
        "upcoming_events": upcoming_events,
        "past_events": past_events,
        "busiest_day": busiest_day,
        "most_used_timezone": most_used_timezone,
    })


