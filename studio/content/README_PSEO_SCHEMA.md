# Programmatic SEO (pSEO) Content Collection Schema

iDownloadPDF supports Astro-style static JSON Content Collections directly inside Django!

## How to publish 300+ AI-generated landing pages
1. Drop any `.json` file (either a single page object or a list of page objects) into:
   `studio/content/pages/`
2. Validate your batch before deploying:
   ```bash
   python manage.py validate_pseo
   ```
3. Every valid entry automatically receives:
   - A live URL at `/p/<slug>/`
   - A pre-configured interactive client-side PDF tool (`compress`, `redact`, `generator`, or `bills`)
   - Portal guidelines, step-by-step instructions, and FAQ accordion
   - `SoftwareApplication` + `FAQPage` JSON-LD structured data
   - Automatic inclusion in `/sitemap.xml`

## JSON Entry Schema
```json
{
  "slug": "compress-pdf-to-100kb-for-neet",
  "tool_type": "compress",
  "title": "Compress PDF to 100KB for NEET Registration — 100% Local | iDownloadPDF",
  "h1": "Compress PDF to 100KB for NEET Portal",
  "meta_description": "Compress NEET certificates strictly under 100KB inside your browser with zero uploads.",
  "eyebrow": "NEET Portal Preset · 100 KB Max",
  "lead": "Shrink scanned category and qualification certificates under 100 KB without leaving your browser.",
  "badge_text": "100 KB · NEET",
  "featured": false,
  "keywords": ["compress pdf to 100kb for neet", "neet pdf compressor"],
  "preset": { "target_kb": 100, "portal": "NEET Registration Portal" },
  "guidelines": ["Keep scans sharp and unencrypted.", "Verify clarity before uploading."],
  "steps": ["Drop PDF.", "Keep 100 KB target.", "Download local compressed PDF."],
  "faqs": [
    { "q": "Are files uploaded?", "a": "No — 100% local browser processing." }
  ]
}
```
