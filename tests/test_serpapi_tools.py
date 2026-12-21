"""
Unit tests for the SerpAPI tools (google_local, google_trends).

requests.get and the SerpAPI settings are mocked: no network calls, no credits.
"""

from unittest.mock import MagicMock, patch

import pytest
import requests

from src.tools.google_local import google_local
from src.tools.google_trends import google_trends
from src.tools.serpapi import SerpApiError

CONFIG = {"api_key": "test-key", "endpoint": "https://serpapi.example/search", "timeout": 5}


def _response(json_body):
    response = MagicMock()
    response.json.return_value = json_body
    return response


@pytest.fixture
def config():
    with patch("src.tools.serpapi._get_config", return_value=dict(CONFIG)) as mock:
        yield mock


@pytest.fixture
def get():
    with patch("src.tools.serpapi.requests.get") as mock:
        yield mock


class TestGoogleLocal:
    def test_returns_local_results_and_sends_local_params(self, config, get):
        get.return_value = _response({"local_results": [{"title": "Cafe A"}]})

        result = google_local("restaurants", "Kothrud, Pune")

        assert result == [{"title": "Cafe A"}]
        params = get.call_args.kwargs["params"]
        assert params["engine"] == "google_local"
        assert params["location"] == "Kothrud, Pune"
        assert params["gl"] == "in"
        assert params["api_key"] == "test-key"

    def test_adds_google_maps_link_when_the_place_has_an_id(self, config, get):
        get.return_value = _response({"local_results": [{"title": "Cafe A", "place_id": "123"}, {"title": "Cafe B"}]})

        cafe_a, cafe_b = google_local("restaurants", "Kothrud, Pune")

        assert cafe_a["url"] == "https://www.google.com/maps?cid=123"
        assert "url" not in cafe_b

    def test_missing_key_fails_without_request(self, config, get):
        config.return_value = {**CONFIG, "api_key": ""}

        with pytest.raises(SerpApiError, match="key is missing"):
            google_local("restaurants", "Kothrud, Pune")
        get.assert_not_called()

    def test_error_reported_by_serpapi_fails(self, config, get):
        get.return_value = _response({"error": "Invalid location"})

        with pytest.raises(SerpApiError, match="Invalid location"):
            google_local("restaurants", "Nowhere")

    def test_network_error_fails(self, config, get):
        get.side_effect = requests.exceptions.Timeout("timed out")

        with pytest.raises(SerpApiError, match="timed out"):
            google_local("restaurants", "Kothrud, Pune")

        assert get.call_count == 2  # tried once more, then gave up

    def test_timeout_is_retried_once(self, config, get):
        get.side_effect = [requests.exceptions.Timeout("timed out"),
                           _response({"local_results": [{"title": "Cafe A"}]})]

        result = google_local("restaurants", "Kothrud, Pune")

        assert result == [{"title": "Cafe A"}]
        assert get.call_count == 2

    def test_api_key_is_hidden_in_errors(self, config, get):
        get.side_effect = requests.exceptions.HTTPError(
            "401 Client Error: Unauthorized for url: https://serpapi.example/search?api_key=test-key"
        )

        with pytest.raises(SerpApiError) as error:
            google_local("restaurants", "Kothrud, Pune")

        assert "test-key" not in str(error.value)
        assert "***" in str(error.value)


class TestGoogleTrends:
    def test_summarises_whole_period_per_term_for_india(self, config, get):
        scores = {"Jan": (40, 5), "Feb": (60, 7), "Mar": (80, 9), "Apr": (100, 11)}
        timeline = [
            {"date": month, "values": [
                {"query": "restaurants in pune", "extracted_value": pune},
                {"query": "kothrud restaurant", "extracted_value": kothrud},
            ]}
            for month, (pune, kothrud) in scores.items()
        ]
        get.return_value = _response({"interest_over_time": {"timeline_data": timeline}})

        pune, kothrud = google_trends("restaurants in pune,kothrud restaurant")

        assert get.call_args.kwargs["params"]["geo"] == "IN"
        assert pune["query"] == "restaurants in pune"
        assert "Jan to Apr" in pune["content"]
        assert "average 70, lowest 40, highest 100" in pune["content"]
        assert "First half averaged 50, second half 90" in pune["content"]
        assert "not a count" in pune["content"]
        assert "average 8, lowest 5, highest 11" in kothrud["content"]

    def test_unknown_response_shape_returns_no_rows(self, config, get):
        get.return_value = _response({"search_metadata": {}})

        assert google_trends("restaurants in pune") == []
