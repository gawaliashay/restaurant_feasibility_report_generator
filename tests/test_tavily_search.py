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

    assert tavily_search("q") == [{"title": "A"}]


def test_error_returned_by_the_library_is_a_failure(client):
    client.invoke.return_value = {"error": ConnectionError("network down")}

    with pytest.raises(RuntimeError, match="network down"):
        tavily_search("q")


def test_nothing_found_is_an_empty_success(client):
    client.invoke.return_value = "No search results found for 'q'."

    assert tavily_search("q") == []
