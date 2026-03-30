"""
Unit tests for agents/tools/serpapi_tool.py and agents/tools/report_tool.py.

All external calls (HTTP, file I/O) are mocked so tests run without
network access, real API keys, or a writable filesystem.
"""

import pytest
from unittest.mock import MagicMock, mock_open, patch


class TestSearchGoogle:
    """Unit tests for agents.tools.serpapi_tool.search_google"""

    def test_returns_success_structure(self):
        """search_google must return success=True with the expected data keys."""
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {
            "organic_results": [
                {"title": "How to Lower A1C", "link": "https://example.com", "snippet": "Tips..."}
            ],
            "related_searches": [{"query": "A1C normal range"}],
        }

        with patch("agents.tools.serpapi_tool.requests.get", return_value=mock_resp):
            from agents.tools.serpapi_tool import search_google
            result = search_google("how to lower A1C")

        assert result["success"] is True
        assert result["error"] is None
        assert result["data"]["query"] == "how to lower A1C"
        assert len(result["data"]["organic_results"]) == 1
        assert result["data"]["organic_results"][0]["title"] == "How to Lower A1C"
        assert "A1C normal range" in result["data"]["related_searches"]

    def test_returns_failure_on_network_error(self):
        """search_google must return success=False and error string on exception."""
        with patch("agents.tools.serpapi_tool.requests.get", side_effect=Exception("timeout")):
            from agents.tools.serpapi_tool import search_google
            result = search_google("mammogram")

        assert result["success"] is False
        assert result["data"] is None
        assert "timeout" in result["error"]

    def test_handles_empty_serpapi_response(self):
        """search_google must handle an empty SerpAPI payload without raising."""
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {}

        with patch("agents.tools.serpapi_tool.requests.get", return_value=mock_resp):
            from agents.tools.serpapi_tool import search_google
            result = search_google("obscure topic xyz")

        assert result["success"] is True
        assert result["data"]["organic_results"] == []
        assert result["data"]["related_searches"] == []

    def test_site_query_passes_through_unchanged(self):
        """search_google must forward a site: query string verbatim to SerpAPI."""
        captured_params = {}

        def fake_get(url, params, timeout):
            captured_params.update(params)
            mock_resp = MagicMock()
            mock_resp.raise_for_status = MagicMock()
            mock_resp.json.return_value = {}
            return mock_resp

        with patch("agents.tools.serpapi_tool.requests.get", side_effect=fake_get):
            from agents.tools.serpapi_tool import search_google
            search_google("site:example.com diabetes")

        assert captured_params["q"] == "site:example.com diabetes"

    def test_never_raises_exception(self):
        """search_google must never raise — always return the error dict instead."""
        with patch("agents.tools.serpapi_tool.requests.get", side_effect=RuntimeError("boom")):
            from agents.tools.serpapi_tool import search_google
            result = search_google("anything")  # must not raise

        assert result["success"] is False


class TestSaveReport:
    """Unit tests for agents.tools.report_tool.save_report"""

    _MINIMAL_REPORT = {
        "executive_summary": "Test summary.",
        "high_weight_stars_measures_affected": 1,
        "quick_win": {"topic": "test topic", "reason": "high impact", "first_step": "do it"},
        "site_articles_analyzed": 5,
        "search_queries_run": 10,
        "gaps": [],
    }

    def _mock_ctx(self, report_dict=None):
        import json
        ctx = MagicMock()
        payload = report_dict if report_dict is not None else self._MINIMAL_REPORT
        ctx.state = {"gap_report_json": json.dumps(payload)}
        return ctx

    def test_returns_success_structure(self):
        """save_report must return success=True with a status string."""
        m = mock_open()
        with patch("builtins.open", m), patch("os.makedirs"):
            from agents.tools.report_tool import save_report
            result = save_report(self._mock_ctx())

        assert result["success"] is True
        assert result["error"] is None
        assert isinstance(result["data"], str)

    def test_writes_html_content(self):
        """save_report must write HTML (not empty) to the configured output path."""
        m = mock_open()
        with patch("builtins.open", m), patch("os.makedirs"):
            from agents.tools.report_tool import save_report
            save_report(self._mock_ctx())

        written = "".join(call.args[0] for call in m().write.call_args_list)
        assert "<!DOCTYPE html>" in written
        assert "<title>" in written

    def test_returns_failure_when_state_missing(self):
        """save_report must return success=False when gap_report_json not in state."""
        ctx = MagicMock()
        ctx.state = {}
        from agents.tools.report_tool import save_report
        result = save_report(ctx)

        assert result["success"] is False
        assert result["data"] is None

    def test_returns_failure_on_io_error(self):
        """save_report must return success=False when the file write raises."""
        with patch("builtins.open", side_effect=OSError("permission denied")), \
             patch("os.makedirs"):
            from agents.tools.report_tool import save_report
            result = save_report(self._mock_ctx())

        assert result["success"] is False
        assert result["data"] is None
        assert "permission denied" in result["error"]

    def test_never_raises_exception(self):
        """save_report must never raise — always return the error dict instead."""
        with patch("builtins.open", side_effect=Exception("disk full")), \
             patch("os.makedirs"):
            from agents.tools.report_tool import save_report
            result = save_report(self._mock_ctx())

        assert result["success"] is False
