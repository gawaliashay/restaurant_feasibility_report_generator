"""
Unit tests for the RAG ingestion entry point (run_ingestion_pipeline).

Config, Qdrant and the ingestion pipeline are replaced with fakes,
so these tests make no network or paid API calls.
"""

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

import src.rag.run_ingestion_pipeline as ingestion_module

# Same shape as rag_sources in configs.yaml: each source is a block, not a plain string.
FAKE_SOURCES = {
    "local_pdfs": [{"path": "data/raw/handbook.pdf", "title": "Handbook"}],
    "websites": [{"url": "https://example.com/act", "title": "Act"}],
    "online_pdfs": [{"url": "https://example.com/law.pdf", "title": "Law"}],
}


@pytest.fixture
def fakes():
    """Swap config, Qdrant and the pipeline for fakes during one test."""
    store = MagicMock()
    store.get_collection_info.return_value = {"points": 0}  # empty store: no y/n prompt

    # Return values use the same format as the real IngestionPipeline.
    pipeline = MagicMock()
    pipeline.ingest_files.return_value = {
        "total_files": 1,
        "total_chunks": 10,
        "results": [{"file": "handbook.pdf", "status": "success", "chunks": 10}],
    }
    pipeline.ingest_website.return_value = {"url": "u", "status": "success", "chunks": 4}
    pipeline.ingest_online_pdf.return_value = {"url": "u", "status": "success", "chunks": 6}

    config = MagicMock()
    config.get.return_value = FAKE_SOURCES

    with patch.object(ingestion_module, "config_loader", config), \
         patch.object(ingestion_module, "get_vector_store", return_value=store) as get_store, \
         patch.object(ingestion_module, "IngestionPipeline", return_value=pipeline) as pipeline_cls:
        yield SimpleNamespace(
            config=config, store=store, get_store=get_store,
            pipeline=pipeline, pipeline_cls=pipeline_cls,
        )


class TestSourceHandling:
    def test_config_blocks_are_unpacked_to_path_and_urls(self, fakes):
        ingestion_module.run_ingestion_pipeline()

        fakes.pipeline.ingest_files.assert_called_once_with([Path("data/raw/handbook.pdf")])
        fakes.pipeline.ingest_website.assert_called_once_with("https://example.com/act")
        fakes.pipeline.ingest_online_pdf.assert_called_once_with("https://example.com/law.pdf")

    def test_successes_are_reported_and_chunks_totalled(self, fakes, capsys):
        ingestion_module.run_ingestion_pipeline()
        output = capsys.readouterr().out

        assert "Successfully ingested: data/raw/handbook.pdf (10 chunks)" in output
        assert "Website ingestion completed: https://example.com/act (4 chunks)" in output
        assert "Online PDF ingestion completed: https://example.com/law.pdf (6 chunks)" in output
        assert "Total chunks processed: 20" in output

    def test_failures_and_skips_are_reported_with_reason(self, fakes, capsys):
        fakes.pipeline.ingest_files.return_value = {
            "results": [{"file": "handbook.pdf", "status": "skipped"}],
        }
        fakes.pipeline.ingest_website.return_value = {
            "url": "u", "status": "failed", "error": "timeout",
        }

        ingestion_module.run_ingestion_pipeline()
        output = capsys.readouterr().out

        assert "Failed to ingest: data/raw/handbook.pdf" in output
        assert "Reason: skipped" in output
        assert "Website ingestion failed: https://example.com/act" in output
        assert "Reason: timeout" in output
        assert "Total chunks processed: 6" in output  # only the online PDF succeeded


class TestClearPrompt:
    def test_no_sources_configured_does_nothing(self, fakes, capsys):
        fakes.config.get.return_value = {}

        ingestion_module.run_ingestion_pipeline()

        assert "No ingestion sources configured" in capsys.readouterr().out
        fakes.get_store.assert_not_called()

    def test_answer_no_keeps_existing_data(self, fakes, capsys):
        fakes.store.get_collection_info.return_value = {"points": 3}

        with patch("builtins.input", return_value="n"):
            ingestion_module.run_ingestion_pipeline()

        assert "Ingestion cancelled." in capsys.readouterr().out
        fakes.get_store.assert_called_once_with()  # only the check, never recreate=True
        fakes.pipeline_cls.assert_not_called()

    def test_answer_yes_clears_then_ingests(self, fakes, capsys):
        fakes.store.get_collection_info.return_value = {"points": 3}

        with patch("builtins.input", return_value="y"):
            ingestion_module.run_ingestion_pipeline()

        fakes.get_store.assert_called_with(recreate=True)
        assert "Existing collection cleared." in capsys.readouterr().out
        fakes.pipeline.ingest_files.assert_called_once()

    def test_empty_store_ingests_without_asking(self, fakes):
        with patch("builtins.input") as fake_input:
            ingestion_module.run_ingestion_pipeline()

        fake_input.assert_not_called()
        fakes.pipeline.ingest_files.assert_called_once()
