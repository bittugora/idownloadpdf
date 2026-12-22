from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .pseo import load_pseo_pages


class StudioCoreSitemap(Sitemap):
    priority = 0.95
    changefreq = "weekly"

    def items(self):
        return [
            "studio:compress",
            "studio:redact",
            "studio:generators",
            "studio:bills",
            "studio:guides",
            "studio:ai_roadmap",
        ]

    def location(self, item):
        return reverse(item)


class StudioPseoSitemap(Sitemap):
    priority = 0.85
    changefreq = "weekly"

    def items(self):
        return list(load_pseo_pages())

    def location(self, item):
        return reverse("studio:pseo_detail", kwargs={"slug": item.slug})
