"""
Document parser for RAG: PDFs and web pages into plain text.
"""

import re
from pathlib import Path

import fitz
import requests
from bs4 import BeautifulSoup

from src.logging_exception.logger import logger
from src.rag.model_schema import ParsedDocument


class DocumentParser:
    """Read a PDF or a web page into clean text."""

    def parse(self, file_path: str | Path) -> ParsedDocument:
        """Read a local PDF with the same reader as downloaded PDFs (pypdf split words in the gazette PDFs)."""
        file_path = Path(file_path)
        logger.info(f"Parsing: {file_path.name}")
        return self.parse_from_bytes(file_path.read_bytes(), file_path.name)

    def parse_from_bytes(self, content: bytes, file_name: str) -> ParsedDocument:
        """Read a downloaded PDF."""
        with fitz.open(stream=content, filetype="pdf") as doc:
            text = "".join(self._page_text(page) for page in doc)
            pages = len(doc)

        return ParsedDocument(
            content=self._clean_content(text),
            metadata={"parser": "pymupdf", "pages": pages},
            file_name=file_name,
        )

    def parse_from_url(self, url: str) -> ParsedDocument:
        """Read a web page, without its scripts, styles and menus."""
        logger.info(f"Parsing URL: {url}")

        response = requests.get(url, timeout=30)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, "html.parser")
        for element in soup(["script", "style", "nav", "footer", "header"]):
            element.decompose()

        title = soup.title.get_text(strip=True) if soup.title else url
        text = soup.get_text(separator="\n", strip=True)

        return ParsedDocument(
            content=self._clean_content(text),
            metadata={"parser": "beautifulsoup", "url": url, "title": title},
            file_name=title[:50] + "...",
        )

    @staticmethod
    def _page_text(page: fitz.Page) -> str:
        """Page text with any table written as Markdown rows, in reading order.

        Plain extraction joins a table's cells into one line; the LLM then paired the FSSAI turnover labels one row off.
        """
        tables = page.find_tables().tables
        if not tables:
            return page.get_text()
        boxes = [fitz.Rect(t.bbox) for t in tables]
        items = [(b[1], b[4]) for b in page.get_text("blocks") if not any(fitz.Rect(b[:4]).intersects(r) for r in boxes)]
        items += [(t.bbox[1], t.to_markdown().replace("<br>", " ")) for t in tables]
        return "\n".join(text for _, text in sorted(items, key=lambda item: item[0]))

    @staticmethod
    def _clean_content(content: str) -> str:
        """Same line endings everywhere and at most one blank line in a row."""
        content = content.replace("\r\n", "\n")
        return re.sub(r"\n{3,}", "\n\n", content).strip()
