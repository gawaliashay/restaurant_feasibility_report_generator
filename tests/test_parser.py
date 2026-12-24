import fitz

from src.rag.parser import DocumentParser


def _pdf_with_table() -> bytes:
    """One page: a sentence, a ruled 3x2 table, then another sentence."""
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 60), "Thresholds:")
    rows = [("Category", "Turnover"), ("Registration", "Up to 1.5 crore"), ("State License", "Up to 50 crore")]
    for r, (label, value) in enumerate(rows):
        y = 80 + r * 20
        page.draw_rect(fitz.Rect(72, y, 222, y + 20))
        page.draw_rect(fitz.Rect(222, y, 372, y + 20))
        page.insert_text((76, y + 14), label)
        page.insert_text((226, y + 14), value)
    page.insert_text((72, 160), "These thresholds apply from 1 April 2026.")
    return doc.tobytes()


def test_table_rows_keep_label_and_value_together():
    """Plain extraction put 'Registration' next to the header; Markdown rows keep each label with its value."""
    text = DocumentParser().parse_from_bytes(_pdf_with_table(), "faq.pdf").content
    assert "|Registration|Up to 1.5 crore|" in text
    assert text.index("Thresholds:") < text.index("|Category|Turnover|") < text.index("These thresholds apply")
