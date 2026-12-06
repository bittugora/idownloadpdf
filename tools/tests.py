from django.test import SimpleTestCase
from django.urls import reverse


class ToolRoutesTests(SimpleTestCase):
    """Keep main tool links and embedded URLs in sync."""

    tool_pages = (
        ('merge_pdf', '/tools/merge-pdf/'),
        ('split_pdf', '/tools/split-pdf/'),
        ('compress_pdf', '/tools/compress-pdf/'),
        ('rotate_pdf', '/tools/rotate-pdf/'),
        ('image_to_pdf', '/tools/jpg-to-pdf/'),
        ('pdf_to_word', '/tools/pdf-to-word/'),
        ('crop_pdf', '/tools/crop-pdf/'),
        ('edit_pdf', '/tools/edit-pdf/'),
        ('forms_pdf', '/tools/pdf-forms/'),
        ('organize_pdf', '/tools/organize-pdf/'),
        ('scan_pdf', '/tools/scan-pdf/'),
    )

    def test_tool_routes_resolve(self):
        for name, expected_path in self.tool_pages:
            with self.subTest(name=name):
                self.assertEqual(reverse(f'tools:{name}'), expected_path)

    def test_embedded_tool_routes_resolve(self):
        for name, expected_path in (
            ('merge_pdf_include', '/tools/merge-pdf-files/'),
            ('edit_pdf_include', '/tools/edit-pdf-file/'),
            ('forms_pdf_include', '/tools/pdf-forms/file/'),
            ('scan_pdf_include', '/tools/scan-pdf-file/'),
        ):
            with self.subTest(name=name):
                self.assertEqual(reverse(f'tools:{name}'), expected_path)


# ===========================================================================
# Hardened document utilities
# ===========================================================================
import io

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from pypdf import PdfReader, PdfWriter

from tools.services import pdf_ops


def make_pdf(pages: int = 2) -> bytes:
    writer = PdfWriter()
    for index in range(pages):
        writer.add_blank_page(width=300, height=400)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


class PdfOpsTests(TestCase):
    def test_repair_returns_a_readable_pdf(self):
        result, note = pdf_ops.repair_pdf(make_pdf(3))
        self.assertTrue(result.startswith(b"%PDF"))
        self.assertEqual(len(PdfReader(io.BytesIO(result)).pages), 3)
        self.assertIn("qpdf", note)

    def test_repair_rejects_garbage(self):
        with self.assertRaises(pdf_ops.ToolError):
            pdf_ops.repair_pdf(b"this is not a pdf")

    def test_linearize_produces_valid_pdf(self):
        result = pdf_ops.linearize_pdf(make_pdf(2))
        self.assertTrue(result.startswith(b"%PDF"))
        self.assertEqual(len(PdfReader(io.BytesIO(result)).pages), 2)

    def test_sanitize_strips_metadata_and_keeps_pages(self):
        import pikepdf

        with pikepdf.open(io.BytesIO(make_pdf(1))) as pdf:
            pdf.docinfo["/Author"] = "Secret Author"
            out = io.BytesIO()
            pdf.save(out)
        cleaned = pdf_ops.sanitize_pdf(out.getvalue())
        with pikepdf.open(io.BytesIO(cleaned)) as pdf:
            self.assertEqual(len(pdf.pages), 1)
            self.assertNotIn("/Author", pdf.docinfo)

    def test_merge_preserves_page_order(self):
        merged = pdf_ops.merge_pdf_files([make_pdf(1), make_pdf(2)])
        self.assertEqual(len(PdfReader(io.BytesIO(merged)).pages), 3)

    def test_page_limit_is_enforced(self):
        with self.assertRaises(pdf_ops.ToolError):
            pdf_ops.guard_pages(make_pdf(2001))


class PdfUtilityViewsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="staff@example.com", password="StrongPass123!", is_staff=True
        )

    def setUp(self):
        self.client.force_login(self.user)

    def _post(self, slug: str, data: bytes, name: str = "sample.pdf"):
        upload = SimpleUploadedFile(name, data, content_type="application/pdf")
        return self.client.post(f"/tools/{slug}/", {"pdf_file": upload})

    def test_repair_page_renders(self):
        response = self.client.get("/tools/repair-pdf/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Repair PDF")

    def test_repair_downloads_a_pdf(self):
        response = self._post("repair-pdf", make_pdf(2))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(response["X-OpenLovePDF-Pages"], "2")

    def test_sanitize_downloads_a_pdf(self):
        response = self._post("sanitize-pdf", make_pdf(1))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")

    def test_linearize_downloads_a_pdf(self):
        response = self._post("linearize-pdf", make_pdf(1))
        self.assertEqual(response.status_code, 200)

    def test_invalid_pdf_shows_a_friendly_error(self):
        response = self._post("repair-pdf", b"%PDF-1.4 broken", name="broken.pdf")
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "not a readable PDF", status_code=400)

    def test_pdf_to_json_returns_structured_json(self):
        response = self._post("pdf-to-json", make_pdf(2))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        body = b"".join(response.streaming_content)
        import json

        payload = json.loads(body)
        self.assertEqual(len(payload["pages"]), 2)
        self.assertEqual(payload["document"]["pages"], 2)


class PdfToImageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="img@example.com", password="StrongPass123!", is_staff=True
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_returns_signed_image_urls(self):
        payload = self.client.post(
            "/tools/pdf-to-jpg/",
            {"pdf_file": SimpleUploadedFile("a.pdf", make_pdf(2), content_type="application/pdf")},
        )
        self.assertEqual(payload.status_code, 200)
        urls = payload.json()["image_urls"]
        self.assertEqual(len(urls), 2)
        self.assertTrue(all("/tools/temp-image/" in url for url in urls))

        image = self.client.get(urls[0])
        self.assertEqual(image.status_code, 200)
        self.assertEqual(image["Content-Type"], "image/jpeg")
        self.assertGreater(len(b"".join(image.streaming_content)), 500)

    def test_forged_token_is_rejected(self):
        response = self.client.get("/tools/temp-image/forged/001.jpg/")
        self.assertEqual(response.status_code, 404)


class CleanupTaskTests(TestCase):
    def test_purge_directory_only_removes_old_files_inside_media(self):
        import os
        import tempfile
        import time
        from unittest import mock

        from django.conf import settings as django_settings
        from tools.tasks import purge_directory

        with tempfile.TemporaryDirectory() as media:
            folder = os.path.join(media, "uploads")
            os.makedirs(folder)
            old = os.path.join(folder, "old.pdf")
            fresh = os.path.join(folder, "fresh.pdf")
            for path in (old, fresh):
                with open(path, "wb") as handle:
                    handle.write(b"%PDF-1.4")
            past = time.time() - 7200
            os.utime(old, (past, past))

            with mock.patch.object(django_settings, "MEDIA_ROOT", media):
                removed = purge_directory(folder, 3600)
            self.assertEqual(removed, 1)
            self.assertFalse(os.path.exists(old))
            self.assertTrue(os.path.exists(fresh))

    def test_purge_refuses_paths_outside_media(self):
        import os
        import tempfile
        from unittest import mock

        from django.conf import settings as django_settings
        from tools.tasks import purge_directory

        with tempfile.TemporaryDirectory() as media, tempfile.TemporaryDirectory() as outside:
            path = os.path.join(outside, "secret.txt")
            with open(path, "w") as handle:
                handle.write("x")
            with mock.patch.object(django_settings, "MEDIA_ROOT", media):
                self.assertEqual(purge_directory(outside, 0), 0)
            self.assertTrue(os.path.exists(path))
