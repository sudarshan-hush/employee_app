from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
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
import logging
from .models import (
    EmployeeDocument,
    DocumentType,
    Notification,
    AuditLog,
    Employee,
    Role,
    Department,
)
from .forms import DocumentUploadForm, ALLOWED_TYPES, EmployeeProfileForm, EmployeeForm
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_POST
from functools import wraps
from .emails import (
    send_account_created_email,
    send_recruiter_employee_created_email,
    send_recruiter_submitted_email,
    get_recruiter_email,
    send_document_rejected_email,
    send_all_accepted_email
)

logger = logging.getLogger(__name__)


def health(request):
    return JsonResponse({"status": "ok"})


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

            try:
                send_account_created_email(
                    employee.email,
                    employee.full_name,
                    temp_password,
                )
            except Exception as error:
                logger.exception("Could not send account email: %s", error)
                        # Notify the recruiter who created the employee.
            # request.user is the logged-in recruiter, so their email is already known here.
            try:
                send_recruiter_employee_created_email(
                    request.user.email,
                    employee.full_name,
                    employee.email,
                    temp_password
                )
            except Exception as error:
                logger.exception("Could not send recruiter email: %s", error)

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
    status = request.GET.get("status", "").strip()
    role_id = request.GET.get("role", "").strip()
    department_id = request.GET.get("department", "").strip()
    date_from = request.GET.get("date_from", "").strip()
    date_to = request.GET.get("date_to", "").strip()

    # Newest employees are always shown first unless the recruiter filters the list.
    employees = (
        Employee.objects.select_related("role", "department")
        .prefetch_related("documents__document_type")
        .annotate(
            doc_total=Count("documents", distinct=True),
            doc_pending=Count(
                "documents",
                filter=Q(documents__status=EmployeeDocument.Status.PENDING),
                distinct=True,
            ),
            doc_rejected=Count(
                "documents",
                filter=Q(documents__status=EmployeeDocument.Status.REJECTED),
                distinct=True,
            ),
        )
        .order_by("-created_at", "-pk")
    )

    if query:
        employees = employees.filter(
            Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
            | Q(phone__icontains=query)
            | Q(role__name__icontains=query)
        )

    valid_statuses = {value for value, _label in Employee.Status.choices}
    if status in valid_statuses:
        employees = employees.filter(status=status)
    else:
        status = ""

    if role_id.isdigit():
        employees = employees.filter(role_id=int(role_id))
    else:
        role_id = ""

    if department_id.isdigit():
        employees = employees.filter(department_id=int(department_id))
    else:
        department_id = ""

    parsed_from = parse_date(date_from) if date_from else None
    if parsed_from:
        employees = employees.filter(created_at__date__gte=parsed_from)
    else:
        date_from = ""

    parsed_to = parse_date(date_to) if date_to else None
    if parsed_to:
        employees = employees.filter(created_at__date__lte=parsed_to)
    else:
        date_to = ""

    has_filters = any([query, status, role_id, department_id, date_from, date_to])

    # The dictionary passes data into the template. The keys become variable names there.
    return render(
        request,
        "people/employee_list.html",
        {
            "employees": employees,
            "query": query,
            "status": status,
            "role_id": role_id,
            "department_id": department_id,
            "date_from": date_from,
            "date_to": date_to,
            "statuses": Employee.Status.choices,
            "roles": Role.objects.all(),
            "departments": Department.objects.all(),
            "has_filters": has_filters,
        },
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
            upload = form.cleaned_data["file"]

            if doc_type.allow_multiple:
                existing_slots = set(
                    employee.documents.filter(document_type=doc_type)
                    .values_list("slot", flat=True)
                )
                numbers = [int(value) for value in existing_slots if value.isdigit()]
                next_number = max(numbers, default=0) + 1
                while str(next_number) in existing_slots:
                    next_number += 1
                slot = str(next_number)
            else:
                slot = ""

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
    # The required-document progress is calculated before status filtering so
    # switching tabs never changes the "x of y required documents uploaded" value.
    documents = list(employee.documents.select_related("document_type"))
    active_types = list(DocumentType.objects.filter(is_active=True))
    uploaded_type_ids = {d.document_type_id for d in documents}
    required_types = [dt for dt in active_types if dt.is_required]
    required_total = len(required_types)
    required_done = sum(1 for dt in required_types if dt.id in uploaded_type_ids)
    required_percent = round((required_done / required_total) * 100) if required_total else 0

    status_counts = {
        "all": len(documents),
        "pending": sum(1 for d in documents if d.status == EmployeeDocument.Status.PENDING),
        "verified": sum(1 for d in documents if d.status == EmployeeDocument.Status.VERIFIED),
        "rejected": sum(1 for d in documents if d.status == EmployeeDocument.Status.REJECTED),
    }
    active_status = request.GET.get("status", "all").strip().lower()
    if active_status not in {"all", "pending", "verified", "rejected"}:
        active_status = "all"
    status_tabs = [
        {"key": "all", "label": "All", "count": status_counts["all"]},
        {"key": "pending", "label": "Pending review", "count": status_counts["pending"]},
        {"key": "verified", "label": "Verified", "count": status_counts["verified"]},
        {"key": "rejected", "label": "Rejected", "count": status_counts["rejected"]},
    ]

    rows = []
    for dt in active_types:
        files = [d for d in documents if d.document_type_id == dt.id]
        files.sort(
            key=lambda d: (
                int(d.slot) if d.slot.isdigit() else 10**9,
                d.slot.lower(),
            )
        )
        if active_status != "all":
            files = [d for d in files if d.status.lower() == active_status]
            if not files:
                continue
        rows.append({"type": dt, "files": files, "missing": not files})

    upload_error_type_id = ""
    if form.errors:
        upload_error_type_id = str(request.POST.get("document_type", ""))

    return render(
        request,
        "people/my_documents.html",
        {
            "form": form,
            "rows": rows,
            "employee": employee,
            "status_tabs": status_tabs,
            "active_status": active_status,
            "status_counts": status_counts,
            "upload_error_type_id": upload_error_type_id,
            "required_total": required_total,
            "required_done": required_done,
            "required_percent": required_percent,
            "required_complete": required_total > 0 and required_done == required_total,
        },
    )


@login_required
@xframe_options_sameorigin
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

@login_required
@require_POST
def delete_document(request, pk):
    """Employees can permanently remove their own uploaded files.

    Recruiters never delete: they review and reject instead, so the file
    (and its audit trail) stays visible to both sides.
    """
    employee = getattr(request.user, "employee", None)
    if employee is None:
        return redirect("home")

    doc = get_object_or_404(EmployeeDocument, pk=pk, employee=employee)

    file_name = doc.file_name
    doc_type = doc.document_type
    slot = doc.slot

    with transaction.atomic():
        AuditLog.objects.create(
            employee=employee,
            employee_name=employee.full_name,
            actor=request.user,
            action=AuditLog.Action.DELETE,
            field=doc_type.code,
            old_value=file_name,
            new_value="",
        )
        doc.delete()

        # Keep multi-file numbering gapless: after removing #2 of 3,
        # the remaining files become #1 and #2 again.
        if slot.isdigit():
            remaining = sorted(
                EmployeeDocument.objects.filter(employee=employee, document_type=doc_type),
                key=lambda item: int(item.slot) if item.slot.isdigit() else 10**9,
            )
            for index, item in enumerate(remaining, start=1):
                if item.slot != str(index):
                    item.slot = str(index)
                    item.save(update_fields=["slot"])

    messages.success(request, f"{file_name} was removed.")
    return redirect("my_documents")
@user_passes_test(lambda u: u.is_staff, login_url="home")
@login_required
def employee_documents(request, pk):
    # The recruiter picks an employee by id, so look them up here.
    employee = get_object_or_404(Employee, pk=pk)
    all_docs = list(employee.documents.select_related("document_type"))

    status_counts = {
        "all": len(all_docs),
        "pending": sum(1 for d in all_docs if d.status == EmployeeDocument.Status.PENDING),
        "verified": sum(1 for d in all_docs if d.status == EmployeeDocument.Status.VERIFIED),
        "rejected": sum(1 for d in all_docs if d.status == EmployeeDocument.Status.REJECTED),
    }
    active_status = request.GET.get("status", "all").strip().lower()
    if active_status not in {"all", "pending", "verified", "rejected"}:
        active_status = "all"
    status_tabs = [
        {"key": "all", "label": "All", "count": status_counts["all"]},
        {"key": "pending", "label": "Pending review", "count": status_counts["pending"]},
        {"key": "verified", "label": "Verified", "count": status_counts["verified"]},
        {"key": "rejected", "label": "Rejected", "count": status_counts["rejected"]},
    ]
    active_tab_label = next(tab["label"] for tab in status_tabs if tab["key"] == active_status)

    if active_status == "all":
        docs = all_docs
    else:
        docs = [d for d in all_docs if d.status.lower() == active_status]

    return render(
        request,
        "people/employee_documents.html",
        {
            "employee": employee,
            "docs": docs,
            "total_docs": len(all_docs),
            "status_tabs": status_tabs,
            "active_status": active_status,
            "active_tab_label": active_tab_label,
        },
    )
# @user_passes_test(lambda u: u.is_staff, login_url="home")
@login_required
def notifications(request):
    items = list(Notification.objects.filter(recipient=request.user))
    unread = sum(1 for note in items if not note.is_read)

    # The notification table stores a plain message. Derive a tone from it so
    # rejections are always shown in red, verified updates in green, etc.
    for note in items:
        lowered = note.message.lower()
        if "rejected" in lowered:
            note.tone = "danger"
            note.kind = "Rejected"
        elif "verified" in lowered or "accepted" in lowered:
            note.tone = "success"
            note.kind = "Verified"
        elif "submitted" in lowered:
            note.tone = "info"
            note.kind = "Submitted"
        else:
            note.tone = "neutral"
            note.kind = "Update"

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
            
        try:
            send_recruiter_submitted_email(
                get_recruiter_email(),
                employee.full_name,
                employee.email,
            )
        except Exception as error:
            logger.exception("Could not send submit email: %s", error)
        messages.success(request, "Onboarding submitted. Your recruiter has been notified.")
        return redirect("home")

    return redirect("my_documents")

def all_required_documents_verified(employee):
    """Return True if every required document type has a verified file for this employee."""
    # The ids of document types that are required.
    required_ids = set(
        DocumentType.objects.filter(is_active=True, is_required=True).values_list("pk", flat=True)
    )
    # The ids of document types this employee has a verified file for.
    verified_ids = set(
        employee.documents.filter(status=EmployeeDocument.Status.VERIFIED)
        .values_list("document_type_id", flat=True)
    )
    # issubset is True when every required id is also in the verified set.
    return required_ids.issubset(verified_ids)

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

               
        employee = doc.employee
        if (
            action == "verify"
            and employee.status == Employee.Status.SUBMITTED
            and all_required_documents_verified(employee)
        ):
            employee.status = Employee.Status.ACTIVE
            employee.save(update_fields=["status", "updated_at"])
            try:
                send_all_accepted_email(employee.email, employee.full_name)
            except Exception as error:
                logger.exception("Could not send all-accepted email: %s", error)

        if action == "reject" and doc.employee.email:
            try:
                send_document_rejected_email(
                    doc.employee.email,
                    doc.employee.full_name,
                    doc.document_type.label,
                    reason,
                )
            except Exception as error:
                logger.exception("Could not send rejection email: %s", error)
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