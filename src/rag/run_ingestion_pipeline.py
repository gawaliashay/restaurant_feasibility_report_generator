
"""Run the complete RAG document ingestion workflow."""

from pathlib import Path

from src.configuration.config_loader import config_loader
from src.rag.ingestion.ingestion_pipeline import IngestionPipeline
from src.rag.vector_store.vector_store import get_vector_store


def run_ingestion_pipeline() -> None:
    """Ingest all configured sources into the vector store."""

    rag_sources = config_loader.get("rag_sources", {})

    local_pdfs = rag_sources.get("local_pdfs", [])
    websites = rag_sources.get("websites", [])
    online_pdfs = rag_sources.get("online_pdfs", [])

    # Validate configured sources before modifying the vector store.
    if not any((local_pdfs, websites, online_pdfs)):
        print("No ingestion sources configured. Nothing to ingest.")
        return

    # Check the existing vector store.
    store = get_vector_store()
    collection_info = store.get_collection_info()
    existing_points = collection_info.get("points", 0)

    # Ask before clearing existing vectors.
    if existing_points > 0:
        print(f"\nExisting collection contains {existing_points} points.")
        choice = input("Clear the collection and re-ingest all sources? (y/n): ")

        if choice.strip().lower() != "y":
            print("Ingestion cancelled.")
            return

        # Recreate the collection.
        get_vector_store(recreate=True)
        print("Existing collection cleared.")

    # Initialise the ingestion pipeline after any collection recreation.
    pipeline = IngestionPipeline()

    total_chunks = 0

    # Ingest local PDF files.
    for source in local_pdfs:
        file_path = source.get("path", "")
        print(f"\nIngesting local file: {file_path}")

        summary = pipeline.ingest_files([Path(file_path)])

        for result in summary.get("results", []):
            chunks = result.get("chunks", 0)
            total_chunks += chunks

            if result.get("status") == "success":
                print(f"Successfully ingested: {file_path} ({chunks} chunks)")
            else:
                print(f"Failed to ingest: {file_path}")
                print(f"Reason: {result.get('error', result.get('status'))}")

    # Ingest websites.
    for source in websites:
        url = source.get("url", "")
        print(f"\nIngesting website: {url}")

        result = pipeline.ingest_website(url)
        chunks = result.get("chunks", 0)
        total_chunks += chunks

        if result.get("status") == "success":
            print(f"Website ingestion completed: {url} ({chunks} chunks)")
        else:
            print(f"Website ingestion failed: {url}")
            print(f"Reason: {result.get('error', 'Unknown error')}")

    # Ingest online PDFs.
    for source in online_pdfs:
        url = source.get("url", "")
        print(f"\nIngesting online PDF: {url}")

        result = pipeline.ingest_online_pdf(url)
        chunks = result.get("chunks", 0)
        total_chunks += chunks

        if result.get("status") == "success":
            print(f"Online PDF ingestion completed: {url} ({chunks} chunks)")
        else:
            print(f"Online PDF ingestion failed: {url}")
            print(f"Reason: {result.get('error', 'Unknown error')}")

    print("\nIngestion workflow completed.")
    print(f"Total chunks processed: {total_chunks}")


if __name__ == "__main__":
    run_ingestion_pipeline()
