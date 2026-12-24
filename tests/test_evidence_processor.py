"""
Unit tests for EvidenceProcessor.
"""

import os

import pytest
from src.workflow.research.evidence_processor import EvidenceProcessor


class TestEvidenceProcessor:
    """Test EvidenceProcessor functionality."""

    def test_process_empty_results(self):
        processor = EvidenceProcessor()
        result = processor.process("test_tool", "test_query", None)
        assert result == []

    def test_process_empty_list(self):
        processor = EvidenceProcessor()
        result = processor.process("test_tool", "test_query", [])
        assert result == []

    def test_process_single_result(self):
        processor = EvidenceProcessor()
        results = [{"title": "Test Title", "content": "Test content"}]
        result = processor.process("test_tool", "test_query", results)
        assert len(result) == 1
        assert result[0]["tool"] == "test_tool"
        assert result[0]["query"] == "test_query"
        assert result[0]["title"] == "Test Title"
        assert result[0]["content"] == "Test content"

    def test_process_multiple_results(self):
        processor = EvidenceProcessor()
        results = [
            {"title": "Title 1", "content": "Content 1"},
            {"title": "Title 2", "content": "Content 2"},
        ]
        result = processor.process("test_tool", "test_query", results)
        assert len(result) == 2
        assert result[0]["title"] == "Title 1"
        assert result[1]["title"] == "Title 2"

    def test_process_dict_result(self):
        processor = EvidenceProcessor()
        results = {"title": "Test Title", "content": "Test content"}
        result = processor.process("test_tool", "test_query", results)
        assert len(result) == 1
        assert result[0]["title"] == "Test Title"

    def test_process_with_extra_fields(self):
        processor = EvidenceProcessor()
        results = [
            {"title": "Test", "content": "Content", "rating": 4.5, "reviews": 100, "price": "₹200"}
        ]
        result = processor.process("test_tool", "test_query", results)
        assert len(result) == 1
        extra = result[0]["extra"]
        assert extra.get("rating") == 4.5
        assert extra.get("reviews") == 100
        assert extra.get("price") == "₹200"

    def test_process_with_metadata(self):
        processor = EvidenceProcessor()
        results = [
            {
                "title": "Test",
                "content": "Content",
                "metadata": {"document_name": "Test Document", "chunk_index": 3},
            }
        ]
        result = processor.process("test_tool", "test_query", results)
        assert len(result) == 1
        assert result[0]["source"] == "Test Document"
        extra = result[0]["extra"]
        assert extra.get("chunk_index") == 3

    def test_process_truncates_content(self):
        """Test content is truncated to max_text_per_result."""
        processor = EvidenceProcessor()
        long_content = "This is a long test content. " * 60
        results = [{"title": "Test", "content": long_content}]
        result = processor.process("test_tool", "test_query", results)
        # Content is cut to limits.max_text_per_result from configs.yaml
        assert len(result[0]["content"]) < len(long_content)

    def test_process_invalid_items_are_skipped(self):
        processor = EvidenceProcessor()
        results = [
            {"title": "Valid", "content": "Content"},
            "not a dict",
            {"invalid": "item"},
        ]
        result = processor.process("test_tool", "test_query", results)
        assert len(result) == 1
        assert result[0]["title"] == "Valid"

    def test_process_empty_content_handling(self):
        """Test items with empty content."""
        processor = EvidenceProcessor()
        results = [
            {"title": "Title 1", "content": "Content 1"},
            {"title": "Title 2", "content": ""},
            {"title": "Title 3", "content": "Content 3"},
        ]
        result = processor.process("test_tool", "test_query", results)
        # Should not crash, regardless of skipping behavior
        assert len(result) >= 1
        # At least Title 1 and Title 3 should be present
        titles = [item["title"] for item in result]
        assert "Title 1" in titles
        assert "Title 3" in titles

    def test_source_extraction_from_title(self):
        processor = EvidenceProcessor()
        results = [{"title": "Test Title", "content": "Content"}]
        result = processor.process("test_tool", "test_query", results)
        assert result[0]["source"] == "Test Title"

    def test_source_extraction_from_source_field(self):
        processor = EvidenceProcessor()
        results = [{"source": "Custom Source", "content": "Content"}]
        result = processor.process("test_tool", "test_query", results)
        assert result[0]["source"] == "Custom Source"

    def test_source_extraction_fallback_to_tool_name(self):
        processor = EvidenceProcessor()
        results = [{"content": "Content"}]
        result = processor.process("test_tool", "test_query", results)
        assert result[0]["source"] == "test_tool"

    def test_source_extraction_from_url(self):
        processor = EvidenceProcessor()
        results = [{"content": "Content", "url": "https://example.com"}]
        result = processor.process("test_tool", "test_query", results)
        assert result[0]["source"] == "example.com"

    def test_title_extraction(self):
        processor = EvidenceProcessor()
        results = [{"title": "Test Title", "content": "Content"}]
        result = processor.process("test_tool", "test_query", results)
        assert result[0]["title"] == "Test Title"

    def test_title_extraction_from_name(self):
        processor = EvidenceProcessor()
        results = [{"name": "Test Name", "content": "Content"}]
        result = processor.process("test_tool", "test_query", results)
        assert result[0]["title"] == "Test Name"

    def test_url_extraction(self):
        processor = EvidenceProcessor()
        results = [{"url": "https://example.com", "content": "Content"}]
        result = processor.process("test_tool", "test_query", results)
        assert result[0]["url"] == "https://example.com"

    def test_url_extraction_from_link(self):
        processor = EvidenceProcessor()
        results = [{"link": "https://example.com", "content": "Content"}]
        result = processor.process("test_tool", "test_query", results)
        assert result[0]["url"] == "https://example.com"

    def test_google_local_type_and_services_are_captured(self):
        processor = EvidenceProcessor()
        results = [{
            "title": "Bardello", "rating": 4.7, "reviews": 194, "price": "₹400–1,400",
            "type": "Restaurant",
            "service_options": {"dine_in": True, "live_music": True, "delivery": False},
        }]
        extra = processor.process("google_local", "q", results)[0]["extra"]
        assert extra["type"] == "Restaurant"
        assert extra["service_options"] == "dine-in, live-music"  # offered only, as words

    def test_open_closed_status_is_not_captured(self):
        processor = EvidenceProcessor()
        results = [{"title": "Windmill", "rating": 4.4, "hours": "Closed · Opens 11 AM"}]
        item = processor.process("google_local", "q", results)[0]
        assert "hours" not in item["extra"]
        assert "Closed" not in item["content"]

    def test_google_local_review_highlight_is_kept(self):
        processor = EvidenceProcessor()
        results = [{"title": "Khidaki Vada", "rating": 4.4, "reviews": 225,
                    "description": '"Amazing vada pav, with great price and value for money"'},
                   {"title": "La Sicilia", "rating": 4.5, "reviews": 900,
                    "description": "Rustic eatery serving Italian fare"}]  # Google's summary, not a review
        review, summary = processor.process("google_local", "q", results)
        assert review["extra"]["review_highlight"] == '"Amazing vada pav, with great price and value for money"'
        assert review["content"].count("Amazing vada pav") == 1  # not repeated in the evidence text
        assert "review_highlight" not in summary["extra"]

def test_every_search_survives_the_size_limit():
    """Real location run: 15 scored web results filled the budget and 2 of 3 Google Local searches were lost."""
    def items(tool, query, count, chars, score=None):
        extra = {"score": score} if score is not None else {}
        return [{"tool": tool, "query": query, "content": "x" * chars, "extra": extra} for _ in range(count)]

    evidence = (items("tavily_search", "traffic", 15, 300, score=0.8)
                + items("google_local", "colleges", 20, 200)
                + items("google_local", "malls", 20, 200)
                + items("google_local", "companies", 20, 200))

    kept = EvidenceProcessor.limit_by_chars(EvidenceProcessor.interleave_by_query(evidence), 6000)

    assert {item["query"] for item in kept} == {"traffic", "colleges", "malls", "companies"}


def test_shared_result_keeps_its_best_rank_when_interleaved_before_dedupe():
    """A chunk ranked 2nd by one search and 3rd by another must survive a 3-item budget."""
    item = lambda query, content, score: {"tool": "rag", "query": query, "source": "act.pdf", "title": "",
                                          "url": "", "content": content, "extra": {"score": score}}
    evidence = [item("A", "a1", 0.90), item("A", "a2", 0.80), item("A", "shared", 0.40),
                item("B", "b1", 0.95), item("B", "shared", 0.90)]
    kept = EvidenceProcessor.dedupe(EvidenceProcessor.interleave_by_query(evidence))[:3]
    assert [i["content"] for i in kept] == ["b1", "a1", "shared"]
