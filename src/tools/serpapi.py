# src/tools/serpapi.py

"""
Shared SerpAPI request helper for the google_local and google_trends tools.

Loads the connection settings, sends one request and turns every
failure into SerpApiError, so each tool only builds params and reads results.
"""

from functools import lru_cache
from typing import Any

import requests

from src.configuration.config_loader import config_loader
from src.logging_exception.logging.logger import logger


class SerpApiError(Exception):
    """SerpAPI could not return usable results."""


@lru_cache(maxsize=1)
def _get_config() -> dict[str, Any]:
    """Load and cache SerpAPI connection settings."""
    return config_loader.get("apis.serpapi", {})


def serpapi_request(params: dict[str, Any]) -> dict[str, Any]:
    """Send one SerpAPI search and return its JSON body.

    Raises SerpApiError for missing settings, network/HTTP errors,
    or an error reported by SerpAPI itself.
    """
    config = _get_config()
    api_key = config.get("api_key")
    endpoint = config.get("endpoint")
    if not api_key:
        raise SerpApiError("SerpAPI key is missing")
    if not endpoint:
        raise SerpApiError("SerpAPI endpoint is missing")

    logger.info("SerpAPI request", engine=params.get("engine"))
    try:
        response = requests.get(
            endpoint,
            params={**params, "api_key": api_key},
            timeout=config.get("timeout"),
        )
        response.raise_for_status()
        data = response.json()
    except requests.exceptions.RequestException as e:
        # HTTP errors include the full URL, and SerpAPI puts the key in the URL.
        message = str(e).replace(api_key, "***")
        logger.error("SerpAPI request failed", engine=params.get("engine"), error=message)
        raise SerpApiError(message) from None

    if not isinstance(data, dict):
        raise SerpApiError("Unexpected SerpAPI response")
    if data.get("error"):
        raise SerpApiError(str(data["error"]))
    return data
