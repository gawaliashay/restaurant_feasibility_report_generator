# src/common/model_loader.py

"""Create the chat model and the embedding model from configs.yaml."""

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from langchain_openai import OpenAIEmbeddings

from src.configuration.config_loader import config_loader
from src.logging_exception.logger import logger


def get_llm() -> BaseChatModel:
    """Chat model that writes the report sections; "provider:model" in configs.yaml picks both."""
    config = config_loader.get("models.llm")
    logger.info("Loaded LLM", model=config["model"], max_tokens=config["max_tokens"])
    return init_chat_model(config["model"], temperature=config["temperature"], max_tokens=config["max_tokens"])


def get_embeddings() -> OpenAIEmbeddings:
    """Embedding model for ingestion and search (must match the vectors stored in Qdrant)."""
    config = config_loader.get("rag_embeddings")
    logger.info("Loaded embedding model", model=config["model_name"])
    return OpenAIEmbeddings(model=config["model_name"], api_key=config["api_key"])
