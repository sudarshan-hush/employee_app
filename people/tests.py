from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from .forms import DocumentUploadForm
from .models import DocumentType


class UploadFormTests(TestCase):
    def setUp(self):
        self.doc_type = DocumentType.objects.create(code="test-doc", label="Test doc")

    def make_form(self, name, content):
        f = SimpleUploadedFile(name, content)
        return DocumentUploadForm(
            {"document_type": self.doc_type.pk},
            {"file": f},
        )

    def test_real_pdf_is_accepted(self):
        form = self.make_form("ok.pdf", b"%PDF-1.4 test content")
        self.assertTrue(form.is_valid(), form.errors)

    def test_fake_pdf_is_rejected(self):
        # A text file renamed to .pdf should fail the content check.
        form = self.make_form("fake.pdf", b"hello, not a pdf")
        self.assertFalse(form.is_valid())

    def test_unsupported_extension_is_rejected(self):
        form = self.make_form("notes.txt", b"plain text")
        self.assertFalse(form.is_valid())