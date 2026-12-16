from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from .models import Employee
from django.contrib import messages                 # one-time messages shown on the next page
from django.contrib.auth.models import User         # the login table
from django.db import transaction                   # groups steps so all succeed or none do
from django.shortcuts import redirect               # sends the browser to another page
from django.utils.crypto import get_random_string   # makes a random password
from django.contrib.auth import update_session_auth_hash   # keeps the user logged in after a password change
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.forms import PasswordChangeForm   # Django's ready-made "old + new password" form

from .forms import EmployeeForm
from .models import AuditLog, Employee


@user_passes_test(lambda u: u.is_staff, login_url="home")
@login_required
def add_employee(request):
    # request.method tells us how the page was reached.
    # GET  = the user just opened the page: show an empty form.
    # POST = the user clicked Save: check and save the data.
    if request.method == "POST":
        
        form = EmployeeForm(request.POST)


        if form.is_valid():
            
            temp_password = get_random_string(length=12)

            with transaction.atomic():
                
                user = User.objects.create_user(
                    username=form.cleaned_data["email"],
                    email=form.cleaned_data["email"],
                    password=temp_password,
                    first_name=form.cleaned_data["first_name"],
                    last_name=form.cleaned_data["last_name"],
                )


                employee = form.save(commit=False)
                employee.user = user                       # link to the login
                employee.created_by = request.user         # which recruiter added them
                employee.status = Employee.Status.INVITED  # starting status
                employee.save()                            # now it goes into the database


                AuditLog.objects.create(
                    employee=employee,
                    employee_name=employee.full_name,
                    actor=request.user,
                    action=AuditLog.Action.CREATE,
                )


            messages.success(
                request,
                f"Employee created. Temporary password for {employee.email}: {temp_password}",
            )

            return redirect("employee_list")
    else:
        
        form = EmployeeForm()
    return render(request, "people/employee_form.html", {"form": form})

    

@login_required
def home(request):

    
    employee = getattr(request.user, "employee", None)

    # Employee who still has the temporary password: send them to change it first.
    if employee and employee.must_change_password:
        return redirect("change_password")

    # Employee with a normal login: show their own profile.
    if employee:
        return render(request, "people/my_profile.html", {"employee": employee})

    # Otherwise it's the recruiter.
    return render(request, "people/home.html", {})


@user_passes_test(lambda u: u.is_staff, login_url="home")
@login_required
def employee_list(request):
    query = request.GET.get("q", "").strip()
    employees = Employee.objects.select_related("role", "department")
    if query:
        employees = employees.filter(
            Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
            | Q(phone__icontains=query)
            | Q(role__name__icontains=query)
        )

    # The dictionary passes data into the template. The keys become variable names there.
    return render(
        request,
        "people/employee_list.html",
        {"employees": employees, "query": query},
    )

@login_required
def change_password(request):
    if request.method == "POST":

        
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
           
            user = form.save()

            #keep thee user logged in after updating password
            update_session_auth_hash(request, user)


            Employee.objects.filter(user=user).update(must_change_password=False)

            messages.success(request, "Password changed. Welcome!")
            return redirect("home")
    else:
        form = PasswordChangeForm(request.user)

    return render(request, "registration/change_password.html", {"form": form})

@user_passes_test(lambda u: u.is_staff, login_url="home")
@login_required
def delete_employee(request, pk):
    
    employee = get_object_or_404(Employee, pk=pk)

    if request.method == "POST":
        name = employee.full_name


        with transaction.atomic():
            AuditLog.objects.create(
                employee=employee,
                employee_name=name,
                actor=request.user,
                action=AuditLog.Action.DELETE,
            )
            employee.user.delete()

        messages.success(request, f"{name} and their login were deleted.")
        return redirect("employee_list")


    return render(request, "people/employee_confirm_delete.html", {"employee": employee})