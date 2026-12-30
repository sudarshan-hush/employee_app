import os
from django import forms
from .models import Employee, DocumentType
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError


class EmailAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(
        label="Work email",
        widget=forms.EmailInput(
            attrs={
                "autofocus": True,
                "autocomplete": "email",
                "placeholder": "you@company.com",
            }
        ),
    )

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()


class EmployeeForm(forms.ModelForm):


    class Meta:
        model = Employee    

        fields = [
            "first_name", "last_name", "email", "phone",
            "date_of_birth", "address",
            "role", "department", "employment_type", "joining_date",
        ]

        widgets = {
            # type="date" makes the browser show a calendar picker.
            "date_of_birth": forms.DateInput(attrs={"type": "date"}),
            "joining_date": forms.DateInput(attrs={"type": "date"}),
            "address": forms.Textarea(attrs={"rows": 3}),
        }
    def clean_phone(self):
        phone = self.cleaned_data["phone"]
        if Employee.objects.filter(phone=phone).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This phone number is already used by another employee.")
        return phone
    def clean_email(self):

        email = self.cleaned_data["email"].strip().lower()  
        employees_with_email = Employee.objects.filter(email__iexact=email)

        # self.instance is the object this form is editing.
        # For a NEW employee, self.instance.pk is None (nothing saved yet).
        # For an EDIT, pk is the existing id, and we must not flag the employee against themselves.
        if self.instance.pk:
            employees_with_email = employees_with_email.exclude(pk=self.instance.pk)
        
        if employees_with_email.exists():
            raise forms.ValidationError("An employee with this email already exists.")

        if User.objects.filter(username__iexact=email).exists():
            raise forms.ValidationError("A login with this email already exists.")

        return email
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

# extension -> (MIME type, first bytes every real file of that type starts with)
ALLOWED_TYPES = {
    ".pdf":  ("application/pdf", [b"%PDF"]),
    ".jpg":  ("image/jpeg",      [b"\xff\xd8\xff"]),
    ".jpeg": ("image/jpeg",      [b"\xff\xd8\xff"]),
    ".png":  ("image/png",       [b"\x89PNG"]),
}


class DocumentUploadForm(forms.Form):
    document_type = forms.ModelChoiceField(
        queryset=DocumentType.objects.filter(is_active=True),
        label="Document",
    )
    slot = forms.CharField(max_length=50, required=False)
    file = forms.FileField(label="File (PDF, JPG or PNG, max 10 MB)")

    def clean_file(self):
        f = self.cleaned_data["file"]

        if f.size > MAX_UPLOAD_BYTES:
            raise ValidationError("File is larger than 10 MB.")

        ext = os.path.splitext(f.name)[1].lower()   # "scan.PDF" -> ".pdf"
        if ext not in ALLOWED_TYPES:
            raise ValidationError("Only PDF, JPG or PNG files are allowed.")

        # Check the start of the file, then rewind so it can be read again later.
        head = f.read(8)
        f.seek(0)
        if not any(head.startswith(sig) for sig in ALLOWED_TYPES[ext][1]):
            raise ValidationError("The file content does not match its extension.")

        return f

    def clean(self):
        cleaned = super().clean()
        doc_type = cleaned.get("document_type")
        if doc_type is not None and not doc_type.allow_multiple:
            cleaned["slot"] = ""   # single-file types never use a slot
        return cleaned

class EmployeeProfileForm(forms.ModelForm):
    class Meta:
        model = Employee
        fields = ["first_name", "last_name", "email", "phone", "address", "date_of_birth"]

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Employee.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("An employee with this email already exists.")
        if User.objects.filter(username__iexact=email).exclude(pk=self.instance.user_id).exists():
            raise forms.ValidationError("A login with this email already exists.")
        return email

    def clean_phone(self):
        phone = self.cleaned_data["phone"]
        if Employee.objects.filter(phone=phone).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This phone number is already used by another employee.")
        return phone