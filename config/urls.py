from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from people import views
from people.forms import EmailAuthenticationForm

urlpatterns = [
    # Each path() = (address, what handles it, optional name).
    path("admin/", admin.site.urls),

    path(
        "accounts/login/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html",
            authentication_form=EmailAuthenticationForm,
        ),
        name="login",
    ),

    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),

    path("health", views.health, name="health"),
    path("", views.home, name="home"),

    path("employees/", views.employee_list, name="employee_list"),
    path("employees/add/", views.add_employee, name="add_employee"),
    path("accounts/password/", views.change_password, name="change_password"),
    path("employees/<int:pk>/delete/", views.delete_employee, name="delete_employee"),
    path("documents/", views.my_documents, name="my_documents"),
    path("documents/<int:pk>/", views.download_document, name="download_document"),
    path("documents/<int:pk>/delete/", views.delete_document, name="delete_document"),
    path("employees/<int:pk>/documents/", views.employee_documents, name="employee_documents"),
    path("notifications/", views.notifications, name="notifications"),
    path("documents/submit/", views.submit_onboarding, name="submit_onboarding"),
    path("documents/<int:pk>/review/", views.review_document, name="review_document"),
    path("notifications/<int:pk>/read/", views.mark_notification_read, name="mark_notification_read"),
    path("notifications/read-all/", views.mark_all_notifications_read, name="mark_all_notifications_read"),
    path("profile/edit/", views.edit_profile, name="edit_profile"),
]