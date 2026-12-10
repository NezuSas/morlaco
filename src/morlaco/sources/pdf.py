"""Reads the text and tables of PDF files, the only format some sources publish."""

from __future__ import annotations

from collections.abc import Iterator

import pymupdf

# Without this, pymupdf prints a suggestion to install another package on every run.
if hasattr(pymupdf, "no_recommend_layout"):
    pymupdf.no_recommend_layout()


def open_pdf(content: bytes) -> pymupdf.Document:
    """The document, to be used in a `with` block."""
    return pymupdf.open(stream=content, filetype="pdf")


def pdf_text(content: bytes) -> str:
    """The text of every page."""
    with open_pdf(content) as document:
        return "\n".join(page.get_text() for page in document)


def pdf_tables(content: bytes) -> Iterator[list[list[str | None]]]:
    """The rows of each table, page by page."""
    with open_pdf(content) as document:
        for page in document:
            for table in page.find_tables().tables:
                yield table.extract()
