"""RAG dataclasses: parsed documents and chunks for ingestion."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ParsedDocument:
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)
    file_name: str = ""


@dataclass
class DocumentChunk:
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"text": self.text, "metadata": self.metadata}
