from django.core.mail import send_mail
from django.contrib.auth import get_user_model


def send_app_email(recipient, subject, body):
    """
    Send one email from the app.

    recipient: an email address, for example "employee@example.com"
    subject:   the email subject line
    body:      the plain-text message
    """
    
    send_mail(subject, body, None, [recipient], fail_silently=False)


def get_recruiter_email():
    """
    Return the recruiter's login email.
    The recruiter is the superuser account, so we look it up here
    instead of storing a separate address.
    """
    User = get_user_model()  # the user model Django is using
    recruiter = User.objects.filter(is_superuser=True).first()
    return recruiter.email if recruiter else None


def send_account_created_email(employee_email, full_name, temp_password):
    """Tell a new employee their account exists and give them a temporary password."""
    subject = "Your account has been created"
    body = (
        f"Hi {full_name},\n\n"
        "Your account has been created. Log in with the details below:\n\n"
        f"Login email: {employee_email}\n"
        f"Temporary password: {temp_password}\n\n"
        "You will be asked to set your own password when you first log in."
    )
    send_app_email(employee_email, subject, body)

def send_recruiter_employee_created_email(recruiter_email, employee_name, employee_email, temp_password):
    """Tell the recruiter that a new employee account was created."""
    
    if not recruiter_email:
        return
    subject = f"New employee added: {employee_name}"
    body = (
        f"A new employee has been added to the system.\n\n"
        f"Name: {employee_name}\n"
        f"Email: {employee_email}\n\n"
        f"Temporary password: {temp_password}\n\n"
        "They will receive their login details by email."
    )
    send_app_email(recruiter_email, subject, body)

def send_recruiter_submitted_email(recruiter_email, employee_name, employee_email):
    """Tell the recruiter that an employee has submitted their onboarding for review."""
    if not recruiter_email:
        return
    subject = f"Onboarding submitted for review: {employee_name}"
    body = (
        f"{employee_name} has submitted their onboarding documents for review.\n\n"
        f"Email: {employee_email}\n\n"
        "Please log in to check and verify their documents."
    )
    send_app_email(recruiter_email, subject, body)

def send_document_rejected_email(employee_email, employee_name, document_label, reason):
    """Tell the employee that one document was rejected, and why."""
    subject = f"Document rejected: {document_label}"
    body = (
        f"Hi {employee_name},\n\n"
        f"Your {document_label} was rejected.\n\n"
        f"Reason: {reason or 'No reason given.'}\n\n"
        "Please log in, upload a corrected copy, and submit again."
    )
    send_app_email(employee_email, subject, body)

def send_all_accepted_email(employee_email, full_name):
    """Tell the employee that all required documents have been accepted."""
    subject = "All your required documents are accepted"
    body = (
        f"Hi {full_name},\n\n"
        "All your required documents have been accepted. "
        "Your onboarding is complete."
    )
    send_app_email(employee_email, subject, body)