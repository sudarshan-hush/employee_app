from django.contrib import admin
from .models import (
    AuditLog,
    Department,
    DocumentType,
    Employee,
    EmployeeDocument,
    Notification,
    Role,
)



@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "created_at")  # columns shown in the list page
    search_fields = ("name",)              # the search box looks in these fields


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "created_at")
    search_fields = ("name",)


@admin.register(DocumentType)
class DocumentTypeAdmin(admin.ModelAdmin):
    list_display = ("label", "code", "is_required", "allow_multiple", "is_active")
    list_filter = ("is_required", "allow_multiple", "is_active")  # sidebar filters
    search_fields = ("label", "code")


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("first_name", "last_name", "email", "phone", "role", "department", "status")
    list_filter = ("status", "department", "role", "employment_type")
    search_fields = ("first_name", "last_name", "email", "phone", "role__name")
    # Load the related role and department in the same query
    list_select_related = ("role", "department")


@admin.register(EmployeeDocument)
class EmployeeDocumentAdmin(admin.ModelAdmin):
    list_display = ("employee", "document_type", "slot", "file_name", "size_bytes", "status")
    list_filter = ("status", "document_type")
    exclude = ("content",) 

    def get_queryset(self, request):
        return super().get_queryset(request).defer("content")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "employee_name", "action", "field", "old_value", "new_value")
    list_filter = ("action", "field")
    search_fields = ("employee_name", "field")

    # History is read-only: hide the add, change, and delete buttons.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("created_at", "recipient", "message", "is_read")
    list_filter = ("is_read",)  