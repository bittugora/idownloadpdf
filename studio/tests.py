from __future__ import annotations

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from studio.pseo import load_pseo_pages


class StudioRoutesTests(TestCase):
    def test_studio_primary_tabs_render(self):
        routes = (
            ("studio:compress", "Exact-KB"),
            ("studio:redact", "Aadhaar"),
            ("studio:generators", "HRA Rent Receipt"),
            ("studio:bills", "Receipt Photos"),
            ("studio:guides", "Portal Guides"),
            ("studio:ai_roadmap", "Phase 2"),
        )
        for name, expected in routes:
            with self.subTest(route=name):
                res = self.client.get(reverse(name))
                self.assertEqual(res.status_code, 200)
                self.assertContains(res, expected)

    def test_navbar_has_new_tabs_and_single_all_tools_tab(self):
        res = self.client.get(reverse("core:home"))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode()
        for label in ("Compress KB", "KYC Redactor", "Generators", "Bill Studio", "All Tools"):
            self.assertIn(label, html)
        self.assertIn("iDownload", html)
        self.assertIn("studioRewardModal", html)

    def test_all_pseo_pages_resolve_and_include_schema(self):
        pages = load_pseo_pages()
        self.assertGreaterEqual(len(pages), 15)
        sample = pages[0]
        res = self.client.get(reverse("studio:pseo_detail", kwargs={"slug": sample.slug}))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, sample.h1)
        self.assertContains(res, "SoftwareApplication")

    def test_validate_pseo_command(self):
        call_command("validate_pseo")

    def test_sitemap_includes_studio_and_pseo(self):
        res = self.client.get("/sitemap.xml")
        self.assertEqual(res.status_code, 200)
        body = res.content.decode()
        self.assertIn("/studio/compress/", body)
        self.assertIn("/p/compress-pdf-to-100kb-for-ssc/", body)
