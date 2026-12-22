from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError

from studio.pseo import TOOL_TYPES, load_pseo_pages


class Command(BaseCommand):
    help = "Validate programmatic SEO JSON files in studio/content/."

    def handle(self, *args, **options):
        load_pseo_pages.cache_clear()
        pages = load_pseo_pages()
        if not pages:
            raise CommandError("No valid pSEO pages found.")

        seen = set()
        errors = []
        for page in pages:
            if page.slug in seen:
                errors.append(f"Duplicate slug: {page.slug}")
            seen.add(page.slug)
            if page.tool_type not in TOOL_TYPES:
                errors.append(f"{page.slug}: unknown tool_type '{page.tool_type}'")
            if not page.h1 or not page.meta_description:
                errors.append(f"{page.slug}: missing h1 or meta_description")

        if errors:
            raise CommandError("pSEO validation failed:\n" + "\n".join(errors))

        self.stdout.write(
            self.style.SUCCESS(f"Validated {len(pages)} programmatic SEO studio pages successfully.")
        )
