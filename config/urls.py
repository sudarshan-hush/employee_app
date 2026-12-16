from django.contrib import admin
from django.contrib.auth import views as auth_views
from people import views as people_views
from django.urls import path

urlpatterns = [
    # Each path() = (address, what handles it, optional name).
    path("admin/", admin.site.urls),

    path(
        "accounts/login/",
        auth_views.LoginView.as_view(template_name="registration/login.html"),
        name="login",
    ),

    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),

    path("", people_views.home, name="home"),  
       
    path("employees/", people_views.employee_list, name="employee_list"), 
    path("employees/add/", people_views.add_employee, name="add_employee"),
    path("accounts/password/", people_views.change_password, name="change_password"),
    path("employees/<int:pk>/delete/", people_views.delete_employee, name="delete_employee"),
    
]