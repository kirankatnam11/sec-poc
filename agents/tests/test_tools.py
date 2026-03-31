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

    def test_renders_monthly_volume_badge(self):
        """HTML report must include a volume badge when monthly_volume is present on a gap."""
        import json
        report = dict(self._MINIMAL_REPORT)
        report["gaps"] = [{
            "topic": "how to lower A1C",
            "query": "how to lower A1C",
            "source": "seeded",
            "stars_measure_code": "C09",
            "stars_measure_name": "Diabetes Care",
            "stars_weight": "High",
            "stars_weight_score": 3,
            "search_demand_score": 3,
            "demand_score": 3,
            "content_effort_score": 3,
            "content_effort_label": "Easy",
            "total_score": 9,
            "priority": 1,
            "monthly_volume": 12500,
            "recommended_content_type": "FAQ page",
            "why_this_gap_exists": "No article found.",
            "why_it_matters_clinically": "Clinical reason.",
            "why_it_matters_for_stars": "Stars reason.",
            "why_it_matters_for_members": "Member reason.",
            "recommended_action": "Write the article.",
        }]
        m = mock_open()
        with patch("builtins.open", m), patch("os.makedirs"):
            from agents.tools.report_tool import save_report
            save_report(self._mock_ctx(report))

        written = "".join(call.args[0] for call in m().write.call_args_list)
        assert "12,500/mo" in written
        assert "bvol" in written


class TestKeywordVolumeTool:
    """Unit tests for agents.tools.keyword_volume_tool"""

    def test_returns_empty_dict_without_credentials(self):
        """fetch_search_volumes must return {} when API key is absent."""
        with patch("agents.tools.keyword_volume_tool.settings") as mock_settings:
            mock_settings.keywords_everywhere_api_key = ""
            from agents.tools.keyword_volume_tool import fetch_search_volumes
            result = fetch_search_volumes(["how to lower A1C"])

        assert result == {}

    def test_returns_volume_map_on_success(self):
        """fetch_search_volumes must return a lowercase-keyed volume dict."""
        api_response = {"data": [
            {"keyword": "how to lower a1c", "vol": 5000},
            {"keyword": "mammogram coverage", "vol": 800},
        ]}
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = api_response

        with patch("agents.tools.keyword_volume_tool.settings") as mock_settings, \
             patch("agents.tools.keyword_volume_tool.requests.post", return_value=mock_resp):
            mock_settings.keywords_everywhere_api_key = "test-key-123"
            from agents.tools.keyword_volume_tool import fetch_search_volumes
            result = fetch_search_volumes(["how to lower A1C", "mammogram coverage"])

        assert result["how to lower a1c"] == 5000
        assert result["mammogram coverage"] == 800

    def test_returns_empty_dict_on_api_failure(self):
        """fetch_search_volumes must return {} (not raise) when the API call fails."""
        with patch("agents.tools.keyword_volume_tool.settings") as mock_settings, \
             patch("agents.tools.keyword_volume_tool.requests.post", side_effect=Exception("timeout")):
            mock_settings.keywords_everywhere_api_key = "test-key-123"
            from agents.tools.keyword_volume_tool import fetch_search_volumes
            result = fetch_search_volumes(["anything"])

        assert result == {}

    def test_enrich_signals_preserves_signal_type_scores_without_credentials(self):
        """enrich_signals_with_volumes must be a no-op when API key is not configured."""
        signals = [
            {"query": "how to lower A1C", "source": "seeded", "demand_score": 3},
            {"query": "glucose tips", "source": "people_also_ask", "demand_score": 2},
        ]
        with patch("agents.tools.keyword_volume_tool.settings") as mock_settings:
            mock_settings.keywords_everywhere_api_key = ""
            from agents.tools.keyword_volume_tool import enrich_signals_with_volumes
            result = enrich_signals_with_volumes(signals)

        assert result[0]["demand_score"] == 3
        assert result[1]["demand_score"] == 2
        assert "monthly_volume" not in result[0]

    def test_enrich_signals_updates_demand_score_from_volume(self):
        """enrich_signals_with_volumes must overwrite demand_score based on volume thresholds."""
        api_response = {"data": [
            {"keyword": "how to lower a1c", "vol": 12000},  # → score 3
            {"keyword": "glucose tips", "vol": 300},         # → score 2
            {"keyword": "obscure tip", "vol": 50},           # → score 1
        ]}
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = api_response

        signals = [
            {"query": "how to lower A1C", "source": "seeded", "demand_score": 3},
            {"query": "glucose tips", "source": "people_also_ask", "demand_score": 2},
            {"query": "obscure tip", "source": "related_search", "demand_score": 1},
        ]
        with patch("agents.tools.keyword_volume_tool.settings") as mock_settings, \
             patch("agents.tools.keyword_volume_tool.requests.post", return_value=mock_resp):
            mock_settings.keywords_everywhere_api_key = "test-key-123"
            mock_settings.volume_high_threshold = 1000
            mock_settings.volume_medium_threshold = 100
            from agents.tools.keyword_volume_tool import enrich_signals_with_volumes
            result = enrich_signals_with_volumes(signals)

        assert result[0]["demand_score"] == 3
        assert result[0]["monthly_volume"] == 12000
        assert result[1]["demand_score"] == 2
        assert result[1]["monthly_volume"] == 300
        assert result[2]["demand_score"] == 1
        assert result[2]["monthly_volume"] == 50
