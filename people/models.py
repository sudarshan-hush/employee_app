from django.db import models        
from django.conf import settings
from django.core.validators import RegexValidator
from django.db.models import CheckConstraint, Q, UniqueConstraint
from django.db.models.functions import Lower
from datetime import date   # the date type and date.today()
from django.core.exceptions import ValidationError   # the error type Django shows on forms

MIN_EMPLOYEE_AGE = 18
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB in bytes (1024 bytes = 1 KB)

phone_validator = RegexValidator(
    regex=r"^\d{10}$",
    message="Phone must be exactly 10 digits.",
)

# role model //table
class Role(models.Model):
    name = models.CharField(max_length=100)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Settings for the model itself (not a column).
        ordering = ["name"]

        # constraints to normalize the name of the role
        constraints = [
            UniqueConstraint(
                Lower("name"),
                name="unique_role_name_ignore_case",
            ),
        ]

    def __str__(self):
        return self.name


# department model //Table
class Department(models.Model):
    name = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            UniqueConstraint(
                Lower("name"),
                name="unique_department_name_ignore_case",
            ),
        ]

    def __str__(self):
        return self.name


# number of documents to be summited by emplyoee table
class DocumentType(models.Model):
    # SlugField:for unique value 
    code = models.SlugField(max_length=50, unique=True)
    # readable name on screen that mathes one single code 
    label = models.CharField(max_length=100)

    is_required = models.BooleanField(default=True)

    # allow_multiple=True allows user to upload multiple files for same filed
    allow_multiple = models.BooleanField(
        default=False,
        help_text="True means several files, one per slot (e.g. one per semester).",
    )

    # Lets the recruiter switch a type off without deleting it.
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["label"]

    def __str__(self):
        return self.label


# employee model //table
class Employee(models.Model):
    # ---- Choices ---- 
    class EmploymentType(models.TextChoices):
        FULL_TIME = "FULL_TIME", "Full time"
        PART_TIME = "PART_TIME", "Part time"
        CONTRACT = "CONTRACT", "Contract"
        INTERN = "INTERN", "Intern"

    class Status(models.TextChoices):
        INVITED = "INVITED", "Invited"
        ONBOARDING = "ONBOARDING", "Onboarding"
        SUBMITTED = "SUBMITTED", "Submitted for review"
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"

    # ---- Relations -----------------------------------------------------
    # OneToOneField: each employee has exactly one login account (User).
    # settings.AUTH_USER_MODEL: the User class Django uses for login.
    # on_delete=CASCADE: if the User is deleted, this Employee is deleted too.
    #   Alternatives: PROTECT (block the delete), SET_NULL (keep row, empty the link).
    # related_name="employee": lets you go user.employee from the user side.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="employee",
    )

    # ---- Personal details ----
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)

    # EmailField: CharField with email checks built in.
    email = models.EmailField()

    phone = models.CharField(
        max_length=10,
        unique=True,
        validators=[phone_validator],
    )

    date_of_birth = models.DateField(null=True, blank=True)

    address = models.TextField(blank=True)

    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="employees",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="employees",
    )

    employment_type = models.CharField(
        max_length=20,
        choices=EmploymentType.choices,   # only these values are allowed
        default=EmploymentType.FULL_TIME,
    )
    joining_date = models.DateField(null=True, blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.INVITED,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    
    must_change_password = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["first_name", "last_name"]
        constraints = [
            # Email must be unique, ignoring case.
            UniqueConstraint(
                Lower("email"),
                name="unique_employee_email_ignore_case",
            ),
            CheckConstraint(
                condition=Q(phone__regex=r"^[0-9]{10}$"),
                name="phone_is_10_digits",
            ),
        ]
        
    def clean(self):
        
        super().clean()
        today = date.today()

        if self.date_of_birth:
            
            if self.date_of_birth > today:
                raise ValidationError(
                    {"date_of_birth": "Date of birth cannot be in the future."}
                )

            age = (
                today.year
                - self.date_of_birth.year
                - ((today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day))
            )
            if age < MIN_EMPLOYEE_AGE:
                raise ValidationError(
                    {"date_of_birth": f"Employee must be at least {MIN_EMPLOYEE_AGE} years old."}
                )

        # if self.date_of_birth and self.joining_date:
        #     if self.joining_date < self.date_of_birth:
        #         raise ValidationError(
        #             {"joining_date": "Joining date cannot be before date of birth."}
        #         )
    # employee.full_name (no brackets) like a field.
    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def __str__(self):
        return self.full_name


# storing of employee document 
class EmployeeDocument(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending review"
        VERIFIED = "VERIFIED", "Verified"
        REJECTED = "REJECTED", "Rejected"

    # Deleting an employee deletes their documents too (CASCADE).
    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name="documents",
    )
    document_type = models.ForeignKey(
        DocumentType,
        on_delete=models.PROTECT,
        related_name="documents",
    )

    slot = models.CharField(max_length=50, blank=True, default="")

    file_name = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=100)          # e.g. "application/pdf"

    size_bytes = models.PositiveIntegerField()

    sha256 = models.CharField(max_length=64)

    content = models.BinaryField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    rejection_reason = models.CharField(max_length=500, blank=True)

    # auto_now=True: updated each time the file is replaced (re-upload).
    uploaded_at = models.DateTimeField(auto_now=True)

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["document_type__label", "slot"]
        constraints = [
            UniqueConstraint(
                fields=["employee", "document_type", "slot"],
                name="one_file_per_employee_type_slot",
            ),
            # The database refuses any file above 10 MB.
            CheckConstraint(
                condition=Q(size_bytes__lte=MAX_UPLOAD_BYTES),   # lte = less than or equal
                name="document_max_10mb",
            ),
        ]

    def __str__(self):
        return f"{self.employee} - {self.document_type} {self.slot}".strip()

# aduit log to keep track
class AuditLog(models.Model):
    class Action(models.TextChoices):
        CREATE = "CREATE", "Created"
        UPDATE = "UPDATE", "Updated"
        DELETE = "DELETE", "Deleted"
        UPLOAD = "UPLOAD", "Uploaded document"
        REVIEW = "REVIEW", "Reviewed document"

    employee = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    # Copy the name as text, so the log still makes sense after the employee is deleted.
    employee_name = models.CharField(max_length=200)

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    action = models.CharField(max_length=20, choices=Action.choices)

    # Which field changed, e.g. "phone". Blank for CREATE and DELETE.
    field = models.CharField(max_length=50, blank=True)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]   # "-" = newest first

    def __str__(self):
        return f"{self.get_action_display()} {self.field} for {self.employee_name}"


# notification model //table
class Notification(models.Model):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    # Which employee it is about. Optional, and emptied if the employee is deleted.
    employee = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    message = models.CharField(max_length=500)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.message