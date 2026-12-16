# Data migration: fills starter rows so you don't type them by hand.
from django.db import migrations

# tuple: (code,    label,     is_required,      allow_multiple)
DOCUMENT_TYPES = [
    ("AADHAAR", "Aadhaar card", True, False),
    ("PAN", "PAN card", True, False),
    ("PHOTO", "Passport-size photo", True, False),
    ("TENTH", "10th marksheet", True, False),
    ("TWELFTH", "12th marksheet", True, False),
    ("UG_DEGREE", "UG degree certificate", True, False),
    ("UG_MARKSHEET", "UG marksheet (one per semester)", True, True),
    ("PG_DEGREE", "PG degree certificate", False, False),
    ("EXPERIENCE", "Experience letter (one per employer)", False, True),
    ("BANK", "Bank details (cancelled cheque or passbook)", True, False),
]

ROLES = ["Software Engineer", "QA Engineer", "Data Analyst", "HR Executive", "Designer"]
DEPARTMENTS = ["Engineering", "Quality Assurance", "Human Resources", "Design", "Operations"]

def seed(apps, schema_editor):
    DocumentType = apps.get_model("people", "DocumentType")
    Role = apps.get_model("people", "Role")
    Department = apps.get_model("people", "Department")

    for code, label, required, multiple in DOCUMENT_TYPES:
        DocumentType.objects.get_or_create(
            code=code,
            defaults={"label": label, "is_required": required, "allow_multiple": multiple},
        )
    for name in ROLES:
        Role.objects.get_or_create(name=name)
    for name in DEPARTMENTS:
        Department.objects.get_or_create(name=name)


class Migration(migrations.Migration):

    dependencies = [("people", "0001_initial")]
    operations = [migrations.RunPython(seed, reverse_code=migrations.RunPython.noop)]