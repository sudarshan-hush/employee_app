from django import forms
from django.contrib.auth.models import User
from .models import Employee

# create employee form using employee model 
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