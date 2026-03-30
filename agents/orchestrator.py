"""
OrchestratorAgent — root agent that runs the full content gap pipeline.

Coordinates three sub-agents in strict sequence via ADK SequentialAgent:

  Step 1 — ContentDiscoveryAgent
      Runs SerpAPI site: queries to enumerate what the target site publishes.
      Stores results in session state as 'site_content'.

  Step 2 — SearchResearchAgent
      Runs SerpAPI member-health queries to capture what members search for.
      Stores results in session state as 'member_searches'.

  Step 3 — GapAnalysisAgent
      Reads both state keys, performs GPT-4 gap analysis scored against CMS
      Stars measures, and writes the final report to output/gap_report.md.

ADK SequentialAgent guarantees execution order and pipes session state between
steps automatically via the output_key set on each sub-agent.

Entry point for `adk web`: the module-level `root_agent` variable is discovered
by the ADK web server when it scans this package.
"""

import logging

from google.adk.agents import SequentialAgent

from agents.content_discovery import ContentDiscoveryAgent
from agents.search_research import SearchResearchAgent
from agents.gap_analysis import GapAnalysisAgent

logger = logging.getLogger(__name__)

root_agent = SequentialAgent(
    name="OrchestratorAgent",
    description=(
        "Runs the member content gap analysis pipeline end-to-end. "
        "Discovers existing health content on the target site via SerpAPI, "
        "researches real member search trends, then produces a prioritised "
        "gap report scored against CMS Stars ratings measures."
    ),
    sub_agents=[
        ContentDiscoveryAgent,
        SearchResearchAgent,
        GapAnalysisAgent,
    ],
)
