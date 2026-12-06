from django.test import SimpleTestCase
from django.urls import reverse


class CoreRoutesTests(SimpleTestCase):
    """Smoke-test public page URLs shared by every device."""

    public_pages = (
        ('core:home', '/'),
        ('core:about_us', '/about-us/'),
        ('core:contact_us', '/contact-us/'),
        ('core:terms_and_condition', '/terms-and-condition/'),
        ('core:privacy_policy', '/privacy-policy/'),
        ('blog:post_list', '/blog/'),
    )

    def test_public_routes_resolve(self):
        for name, expected_path in self.public_pages:
            with self.subTest(name=name):
                self.assertEqual(reverse(name), expected_path)


# ===========================================================================
# Security & content tests
# ===========================================================================
import io

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from pypdf import PdfWriter

from blog.models import Post
from blog.sanitize_html import sanitize_html
from tools.models import ToolAttachment


def make_pdf() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


class SecurityHeaderTests(TestCase):
    def test_hardening_headers_are_present(self):
        response = self.client.get("/")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertIn("Content-Security-Policy", response)
        self.assertIn("frame-ancestors", response["Content-Security-Policy"])
        self.assertEqual(response["Referrer-Policy"], "strict-origin-when-cross-origin")
        self.assertIn("Permissions-Policy", response)

    def test_internal_endpoints_are_noindex(self):
        for path in ("/tools/merge-pdf-files/", "/account/", "/login/", "/api/status/"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertIn("noindex", response.get("X-Robots-Tag", ""))

    def test_scanner_probe_paths_return_404(self):
        for path in ("/.git/config", "/.env", "/wp-login.php", "/xmlrpc.php"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)


class UploadGuardTests(TestCase):
    def test_disguised_php_is_rejected(self):
        upload = SimpleUploadedFile("shell.php", b"<?php system($_GET['c']); ?>")
        response = self.client.post("/tools/merge-pdf/", {"pdf_files": [upload]})
        self.assertEqual(response.status_code, 400)

    def test_executable_extension_is_rejected(self):
        upload = SimpleUploadedFile("payload.exe", b"MZ\x90\x00")
        response = self.client.post("/tools/merge-pdf/", {"pdf_files": [upload]})
        self.assertEqual(response.status_code, 400)

    def test_extension_signature_mismatch_is_rejected(self):
        upload = SimpleUploadedFile("fake.pdf", b"GIF89a-not-a-pdf")
        response = self.client.post("/tools/merge-pdf/", {"pdf_files": [upload]})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "does not match", status_code=400)

    @override_settings(MAX_FILES_PER_REQUEST=2)
    def test_too_many_files_are_rejected(self):
        files = [
            SimpleUploadedFile(f"doc{i}.pdf", make_pdf(), content_type="application/pdf")
            for i in range(3)
        ]
        response = self.client.post("/tools/merge-pdf/", {"pdf_files": files})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "at most 2 files", status_code=400)


class HtmlSanitizerTests(TestCase):
    def test_scripts_and_handlers_are_removed(self):
        dangerous = (
            '<p onclick="steal()">Hello</p><script>alert(1)</script>'
            '<a href="javascript:alert(1)">x</a><img src=x onerror=alert(1)>'
        )
        cleaned = sanitize_html(dangerous)
        self.assertNotIn("<script", cleaned.lower())
        self.assertNotIn("onclick", cleaned.lower())
        self.assertNotIn("javascript:", cleaned.lower())
        self.assertNotIn("onerror", cleaned.lower())
        self.assertIn("Hello", cleaned)

    def test_normal_article_markup_is_preserved(self):
        cleaned = sanitize_html(
            '<h2>Title</h2><p><strong>bold</strong> and <a href="https://example.com">link</a></p>'
            '<ul><li>one</li></ul><table><tr><td>x</td></tr></table>'
        )
        for fragment in ("<h2>Title</h2>", "<strong>bold</strong>", "https://example.com", "<table>"):
            self.assertIn(fragment, cleaned)

    def test_untrusted_iframe_hosts_are_dropped(self):
        cleaned = sanitize_html('<iframe src="https://evil.example/x"></iframe>')
        self.assertNotIn("evil.example", cleaned)


class BlogArticleTemplateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="author@example.com", password="StrongPass123!"
        )
        cls.tool = ToolAttachment.objects.get(function_name="merge_pdf_view")
        cls.post = Post.objects.create(
            title="How to merge PDFs",
            slug="how-to-merge-pdfs",
            intro="A clear guide to combining PDF files without losing quality.",
            keywords="merge, pdf, guide",
            body="<p>Step one.</p>",
            author=cls.user,
            status=Post.Status.PUBLISHED,
            toolattachment=cls.tool,
        )
        cls.post.set_current_language("en")

    def test_article_does_not_embed_the_tool_template(self):
        response = self.client.get(self.post.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        # The tool's upload form must never be injected into the article.
        self.assertNotIn('name="pdf_files"', html)
        self.assertNotIn("Merge PDFs", html)
        # The floating call-to-action is present and opens a new tab.
        self.assertIn("tool-float", html)
        self.assertIn("target=\"_blank\"", html)

    def test_article_has_single_canonical_title_and_share_modal(self):
        html = self.client.get(self.post.get_absolute_url()).content.decode()
        self.assertEqual(html.count("<title"), 1)
        self.assertEqual(html.count('rel="canonical"'), 1)
        self.assertIn("shareModal", html)

    def test_share_page_and_social_card(self):
        page = self.client.get(f"/blog/{self.post.slug}/share/")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Share")

        card = self.client.get(f"/blog/{self.post.slug}/social-image/pinterest.png")
        self.assertEqual(card.status_code, 200)
        self.assertEqual(card["Content-Type"], "image/png")
        self.assertGreater(len(card.content), 1000)

    def test_share_go_redirects_to_platform(self):
        response = self.client.get(
            f"/blog/{self.post.slug}/share/facebook/go/", {"text": "Hello"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("facebook.com/sharer", response["Location"])

    def test_comment_honeypot_is_rejected(self):
        response = self.client.post(
            f"/blog/{self.post.slug}/comment/",
            {
                "name": "Spam",
                "email": "spam@example.com",
                "body": "buy now",
                "website": "https://spam.example",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.post.comments.count(), 0)


class SeoTests(TestCase):
    def test_sitemap_lists_tools_and_blog(self):
        response = self.client.get("/sitemap.xml")
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn("/tools/merge-pdf/", body)
        self.assertIn("/pricing/", body)

    def test_robots_points_to_canonical_sitemap(self):
        body = self.client.get("/robots.txt").content.decode()
        self.assertIn("Sitemap: https://idownloadpdf.com/sitemap.xml", body)
        self.assertIn("Disallow: /admin/", body)

    def test_tool_page_uses_canonical_domain(self):
        html = self.client.get("/tools/merge-pdf/").content.decode()
        self.assertIn('<link rel="canonical" href="https://idownloadpdf.com/tools/merge-pdf/">', html)


class ContactFormTests(TestCase):
    def test_honeypot_silently_discards_spam(self):
        response = self.client.post(
            "/contact-us/",
            {
                "name": "Bot",
                "email": "bot@example.com",
                "subject": "spam",
                "message": "hello",
                "website": "http://spam.example",
            },
        )
        self.assertEqual(response.status_code, 302)
