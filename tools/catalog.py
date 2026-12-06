"""Single source of truth for the OpenLovePDF tool catalogue.

The catalogue powers the home page, the all-tools directory, the navbar, the
sitemap, the blog "open this tool" button and the admin tool attachments. Add a
tool here once and every surface picks it up.

``template`` matches ``ToolAttachment.template_name`` in the database so an
existing blog post attachment resolves to a catalogue entry (used for its
human label and URL, never to re-render the tool page inside an article).
"""

from __future__ import annotations

from dataclasses import dataclass, field

CATEGORIES = [
    ("organize", "Organize PDF", "Merge, split, reorder and clean up pages"),
    ("optimize", "Optimize PDF", "Compress and repair files without quality loss"),
    ("to-pdf", "Convert to PDF", "Word, Excel, images, HTML and more to PDF"),
    ("from-pdf", "Convert from PDF", "PDF to Word, Excel, images and data"),
    ("office", "Office converters", "Convert between DOCX, ODT, XLSX, ODS and friends"),
    ("edit", "Edit & sign", "Crop, annotate, number pages and fill forms"),
    ("security", "Security", "Protect, unlock and sanitise documents"),
    ("markdown", "Markdown & AI", "Turn anything into clean Markdown for LLMs"),
    ("utilities", "Utilities", "Everyday text helpers"),
]
CATEGORY_LABELS = {slug: label for slug, label, _ in CATEGORIES}
CATEGORY_DESCRIPTIONS = {slug: desc for slug, _label, desc in CATEGORIES}


@dataclass(frozen=True)
class Tool:
    slug: str  # Django URL name inside the tools namespace
    label: str
    category: str
    description: str
    template: str = ""  # ToolAttachment.template_name
    badge: str = "PDF"
    accepts: str = ""
    popular: bool = False
    keywords: tuple[str, ...] = field(default_factory=tuple)

    @property
    def url_name(self) -> str:
        return f"tools:{self.slug}"


TOOLS: list[Tool] = [
    # ---------------------------------------------------------------- organize
    Tool("merge_pdf", "Merge PDF", "organize", "Combine PDFs in the order you want with a simple drag-and-drop list.", "merge_pdf", "MRG", ".pdf", popular=True),
    Tool("split_pdf", "Split PDF", "organize", "Split a PDF by page ranges, fixed chunks or extract selected pages.", "split_pdf", "SPL", ".pdf", popular=True),
    Tool("organize_pdf", "Organize PDF", "organize", "Reorder, duplicate, rotate and delete pages visually.", "organize_pdf", "ORG", ".pdf"),
    Tool("remove_pdf", "Remove pages", "organize", "Delete unwanted pages from a PDF in seconds.", "remove_pdf", "DEL", ".pdf"),
    Tool("rotate_pdf", "Rotate PDF", "organize", "Rotate all pages or just the ones you choose.", "rotate_pdf", "ROT", ".pdf"),
    Tool("crop_pdf", "Crop PDF", "organize", "Trim margins and whitespace to focus on the content.", "crop_pdf", "CRP", ".pdf"),
    Tool("scan_pdf", "Scan to PDF", "organize", "Turn camera photos of documents into a clean PDF.", "scan_to_pdf", "SCN", ".jpg,.png"),
    Tool("forms_pdf", "PDF forms", "organize", "Fill in PDF forms and export a flattened copy.", "forms_pdf", "FRM", ".pdf"),
    # ---------------------------------------------------------------- optimize
    Tool("compress_pdf", "Compress PDF", "optimize", "Shrink PDF size with quality presets for web, email or print.", "compress_pdf", "OPT", ".pdf", popular=True),
    Tool("repair_pdf", "Repair PDF", "optimize", "Rebuild damaged or unreadable PDFs and recover every page that still exists.", "repair_pdf", "FIX", ".pdf"),
    Tool("linearize_pdf", "Linearize PDF", "optimize", "Rewrite a PDF for fast web view so the first page appears immediately.", "linearize_pdf", "LIN", ".pdf"),
    # ----------------------------------------------------------------- to-pdf
    Tool("word_to_pdf", "Word to PDF", "to-pdf", "Convert DOC and DOCX files to faithful PDFs.", "word_to_pdf", "DOC", ".doc,.docx", popular=True),
    Tool("excel_to_pdf", "Excel to PDF", "to-pdf", "Turn spreadsheets into clean, print-ready PDFs.", "excel_to_pdf", "XLS", ".xls,.xlsx"),
    Tool("powerpoint_to_pdf", "PowerPoint to PDF", "to-pdf", "Convert PPT and PPTX slides to PDF.", "powerpoint_to_pdf", "PPT", ".ppt,.pptx"),
    Tool("odt_to_pdf", "ODT to PDF", "to-pdf", "OpenDocument text documents to PDF.", "odt_to_pdf", "ODT", ".odt"),
    Tool("ods_to_pdf", "ODS to PDF", "to-pdf", "OpenDocument spreadsheets to PDF.", "ods_to_pdf", "ODS", ".ods"),
    Tool("odp_to_pdf", "ODP to PDF", "to-pdf", "OpenDocument presentations to PDF.", "odp_to_pdf", "ODP", ".odp"),
    Tool("rtf_to_pdf", "RTF to PDF", "to-pdf", "Rich Text Format documents to PDF.", "rtf_to_pdf", "RTF", ".rtf"),
    Tool("image_to_pdf", "Image to PDF", "to-pdf", "Combine JPG, PNG, WebP and other images into one PDF.", "image_to_pdf", "IMG", ".jpg,.png,.webp", popular=True),
    Tool("tiff_to_pdf", "TIFF to PDF", "to-pdf", "Convert multi-page TIFF scans into a PDF.", "tiff_to_pdf", "TIF", ".tif,.tiff"),
    Tool("html_to_pdf", "HTML to PDF", "to-pdf", "Render a web page or an HTML file to PDF.", "html_to_pdf", "HTM", ".html,.htm,.url"),
    Tool("json_to_pdf", "JSON to PDF", "to-pdf", "Format JSON data as a readable PDF document.", "json_to_pdf", "JSN", ".json"),
    Tool("xml_to_pdf", "XML to PDF", "to-pdf", "Format XML data as a readable PDF document.", "xml_to_pdf", "XML", ".xml"),
    Tool("base64_to_pdf", "Base64 to PDF", "to-pdf", "Decode base64 text back into a PDF file.", "base64_to_pdf", "B64", ".txt"),
    # --------------------------------------------------------------- from-pdf
    Tool("pdf_to_word", "PDF to Word", "from-pdf", "Convert PDFs to editable DOCX documents.", "pdf_to_word", "DOC", ".pdf", popular=True),
    Tool("pdf_to_excel", "PDF to Excel", "from-pdf", "Extract tables from PDFs into XLSX workbooks.", "pdf_to_excel", "XLS", ".pdf"),
    Tool("pdf_to_csv", "PDF to CSV", "from-pdf", "Extract tables from PDFs into CSV files.", "pdf_to_csv", "CSV", ".pdf"),
    Tool("pdf_to_pptx", "PDF to PowerPoint", "from-pdf", "Turn PDF pages into editable PPTX slides.", "pdf_to_pptx", "PPT", ".pdf"),
    Tool("pdf_to_image", "PDF to JPG", "from-pdf", "Export PDF pages as JPG or PNG images.", "pdf_to_image", "JPG", ".pdf", popular=True),
    Tool("pdf_to_tiff", "PDF to TIFF", "from-pdf", "Export PDF pages as TIFF images.", "pdf_to_tiff", "TIF", ".pdf"),
    Tool("pdf_to_html", "PDF to HTML", "from-pdf", "Convert a PDF into a browsable HTML page.", "pdf_to_html", "HTM", ".pdf"),
    Tool("pdf_to_json", "PDF to JSON", "from-pdf", "Structured JSON of text, pages and metadata.", "pdf_to_json", "JSN", ".pdf"),
    Tool("pdf_to_xml", "PDF to XML", "from-pdf", "Structured XML of the document content.", "pdf_to_xml", "XML", ".pdf"),
    Tool("pdf_to_base64", "PDF to Base64", "from-pdf", "Encode a PDF as base64 text for APIs.", "pdf_to_base64", "B64", ".pdf"),
    # ------------------------------------------------------------------ office
    Tool("odt_to_docx", "ODT to DOCX", "office", "Convert OpenDocument text to Word format.", "odt_to_docx", "ODT", ".odt"),
    Tool("docx_to_odt", "DOCX to ODT", "office", "Convert Word documents to OpenDocument text.", "docx_to_odt", "DOC", ".docx"),
    Tool("ods_to_xlsx", "ODS to XLSX", "office", "Convert OpenDocument sheets to Excel.", "ods_to_xlsx", "ODS", ".ods"),
    Tool("xlsx_to_ods", "XLSX to ODS", "office", "Convert Excel workbooks to OpenDocument sheets.", "xlsx_to_ods", "XLS", ".xlsx"),
    Tool("odp_to_pptx", "ODP to PPTX", "office", "Convert OpenDocument slides to PowerPoint.", "odp_to_pptx", "ODP", ".odp"),
    Tool("pptx_to_odp", "PPTX to ODP", "office", "Convert PowerPoint slides to OpenDocument.", "pptx_to_odp", "PPT", ".pptx"),
    Tool("rtf_to_docx", "RTF to DOCX", "office", "Convert Rich Text Format to Word.", "rtf_to_docx", "RTF", ".rtf"),
    Tool("docx_to_rtf", "DOCX to RTF", "office", "Convert Word documents to RTF.", "docx_to_rtf", "DOC", ".docx"),
    # -------------------------------------------------------------------- edit
    Tool("edit_pdf", "Edit PDF", "edit", "Add text, shapes, highlights and annotations.", "edit_pdf", "EDT", ".pdf"),
    # ---------------------------------------------------------------- security
    Tool("protect_pdf", "Protect PDF", "security", "Add strong AES encryption and permissions.", "protect_pdf", "LCK", ".pdf"),
    Tool("unlock_pdf", "Unlock PDF", "security", "Remove a password from a PDF you own.", "unlock_pdf", "UNL", ".pdf"),
    Tool("sanitize_pdf", "Sanitize PDF", "security", "Strip JavaScript, embedded files, XFA scripts and hidden metadata before sharing.", "sanitize_pdf", "SAF", ".pdf"),
    # ---------------------------------------------------------------- markdown
    Tool("pdf_to_markdown", "PDF to Markdown", "markdown", "Clean Markdown with headings, lists and tables for LLMs.", "pdf_to_markdown", "MD", ".pdf", popular=True),
    Tool("word_to_markdown", "Word to Markdown", "markdown", "DOCX to clean Markdown.", "word_to_markdown", "DOC", ".docx"),
    Tool("powerpoint_to_markdown", "PowerPoint to Markdown", "markdown", "PPTX to Markdown with slide structure.", "powerpoint_to_markdown", "PPT", ".pptx"),
    Tool("excel_to_markdown", "Excel to Markdown", "markdown", "Spreadsheets to Markdown tables.", "excel_to_markdown", "XLS", ".xlsx"),
    Tool("image_to_markdown", "Image to Markdown", "markdown", "OCR images into Markdown text.", "image_to_markdown", "IMG", ".jpg,.png"),
    Tool("audio_to_markdown", "Audio to Markdown", "markdown", "Transcribe audio into Markdown notes.", "audio_to_markdown", "AUD", ".mp3,.wav"),
    Tool("html_to_markdown", "HTML to Markdown", "markdown", "Convert web pages and HTML files to Markdown.", "html_to_markdown", "HTM", ".html"),
    Tool("text_to_markdown", "Text to Markdown", "markdown", "Tidy plain text, CSV, JSON or XML into Markdown.", "text_to_markdown", "TXT", ".txt,.csv"),
    Tool("zip_to_markdown", "ZIP to Markdown", "markdown", "Convert every document inside a ZIP archive.", "zip_to_markdown", "ZIP", ".zip"),
    Tool("epub_to_markdown", "EPUB to Markdown", "markdown", "Turn ebooks into Markdown chapters.", "epub_to_markdown", "EPB", ".epub"),
    Tool("youtube_to_markdown", "YouTube to Markdown", "markdown", "Turn a video transcript into Markdown.", "youtube_to_markdown", "YT", ".url"),
    # --------------------------------------------------------------- utilities
    Tool("word_counter_text", "Word counter", "utilities", "Count words, characters and reading time.", "word_counter_text", "CNT", ".txt"),
    Tool("lorem_ipsum_generator", "Lorem Ipsum", "utilities", "Generate placeholder paragraphs for mockups.", "lorem_ipsum_generator", "LOR", "—"),
    Tool("string_to_base64", "Text to Base64", "utilities", "Encode or decode base64 text instantly.", "string_to_base64", "B64", ".txt"),
]

TOOLS_BY_SLUG = {tool.slug: tool for tool in TOOLS}
TOOLS_BY_TEMPLATE = {tool.template: tool for tool in TOOLS if tool.template}
POPULAR_TOOLS = [tool for tool in TOOLS if tool.popular]


def tools_by_category() -> list[tuple[str, str, str, list[Tool]]]:
    grouped: list[tuple[str, str, str, list[Tool]]] = []
    for slug, label, description in CATEGORIES:
        items = [tool for tool in TOOLS if tool.category == slug]
        if items:
            grouped.append((slug, label, description, items))
    return grouped


def tool_for_template(template_name: str) -> Tool | None:
    """Resolve a ToolAttachment template to a catalogue entry.

    Export attachments use names like ``merge_pdf_include``; fall back to the
    base name so older records keep working.
    """
    if not template_name:
        return None
    name = template_name.strip()
    if name in TOOLS_BY_TEMPLATE:
        return TOOLS_BY_TEMPLATE[name]
    for suffix in ("_include", "_view", "_tool"):
        if name.endswith(suffix):
            candidate = name[: -len(suffix)]
            if candidate in TOOLS_BY_TEMPLATE:
                return TOOLS_BY_TEMPLATE[candidate]
    return TOOLS_BY_SLUG.get(name)
