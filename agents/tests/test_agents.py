"""
Integration tests for agent definitions.

Verifies that each agent is correctly instantiated with the right ADK type,
name, tools, model, and output_key — without executing any live LLM or
tool calls.
"""

import pytest


class TestContentDiscoveryAgent:
    """Tests for agents.content_discovery.ContentDiscoveryAgent"""

    def test_is_llm_agent(self):
        from google.adk.agents import LlmAgent
        from agents.content_discovery import ContentDiscoveryAgent
        assert isinstance(ContentDiscoveryAgent, LlmAgent)

    def test_name(self):
        from agents.content_discovery import ContentDiscoveryAgent
        assert ContentDiscoveryAgent.name == "ContentDiscoveryAgent"

    def test_uses_gpt4_via_litellm(self):
        from google.adk.models.lite_llm import LiteLlm
        from agents.content_discovery import ContentDiscoveryAgent
        assert isinstance(ContentDiscoveryAgent.model, LiteLlm)
        assert ContentDiscoveryAgent.model.model == "openai/gpt-4o"

    def test_has_search_google_tool(self):
        from agents.content_discovery import ContentDiscoveryAgent
        from agents.tools.serpapi_tool import search_google_tool
        assert search_google_tool in ContentDiscoveryAgent.tools

    def test_has_no_playwright_dependency(self):
        """Playwright must not appear anywhere in the content_discovery module."""
        import agents.content_discovery as mod
        import inspect
        source = inspect.getsource(mod)
        assert "playwright" not in source.lower()

    def test_output_key_is_site_content(self):
        from agents.content_discovery import ContentDiscoveryAgent
        assert ContentDiscoveryAgent.output_key == "site_content"

    def test_instruction_uses_site_query(self):
        from agents.content_discovery import ContentDiscoveryAgent
        from agents.config.settings import settings
        # Instruction must contain whatever site_query is configured
        assert settings.site_query.split()[0] in ContentDiscoveryAgent.instruction


class TestSearchResearchAgent:
    """Tests for agents.search_research.SearchResearchAgent"""

    def test_is_llm_agent(self):
        from google.adk.agents import LlmAgent
        from agents.search_research import SearchResearchAgent
        assert isinstance(SearchResearchAgent, LlmAgent)

    def test_name(self):
        from agents.search_research import SearchResearchAgent
        assert SearchResearchAgent.name == "SearchResearchAgent"

    def test_uses_gpt4_via_litellm(self):
        from google.adk.models.lite_llm import LiteLlm
        from agents.search_research import SearchResearchAgent
        assert isinstance(SearchResearchAgent.model, LiteLlm)
        assert SearchResearchAgent.model.model == "openai/gpt-4o"

    def test_has_collect_member_searches_tool(self):
        """SearchResearchAgent must use the autonomous Python tool, not the raw SerpAPI tool."""
        from agents.search_research import SearchResearchAgent
        from agents.tools.search_research_tool import collect_member_searches_tool
        assert collect_member_searches_tool in SearchResearchAgent.tools

    def test_does_not_call_serpapi_directly(self):
        """SearchResearchAgent must not call search_google_tool directly (context explosion)."""
        from agents.search_research import SearchResearchAgent
        from agents.tools.serpapi_tool import search_google_tool
        assert search_google_tool not in SearchResearchAgent.tools


class TestGapAnalysisAgent:
    """Tests for agents.gap_analysis.GapAnalysisAgent"""

    def test_is_llm_agent(self):
        from google.adk.agents import LlmAgent
        from agents.gap_analysis import GapAnalysisAgent
        assert isinstance(GapAnalysisAgent, LlmAgent)

    def test_name(self):
        from agents.gap_analysis import GapAnalysisAgent
        assert GapAnalysisAgent.name == "GapAnalysisAgent"

    def test_uses_gpt4_via_litellm(self):
        from google.adk.models.lite_llm import LiteLlm
        from agents.gap_analysis import GapAnalysisAgent
        assert isinstance(GapAnalysisAgent.model, LiteLlm)
        assert GapAnalysisAgent.model.model == "openai/gpt-4o"

    def test_has_save_report_tool(self):
        from agents.gap_analysis import GapAnalysisAgent
        from agents.tools.report_tool import save_report_tool
        assert save_report_tool in GapAnalysisAgent.tools

    def test_has_analyze_gaps_tool(self):
        """GapAnalysisAgent must include the chunked analysis tool."""
        from agents.gap_analysis import GapAnalysisAgent
        from agents.tools.gap_analysis_tool import analyze_gaps_tool
        assert analyze_gaps_tool in GapAnalysisAgent.tools

    def test_no_search_tool(self):
        """GapAnalysisAgent does not call SerpAPI directly."""
        from agents.gap_analysis import GapAnalysisAgent
        from agents.tools.serpapi_tool import search_google_tool
        assert search_google_tool not in GapAnalysisAgent.tools

    def test_state_keys_read_by_tool_not_instruction(self):
        """Session state is read inside analyze_gaps_tool, not via instruction template vars."""
        from agents.gap_analysis import GapAnalysisAgent
        # Template vars are NOT in the instruction (tool reads state directly)
        assert "{site_content}" not in GapAnalysisAgent.instruction
        assert "{member_searches}" not in GapAnalysisAgent.instruction

    def test_stars_measures_used_in_gap_analysis_tool(self):
        """gap_analysis_tool must import and use STARS_MEASURES for its per-chunk prompts."""
        import agents.tools.gap_analysis_tool as tool_mod
        # STARS_MEASURES is imported and used to build _STARS_REF at module level
        assert hasattr(tool_mod, "STARS_MEASURES")
        assert hasattr(tool_mod, "_STARS_REF")
        # _STARS_REF must contain all measure codes
        from agents.config.stars_measures import STARS_MEASURES
        for code in STARS_MEASURES:
            assert code in tool_mod._STARS_REF


class TestOrchestratorAgent:
    """Tests for agents.orchestrator (root_agent)"""

    def test_is_sequential_agent(self):
        from google.adk.agents import SequentialAgent
        from agents.orchestrator import root_agent
        assert isinstance(root_agent, SequentialAgent)

    def test_name(self):
        from agents.orchestrator import root_agent
        assert root_agent.name == "OrchestratorAgent"

    def test_sub_agents_in_pipeline_order(self):
        """Sub-agents must run in order: discover → research → analyse."""
        from agents.orchestrator import root_agent
        names = [a.name for a in root_agent.sub_agents]
        assert names == ["ContentDiscoveryAgent", "SearchResearchAgent", "GapAnalysisAgent"]

    def test_root_agent_exported_from_package(self):
        """agents/__init__.py must export root_agent for adk web discovery."""
        import agents
        assert hasattr(agents, "root_agent")
        from agents.orchestrator import root_agent as expected
        assert agents.root_agent is expected


class TestNoPlaywrightAnywhere:
    """Playwright must have been fully removed from the project."""

    def test_tools_init_has_no_playwright(self):
        import agents.tools
        import inspect
        assert "playwright" not in inspect.getsource(agents.tools).lower()

    def test_requirements_has_no_playwright(self):
        with open("requirements.txt") as f:
            content = f.read()
        lines = [
            line.strip() for line in content.splitlines()
            if not line.strip().startswith("#") and line.strip()
        ]
        assert not any("playwright" in line.lower() for line in lines)
