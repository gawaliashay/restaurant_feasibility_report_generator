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


# Only temporary network problems are worth a second try; a bad key or a bad request is not.
RETRY_ERRORS = (requests.exceptions.Timeout, requests.exceptions.ConnectionError)
MAX_ATTEMPTS = 2  # one retry: a slow SerpAPI reply often succeeds on the next try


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
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = requests.get(
                endpoint,
                params={**params, "api_key": api_key},
                timeout=config.get("timeout"),
            )
            response.raise_for_status()
            data = response.json()
            break
        except requests.exceptions.RequestException as e:
            if isinstance(e, RETRY_ERRORS) and attempt < MAX_ATTEMPTS:
                logger.warning("SerpAPI timed out or lost connection, retrying", engine=params.get("engine"))
                continue
            # HTTP errors include the full URL, and SerpAPI puts the key in the URL.
            message = str(e).replace(api_key, "***")
            logger.error("SerpAPI request failed", engine=params.get("engine"), error=message)
            raise SerpApiError(message) from None

    if not isinstance(data, dict):
        raise SerpApiError("Unexpected SerpAPI response")
    if data.get("error"):
        raise SerpApiError(str(data["error"]))
    return data
