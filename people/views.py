from django.contrib.auth.decorators import login_required
from django.db.models import Q, Prefetch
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
import os
import hashlib
from .models import EmployeeDocument, DocumentType, Notification
from .forms import DocumentUploadForm, ALLOWED_TYPES    
from .forms import EmployeeForm
from .models import AuditLog, Employee
from django.http import HttpResponse, HttpResponseForbidden
from django.utils import timezone
from functools import wraps
from .forms import DocumentUploadForm, ALLOWED_TYPES, EmployeeProfileForm
from functools import wraps

def onboarding_complete(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        employee = getattr(request.user, "employee", None)
        if employee and employee.status in (Employee.Status.INVITED, Employee.Status.ONBOARDING):
            messages.info(request, "Finish onboarding first.")
            return redirect("my_documents")
        return view_func(request, *args, **kwargs)
    return wrapper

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
                    field="temporary_password",
                    new_value=temp_password,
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

    if employee and employee.status in (Employee.Status.INVITED, Employee.Status.ONBOARDING):
        messages.info(
            request,
            "Please upload all required documents and submit onboarding before using the app.",
        )
        return redirect("my_documents")

    # Employee with a normal login: show their own profile.
    if employee:
        return render(request, "people/my_profile.html", {"employee": employee})

    # Otherwise it's the recruiter.
    return render(request, "people/home.html", {})


@user_passes_test(lambda u: u.is_staff, login_url="home")
@login_required
def employee_list(request):
    query = request.GET.get("q", "").strip()
        # prefetch_related loads all documents for the page in one extra query.
    # Also prefetch the latest CREATE audit log that carries the temporary
    # password, so it can be shown in the directory even after the toast is gone.
    employees = Employee.objects.select_related("role", "department").prefetch_related(
        "documents__document_type",
        Prefetch(
            "audit_logs",
            queryset=AuditLog.objects.filter(
                action=AuditLog.Action.CREATE, field="temporary_password"
            ).order_by("-created_at"),
            to_attr="temp_password_logs",
        ),
    )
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
@login_required
def my_documents(request):
    # Only employees have an Employee profile. Recruiters are sent home.
    employee = getattr(request.user, "employee", None)
    if employee is None:
        return redirect("home")

    if request.method == "POST":
        form = DocumentUploadForm(request.POST, request.FILES)   # FILES holds the uploaded file
        if form.is_valid():
            doc_type = form.cleaned_data["document_type"]
            slot = form.cleaned_data["slot"]
            upload = form.cleaned_data["file"]

            data = upload.read()
            ext = os.path.splitext(upload.name)[1].lower()
            mime_type = ALLOWED_TYPES[ext][0]
            fingerprint = hashlib.sha256(data).hexdigest()   # 64-character hex string

            with transaction.atomic():
                # Find an old file in the same slot, so we can log what was replaced.
                old = EmployeeDocument.objects.filter(
                    employee=employee, document_type=doc_type, slot=slot,
                ).first()

                # update_or_create: UPDATE the row if it exists, otherwise INSERT.
                # This is what makes re-upload replace the old file.
                EmployeeDocument.objects.update_or_create(
                    employee=employee,
                    document_type=doc_type,
                    slot=slot,
                    defaults={
                        "file_name": upload.name[:255],
                        "mime_type": mime_type,
                        "size_bytes": len(data),
                        "sha256": fingerprint,
                        "content": data,
                        "status": EmployeeDocument.Status.PENDING,  # a new file needs review again
                        "rejection_reason": "",
                        "reviewed_by": None,
                        "reviewed_at": None,
                    },
                )

                AuditLog.objects.create(
                    employee=employee,
                    employee_name=employee.full_name,
                    actor=request.user,
                    action=AuditLog.Action.UPLOAD,
                    field=doc_type.code,
                    old_value=old.file_name if old else "",
                    new_value=upload.name,
                )

                # First upload moves the employee from "Invited" to "Onboarding".
                if employee.status == Employee.Status.INVITED:
                    employee.status = Employee.Status.ONBOARDING
                    employee.save(update_fields=["status", "updated_at"])

            messages.success(request, f"{doc_type.label} uploaded.")
            return redirect("my_documents")
    else:
        form = DocumentUploadForm()

    # Build one row per active document type: the type plus its uploaded file(s).
    # Pros of this: the template is simple. Alternative: a separate query per type (slower).
    documents = list(employee.documents.select_related("document_type"))
    rows = []
    for dt in DocumentType.objects.filter(is_active=True):
        files = [d for d in documents if d.document_type_id == dt.id]
        rows.append({"type": dt, "files": files, "missing": not files})

    return render(
        request,
        "people/my_documents.html",
        {"form": form, "rows": rows, "employee": employee},
    )
@login_required
def download_document(request, pk):
    doc = get_object_or_404(EmployeeDocument, pk=pk)

    # Allowed if the user is a recruiter (is_staff), or the employee who owns this file.
    employee = getattr(request.user, "employee", None)
    is_owner = employee is not None and employee.pk == doc.employee_id
    if not (request.user.is_staff or is_owner):
        return HttpResponseForbidden("You can only open your own documents.")

    # BinaryField comes back as a memoryview in PostgreSQL. bytes() turns it into plain bytes.
    response = HttpResponse(bytes(doc.content), content_type=doc.mime_type)
    # "inline" = open in the browser tab. Use "attachment" to force a download instead.
    response["Content-Disposition"] = f'inline; filename="{doc.file_name}"'
    return response
@user_passes_test(lambda u: u.is_staff, login_url="home")
@login_required
def employee_documents(request, pk):
    # The recruiter picks an employee by id, so look them up here.
    employee = get_object_or_404(Employee, pk=pk)
    docs = employee.documents.select_related("document_type")
    return render(
        request,
        "people/employee_documents.html",
        {"employee": employee, "docs": docs},
    )
# @user_passes_test(lambda u: u.is_staff, login_url="home")
@login_required
def notifications(request):
    items = Notification.objects.filter(recipient=request.user)
    unread = items.filter(is_read=False).count()
    return render(request, "people/notifications.html", {"items": items, "unread": unread})

@login_required
def submit_onboarding(request):
    employee = getattr(request.user, "employee", None)
    if employee is None:
        return redirect("home")

    if request.method == "POST":
        # Required types that have no uploaded file yet.
        uploaded_ids = set(employee.documents.values_list("document_type_id", flat=True))
        missing = DocumentType.objects.filter(
            is_active=True, is_required=True
        ).exclude(pk__in=uploaded_ids)

        if missing.exists():
            names = ", ".join(dt.label for dt in missing)
            messages.error(request, f"Please upload these first: {names}")
            return redirect("my_documents")

        with transaction.atomic():
            employee.status = Employee.Status.SUBMITTED
            employee.save(update_fields=["status", "updated_at"])

            # Tell every recruiter (staff user) that this employee has submitted.
            for recruiter in User.objects.filter(is_staff=True):
                Notification.objects.create(
                    recipient=recruiter,
                    employee=employee,
                    message=f"{employee.full_name} has submitted onboarding documents.",
                )

            AuditLog.objects.create(
                employee=employee,
                employee_name=employee.full_name,
                actor=request.user,
                action=AuditLog.Action.UPDATE,
                field="status",
                old_value=Employee.Status.ONBOARDING,
                new_value=Employee.Status.SUBMITTED,
            )

        messages.success(request, "Onboarding submitted. Your recruiter has been notified.")
        return redirect("home")

    return redirect("my_documents")

@user_passes_test(lambda u: u.is_staff, login_url="home")
@login_required
def review_document(request, pk):
    doc = get_object_or_404(EmployeeDocument, pk=pk)

    if request.method == "POST":
        action = request.POST.get("action")     # "verify" or "reject"
        reason = request.POST.get("reason", "").strip()

        with transaction.atomic():
            if action == "verify":
                doc.status = EmployeeDocument.Status.VERIFIED
                doc.rejection_reason = ""
            elif action == "reject":
                if not reason:
                    messages.error(request, "Give a reason when rejecting.")
                    return redirect("review_document", pk=pk)
                doc.status = EmployeeDocument.Status.REJECTED
                doc.rejection_reason = reason[:500]
            else:
                return HttpResponseForbidden("Unknown action.")

            doc.reviewed_by = request.user
            doc.reviewed_at = timezone.now()
            doc.save(update_fields=["status", "rejection_reason", "reviewed_by", "reviewed_at"])

            # Tell the employee, so they can see it on their notifications page.
            if doc.employee.user:
                Notification.objects.create(
                    recipient=doc.employee.user,
                    employee=doc.employee,
                    message=(
                        f"{doc.document_type.label} verified."
                        if action == "verify"
                        else f"{doc.document_type.label} rejected: {reason}"
                    ),
                )

            AuditLog.objects.create(
                employee=doc.employee,
                employee_name=doc.employee.full_name,
                actor=request.user,
                action=AuditLog.Action.REVIEW,
                field=doc.document_type.code,
                old_value="",
                new_value=doc.status,
            )

        messages.success(request, f"{doc.document_type.label} marked {doc.status.lower()}.")
        return redirect("employee_documents", pk=doc.employee_id)

    return render(request, "people/review_document.html", {"doc": doc})
@login_required
def mark_notification_read(request, pk):
    if request.method != "POST":
        return HttpResponseForbidden("Use the button on the page.")

    # Only look in the current user's own notifications.
    note = get_object_or_404(Notification, pk=pk, recipient=request.user)
    note.is_read = True
    note.save(update_fields=["is_read"])
    return redirect("notifications")


@login_required
def mark_all_notifications_read(request):
    if request.method == "POST":
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    return redirect("notifications")

@login_required
@onboarding_complete
def edit_profile(request):
    employee = get_object_or_404(Employee, user=request.user)

    if request.method == "POST":
        form = EmployeeProfileForm(request.POST, instance=employee)
        if form.is_valid():
            # Read the old values from the database BEFORE the form changes the object.
            before = Employee.objects.get(pk=employee.pk)
            old_values = {f: getattr(before, f) for f in form.changed_data}

            with transaction.atomic():
                employee = form.save()

                # The login username is the email, so update the User row too.
                if "email" in form.changed_data:
                    user = employee.user
                    user.username = employee.email
                    user.email = employee.email
                    user.save(update_fields=["username", "email"])

                for field in form.changed_data:
                    old = old_values[field]
                    new = getattr(employee, field)
                    AuditLog.objects.create(
                        employee=employee,
                        employee_name=employee.full_name,
                        actor=request.user,
                        action=AuditLog.Action.UPDATE,
                        field=field,
                        old_value=str(old or ""),
                        new_value=str(new or ""),
                    )
                    for recruiter in User.objects.filter(is_staff=True):
                        Notification.objects.create(
                            recipient=recruiter,
                            employee=employee,
                            message=f"{employee.full_name} changed {field}: {old or '-'} → {new or '-'}",
                        )

            messages.success(request, "Profile updated.")
            return redirect("home")
    else:
        form = EmployeeProfileForm(instance=employee)

    return render(request, "people/edit_profile.html", {"form": form})