"""
pdf_parser.py
-------------
Responsible for one thing only: given raw PDF bytes, extract and return
all the text it contains.

We use PyMuPDF (imported as `fitz`) because it is fast, has no
external dependencies, and handles most real-world PDFs well.
"""

import fitz  # PyMuPDF


def extract_pdf_text(pdf_bytes: bytes) -> str:
    """
    Open a PDF from raw bytes and return all its text as a single string.

    Args:
        pdf_bytes: The raw binary content of the PDF file.

    Returns:
        A string containing all text found in the PDF.

    Raises:
        ValueError: If the PDF has no readable text (e.g. it is a pure
                    image scan with no OCR layer).
    """
    # fitz.open() can open a PDF directly from bytes.
    # We pass stream=pdf_bytes and filetype="pdf" so no file on disk is needed.
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        pages_text = []
        for page in doc:
            pages_text.append(page.get_text())

    full_text = "\n".join(pages_text).strip()

    if not full_text:
        raise ValueError(
            "No text could be extracted. The PDF may be a scanned image "
            "without an OCR text layer."
        )

    return full_text
