import pymupdf


class PDFValidationError(ValueError):
    pass


def extract_pdf_text(file_bytes: bytes) -> tuple[str, int]:
    """Extract text from a valid, non-password-protected PDF."""
    if not file_bytes.startswith(b"%PDF-"):
        raise PDFValidationError("The uploaded file is not a valid PDF.")

    try:
        document = pymupdf.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise PDFValidationError("The uploaded PDF could not be read.") from exc

    try:
        if document.needs_pass:
            raise PDFValidationError(
                "Password-protected PDFs are not supported."
            )

        extracted_text = "\n".join(
            page.get_text() for page in document
        ).strip()
        page_count = document.page_count
    finally:
        document.close()

    if not extracted_text:
        raise PDFValidationError(
            "The PDF does not contain extractable text."
        )

    return extracted_text, page_count
