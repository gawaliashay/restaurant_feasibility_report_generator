"""
Unit tests for the Tavily tool (client mocked: no network calls, no credits).
"""

from unittest.mock import patch

import pytest

from src.tools.tavily_search import tavily_search


@pytest.fixture
def client():
    with patch("src.tools.tavily_search._get_client") as mock:
        yield mock.return_value


def test_returns_results(client):
    client.invoke.return_value = {"results": [{"title": "A"}]}

    assert tavily_search("q") == {"tool": "tavily_search", "status": "success", "data": [{"title": "A"}], "error": None}


def test_error_returned_by_the_library_is_a_failure(client):
    client.invoke.return_value = {"error": ConnectionError("network down")}

    result = tavily_search("q")

    assert result["status"] == "failed"
    assert result["error"] == "network down"


def test_nothing_found_is_an_empty_success(client):
    client.invoke.return_value = "No search results found for 'q'."

    result = tavily_search("q")

    assert result["status"] == "success"
    assert result["data"] == []
