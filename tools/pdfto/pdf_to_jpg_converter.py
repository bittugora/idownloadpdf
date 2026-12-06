import os
try:
    import pymupdf as fitz  # PyMuPDF >= 1.24
    from pymupdf import Matrix
    from pymupdf import Document as _FitzDocument
except ImportError:  # pragma: no cover - older PyMuPDF
    import fitz  # type: ignore
    from fitz import Matrix
    from fitz import Document as _FitzDocument
from PIL import Image
from io import BytesIO
import zipfile


MAX_RENDER_PAGES = 300
MAX_RENDER_PIXELS = 40_000_000  # ~40 MP per page: plenty for A3 at 200 dpi


def convert_pdf_to_jpg(pdf_content, output_folder, *, dpi=110, quality=85):
    """Render each PDF page to a JPEG.

    Hard limits on page count and rendered pixels keep a malicious or enormous
    document from exhausting server memory/disk. The caller owns the output
    folder and is expected to remove it after the files are served.
    """
    os.makedirs(output_folder, exist_ok=True)

    pdf_document = fitz.open("pdf", pdf_content)
    try:
        if pdf_document.page_count > MAX_RENDER_PAGES:
            raise ValueError(
                f"This PDF has {pdf_document.page_count} pages; the limit is {MAX_RENDER_PAGES}."
            )

        jpg_paths = []
        zoom = max(0.2, min(float(dpi) / 72.0, 4.0))
        matrix = fitz.Matrix(zoom, zoom)

        for page_number in range(pdf_document.page_count):
            page = pdf_document[page_number]
            pixmap = page.get_pixmap(matrix=matrix, alpha=False)
            if pixmap.width * pixmap.height > MAX_RENDER_PIXELS:
                raise ValueError("This page is too large to render safely.")

            img_index_str = f"{page_number + 1:03d}"
            img_path = os.path.join(output_folder, f"{img_index_str}.jpg")
            img = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            img.save(img_path, "JPEG", quality=quality, optimize=True)
            jpg_paths.append(img_path)

        return jpg_paths
    finally:
        pdf_document.close()


def clean_up_jpg_files(jpg_paths):
    """
    Delete the temporary JPG files created during the conversion process.

    :param jpg_paths: List of paths to JPG files.
    """
    for jpg_path in jpg_paths:
        os.remove(jpg_path)


def create_zip_archive(file_paths, zip_file_path):
    """
    Create a zip archive containing files specified by their paths.

    :param file_paths: List of file paths to be included in the zip archive.
    :param zip_file_path: Path to the output zip file.
    """
    with zipfile.ZipFile(zip_file_path, 'w') as zipf:
        for file_path in file_paths:
            zipf.write(file_path, os.path.basename(file_path))

            