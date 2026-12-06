# Third-party licences and commercial-use notes

OpenLovePDF uses several excellent open-source projects. Most are permissive,
but two engines commonly used for PDF work carry copyleft obligations that matter
for a commercial hosted service.

## Read this before selling subscriptions

### Ghostscript — AGPL-3.0 (or commercial)

`ghostscript` and the `gs` binary are used by **Compress PDF** and are commonly
used for PDF/A. The AGPL requires that users interacting with the service over a
network be offered the corresponding source of the AGPL-covered program
(including modifications), unless you hold a commercial licence from Artifex.

Options:

1. Buy an Artifex commercial/OEM licence, or
2. Comply with AGPL by publishing the source of your Ghostscript-based service
   components and offering it to network users, or
3. Replace Ghostscript compression with a permissive pipeline (pikepdf/qpdf
   rewrite + image downsampling with Pillow) and disable the Ghostscript tool.

The app reads `GHOSTSCRIPT_COMMAND` from the environment. If the binary is not
installed, the compress tool returns a clear error instead of crashing; you can
also remove the route from `tools/urls.py` and `tools/catalog.py`.

### PyMuPDF (`fitz` / `pymupdf`) — AGPL-3.0 (or commercial)

Listed in `requirements.txt` and used by parts of the Markdown/rendering flow.
It is also AGPL (or Artifex commercial). For a closed-source SaaS, either buy a
licence, comply with the AGPL, or switch the affected code paths to
**pypdfium2** (Apache-2.0/BSD-3) and **pikepdf** (MPL-2.0). The new hardened
Repair / Sanitize / Linearize tools deliberately use only pikepdf, so they carry
no extra obligation.

### Permissive components (no copyleft concerns for hosting)

- Django (BSD-3), pypdf (BSD-3), pikepdf (MPL-2.0), pypdfium2 (Apache-2.0/BSD-3)
- reportlab (BSD), Pillow (MIT-CMU), openpyxl (MIT), python-docx (MIT),
  python-pptx (MIT), pdf2docx (MIT), img2pdf (LGPL-3 — used as a library, dynamic)
- LibreOffice (MPL-2.0) when invoked as a separate process
- Tesseract (Apache-2.0), Playwright (Apache-2.0)
- Bootstrap (MIT), Google Fonts (OFL)

### Fonts and images

- Inter and Poppins are licensed under the SIL Open Font License; keep the
  licence text with the font files if you self-host them.
- The OpenLovePDF logo, icons and OG image in `static/img/brand/` were generated
  for this project. Replace them if you rebrand.

## What this project does *not* do

- It does not copy BentoPDF source code. BentoPDF is AGPL-3.0; the comparison in
  `BENTOPDF_COMPARISON.md` is a feature analysis, and every implementation here is
  original Django/Python code.

## Checklist for a commercial launch

- [ ] Confirm Ghostscript licensing (or remove the tool).
- [ ] Confirm PyMuPDF licensing (or migrate those paths to pypdfium2).
- [ ] Review `requirements.txt` and keep the licence inventory in your records.
- [ ] Publish an accessibility/privacy statement and honour deletion requests.
- [ ] Keep third-party notices available at `/third-party-licenses/` if required.
