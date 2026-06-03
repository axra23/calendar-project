from django.urls import path
from . import views
from django.contrib.auth import views as auth_views

urlpatterns = [
    path("", views.event_list, name="event_list"),
    path("create/", views.create_event, name="create_event"), 
    path("edit/<int:event_id>/", views.edit_event, name="edit_event"),
    path("delete/<int:event_id>/", views.delete_event, name="delete_event"),
    path("reminders/", views.reminder_list, name="reminder_list"),
    path("reminders/create/", views.create_reminder, name="create_reminder"),
    path("reminders/<int:reminder_id>/delete/", views.delete_reminder, name="delete_reminder"),
    path("share/<int:event_id>/", views.share_event, name="share_event"),
    path("profile-settings/", views.profile_settings, name="profile_settings"),
    path("delete-account/", views.delete_account, name="delete_account"),
    path("categories/create/", views.create_category, name="create_category"),
    path("categories/delete/<int:category_id>/", views.delete_category, name="delete_category"),
    path("theme/<str:theme>/", views.change_theme, name="change_theme"),
    path("events/<int:event_id>/move/", views.move_event, name="move_event"),
    path("events/<int:event_id>/resize/", views.resize_event, name="resize_event"),
    path("events/<int:event_id>/export/", views.export_event_ics, name="export_event_ics"),
    path("analytics/", views.analytics_dashboard, name="analytics_dashboard"),
    


    # Resize events 

    path(
    "events/<int:event_id>/resize/",
    views.resize_event,
    name="resize_event"
),

    # Account Login

    path("login/", views.login_view, name="login"),
    path(
    "logout/",
    auth_views.LogoutView.as_view(next_page="login"),
    name="logout"),
    path("signup/", views.signup, name="signup"),

    # Forget password

    path(
    "forgot-password/",
    auth_views.PasswordResetView.as_view(
        template_name="forgot_password.html"
    ),
    name="forgot_password"
    ),

    path(
        "forgot-password/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="forgot_password_done.html"
        ),
        name="password_reset_done"
    ),

    # Reset Password

    path(
    "reset/<uidb64>/<token>/",
    auth_views.PasswordResetConfirmView.as_view(
        template_name="password_reset_confirm.html"
    ),
    name="password_reset_confirm"
    ),

    path(
        "reset/done/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="password_reset_complete.html"
        ),
        name="password_reset_complete"
    ),

]
