"""Seed a ToolAttachment row for every catalogue tool.

Blog posts attach a ToolAttachment and the article renders its floating
"open tool" button from the catalogue. Creating the rows here means an editor
can pick any tool from the admin dropdown without touching the database shell.
"""

from django.db import migrations


TOOLS = [
    ("merge_pdf_view", "merge_pdf", "Merge PDF"),
    ("split_pdf_view", "split_pdf", "Split PDF"),
    ("organize_pdf_view", "organize_pdf", "Organize PDF"),
    ("remove_pdf_view", "remove_pdf", "Remove pages"),
    ("rotate_pdf_view", "rotate_pdf", "Rotate PDF"),
    ("crop_pdf_view", "crop_pdf", "Crop PDF"),
    ("scan_pdf_view", "scan_to_pdf", "Scan to PDF"),
    ("forms_pdf_view", "forms_pdf", "PDF forms"),
    ("compress_pdf_view", "compress_pdf", "Compress PDF"),
    ("repair_pdf_view", "repair_pdf", "Repair PDF"),
    ("linearize_pdf_view", "linearize_pdf", "Linearize PDF"),
    ("word_to_pdf_view", "word_to_pdf", "Word to PDF"),
    ("excel_to_pdf_view", "excel_to_pdf", "Excel to PDF"),
    ("powerpoint_to_pdf_view", "powerpoint_to_pdf", "PowerPoint to PDF"),
    ("odt_to_pdf_view", "odt_to_pdf", "ODT to PDF"),
    ("ods_to_pdf_view", "ods_to_pdf", "ODS to PDF"),
    ("odp_to_pdf_view", "odp_to_pdf", "ODP to PDF"),
    ("rtf_to_pdf_view", "rtf_to_pdf", "RTF to PDF"),
    ("image_to_pdf_view", "image_to_pdf", "Image to PDF"),
    ("tiff_to_pdf_view", "tiff_to_pdf", "TIFF to PDF"),
    ("html_to_pdf_view", "html_to_pdf", "HTML to PDF"),
    ("json_to_pdf_view", "json_to_pdf", "JSON to PDF"),
    ("xml_to_pdf_view", "xml_to_pdf", "XML to PDF"),
    ("base64_to_pdf_view", "base64_to_pdf", "Base64 to PDF"),
    ("pdf_to_word_view", "pdf_to_word", "PDF to Word"),
    ("pdf_to_excel_view", "pdf_to_excel", "PDF to Excel"),
    ("pdf_to_csv_view", "pdf_to_csv", "PDF to CSV"),
    ("pdf_to_pptx_view", "pdf_to_pptx", "PDF to PowerPoint"),
    ("pdf_to_image_view", "pdf_to_image", "PDF to JPG"),
    ("pdf_to_tiff_view", "pdf_to_tiff", "PDF to TIFF"),
    ("pdf_to_html_view", "pdf_to_html", "PDF to HTML"),
    ("pdf_to_json_view", "pdf_to_json", "PDF to JSON"),
    ("pdf_to_xml_view", "pdf_to_xml", "PDF to XML"),
    ("pdf_to_base64_view", "pdf_to_base64", "PDF to Base64"),
    ("odt_to_docx_view", "odt_to_docx", "ODT to DOCX"),
    ("docx_to_odt_view", "docx_to_odt", "DOCX to ODT"),
    ("ods_to_xlsx_view", "ods_to_xlsx", "ODS to XLSX"),
    ("xlsx_to_ods_view", "xlsx_to_ods", "XLSX to ODS"),
    ("odp_to_pptx_view", "odp_to_pptx", "ODP to PPTX"),
    ("pptx_to_odp_view", "pptx_to_odp", "PPTX to ODP"),
    ("rtf_to_docx_view", "rtf_to_docx", "RTF to DOCX"),
    ("docx_to_rtf_view", "docx_to_rtf", "DOCX to RTF"),
    ("edit_pdf_view", "edit_pdf", "Edit PDF"),
    ("protect_pdf_view", "protect_pdf", "Protect PDF"),
    ("unlock_pdf_view", "unlock_pdf", "Unlock PDF"),
    ("sanitize_pdf_view", "sanitize_pdf", "Sanitize PDF"),
    ("pdf_to_markdown_view", "pdf_to_markdown", "PDF to Markdown"),
    ("word_to_markdown_view", "word_to_markdown", "Word to Markdown"),
    ("powerpoint_to_markdown_view", "powerpoint_to_markdown", "PowerPoint to Markdown"),
    ("excel_to_markdown_view", "excel_to_markdown", "Excel to Markdown"),
    ("image_to_markdown_view", "image_to_markdown", "Image to Markdown"),
    ("audio_to_markdown_view", "audio_to_markdown", "Audio to Markdown"),
    ("html_to_markdown_view", "html_to_markdown", "HTML to Markdown"),
    ("text_to_markdown_view", "text_to_markdown", "Text to Markdown"),
    ("zip_to_markdown_view", "zip_to_markdown", "ZIP to Markdown"),
    ("epub_to_markdown_view", "epub_to_markdown", "EPUB to Markdown"),
    ("youtube_to_markdown_view", "youtube_to_markdown", "YouTube to Markdown"),
    ("word_counter_text_view", "word_counter_text", "Word counter"),
    ("lorem_ipsum_generator_view", "lorem_ipsum_generator", "Lorem Ipsum"),
    ("string_to_base64_view", "string_to_base64", "Text to Base64"),
]


def seed(apps, schema_editor):
    ToolAttachment = apps.get_model("tools", "ToolAttachment")
    for function_name, template_name, label in TOOLS:
        ToolAttachment.objects.get_or_create(
            function_name=function_name,
            defaults={"template_name": template_name, "body": f"<p>{label} tool page</p>"},
        )


def unseed(apps, schema_editor):
    ToolAttachment = apps.get_model("tools", "ToolAttachment")
    names = [row[0] for row in TOOLS]
    ToolAttachment.objects.filter(function_name__in=names).delete()


class Migration(migrations.Migration):
    dependencies = [("tools", "0011_remove_toolattachment_description")]
    operations = [migrations.RunPython(seed, unseed)]
