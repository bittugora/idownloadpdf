"""Keep django.contrib.sites in sync with the configured public domain."""

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Set the Site domain/name from SEO_SITE_DOMAIN and BRAND_NAME."

    def handle(self, *args, **options):
        site, _ = Site.objects.get_or_create(id=getattr(settings, "SITE_ID", 1))
        site.domain = getattr(settings, "SEO_SITE_DOMAIN", "idownloadpdf.com")
        site.name = getattr(settings, "BRAND_NAME", "OpenLovePDF")
        site.save()
        self.stdout.write(self.style.SUCCESS(f"Site #{site.pk} → {site.domain} ({site.name})"))
