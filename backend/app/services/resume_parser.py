"""Extract plain text from uploaded resume files."""

from __future__ import annotations

import io

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt"}
MAX_BYTES = 5 * 1024 * 1024


def extract_text(filename: str, content: bytes) -> str:
    lower_name = filename.lower()
    if not any(lower_name.endswith(ext) for ext in ALLOWED_EXTENSIONS):
        raise ValueError("Upload a PDF, DOCX, or TXT resume file.")

    if len(content) > MAX_BYTES:
        raise ValueError("Resume file is too large. Maximum size is 5 MB.")

    if lower_name.endswith(".txt"):
        return _decode_text(content)

    if lower_name.endswith(".pdf"):
        return _extract_pdf(content)

    if lower_name.endswith((".docx", ".doc")):
        return _extract_docx(content)

    raise ValueError("Unsupported resume format.")


def _decode_text(content: bytes) -> str:
    for encoding in ("utf-8", "utf-16", "latin-1"):
        try:
            text = content.decode(encoding).strip()
            if text:
                return text
        except UnicodeDecodeError:
            continue
    raise ValueError("Could not read the text file. Try saving it as UTF-8.")


def _extract_pdf(content: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as error:
        raise RuntimeError("PDF support is not installed on the server.") from error

    reader = PdfReader(io.BytesIO(content))
    pages = [page.extract_text() or "" for page in reader.pages]
    text = "\n".join(pages).strip()
    if len(text) < 40:
        raise ValueError("Could not extract enough text from the PDF. Try a text-based PDF.")
    return text


def _extract_docx(content: bytes) -> str:
    try:
        from docx import Document
    except ImportError as error:
        raise RuntimeError("DOCX support is not installed on the server.") from error

    document = Document(io.BytesIO(content))
    parts = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
    text = "\n".join(parts).strip()
    if len(text) < 40:
        raise ValueError("Could not extract enough text from the DOCX file.")
    return text
