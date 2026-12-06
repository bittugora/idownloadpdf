# BentoPDF comparison and roadmap

[BentoPDF](https://github.com/alam00000/bentopdf) is an AGPL-3.0, client-side
“privacy first PDF toolkit” (Vite + TypeScript, pdf-lib, PDF.js, PyMuPDF-WASM,
Ghostscript-WASM, Tesseract.js). It advertises ~118 tools and processes files
entirely in the browser. This document records the comparison that informed the
stability work here. **No BentoPDF source code was copied** — the analysis is
feature-level, and every implementation below is original Django/Python.

## Where BentoPDF is genuinely strong

| Strength | Consequence for a server-side app |
| --- | --- |
| Files never leave the device | Impossible to match exactly server-side; mitigate with short retention, isolated jobs and clear copy. |
| No upload limits or server cost | A server must cap sizes/pages and fund compute via ads/plans. |
| Offline/air-gapped | Partial parity via the PWA shell; conversions still need the server. |
| Instant thumbnails, drag reorder | Can be replicated with server-rendered thumbnails (pypdfium2) + SortableJS. |
| Private keys never leave the browser | Server-side signing needs KMS/HSM; not implemented. |

## Where OpenLovePDF now leads or matches

| Capability | BentoPDF | OpenLovePDF |
| --- | --- | --- |
| Native engine quality | WASM, memory-bound | LibreOffice, Ghostscript, pikepdf/qpdf, Tesseract |
| Large documents | Browser memory limits | Server workers with timeouts and limits |
| Repair damaged PDFs | qpdf-wasm | **New:** pikepdf/qpdf recovery + pypdf fallback, strategy reported |
| Sanitize active content | `sanitize.ts` | **New:** strips JS, launch actions, embedded files, XFA, metadata |
| Linearize / fast web view | qpdf-wasm | **New:** pikepdf linearize |
| Compress | multi-engine | Ghostscript presets + never returns a larger file |
| PDF → structured data | PyMuPDF-WASM | **Fixed:** page-structured JSON in memory (no CWD writes) |
| Markdown / AI ingestion | PyMuPDF-WASM | markitdown/markdown converter + PDF/Office/image/audio/ZIP/EPUB/YouTube |
| Tool catalogue | 118 tools in one TS file | 60 tools in `tools/catalog.py`, one source of truth |
| Monetisation | none (self-host) | **New:** one ad per conversion + Free/$0.25/30, $0.50/60, $0.75/90, $1/100 (3 months) |
| Accounts/billing | none | **New:** subscriptions, Stripe, receipts, dashboard |
| Blog + tool promotion | separate pages | **New:** article + floating link (no duplicate content) |
| Social distribution | none | **New:** 12 networks with per-platform copy/cards |
| Security posture | client-side by construction | upload signature guard, CSP, rate limits, sandboxed subprocesses |

## Gaps still open (prioritised)

1. **Page thumbnails + drag-and-drop reorder** for merge/organize (biggest UX
   gap). Server endpoint rendering pypdfium2 thumbnails, SortableJS on the client.
2. **N-up / booklet / poster / page labels / Bates numbering** — composable with
   pypdf + reportlab; add as utilities.
3. **PDF/A with validation** — Ghostscript conversion plus VeraPDF preflight;
   deal with the AGPL question first (`LICENSE_NOTES.md`).
4. **Redaction that truly removes content** — PyMuPDF redaction (AGPL) or a
   pikepdf/rasterise pipeline; verify by re-extracting text.
5. **Digital signatures / timestamps** — pyHanko + RFC 3161 TSA; keys in KMS.
6. **OCR with layout** — `ocrmypdf` + Tesseract sidecar, searchable text layer.
7. **PDF compare** — render both with pypdfium2 at fixed DPI and diff with Pillow.
8. **CSP without `'unsafe-inline'`** — extract inline scripts, add nonces.
9. **PostgreSQL + object storage** for horizontal scaling; Celery job queue with
   per-job progress instead of synchronous requests for huge files.
10. **Client-side mode** for privacy-sensitive users (pdf-lib/PDF.js bundle) —
    the only way to match BentoPDF's “files never leave the device” guarantee.

## Lessons adopted from BentoPDF's UX

- One canonical tool page: drop zone → file queue → options → one primary action.
- Per-file progress text and partial-success messaging instead of a spinner.
- Batch output as a ZIP with de-duplicated names; direct download for one file.
- Clear “conversion engine unavailable” messages rather than a generic 500.
- A service-worker shell with an offline page and an update prompt.

## Sources

- https://github.com/alam00000/bentopdf
- https://github.com/alam00000/bentopdf/blob/main/src/js/config/tools.ts
- https://github.com/alam00000/bentopdf/blob/main/package.json
- https://www.bentopdf.com/docs
