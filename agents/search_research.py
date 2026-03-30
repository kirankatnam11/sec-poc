"""
SearchResearchAgent — collects member search signals via SerpAPI.

Responsibility (single):
    Call collect_member_searches_tool, which autonomously loops over seed
    queries, extracts three signal types (seeded/PAA/related), and writes
    the flat array to ADK session state under "member_searches".

The previous implementation had the LlmAgent call search_google in a loop,
causing conversation history to accumulate ~30k tokens after 10+ queries
and hitting the OpenAI TPM rate limit. This version keeps context tiny:
one tool call → one result → done.
"""

import logging

from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

from agents.tools.search_research_tool import collect_member_searches_tool

logger = logging.getLogger(__name__)

SearchResearchAgent = LlmAgent(
    name="SearchResearchAgent",
    description=(
        "Collects real Google search signals for Medicare Advantage member health "
        "topics using SerpAPI. Extracts seeded queries (demand_score 3), People Also "
        "Ask questions (demand_score 2), and related searches (demand_score 1). "
        "Stores a flat signal array as 'member_searches' in session state."
    ),
    model=LiteLlm(model="openai/gpt-4o"),
    tools=[collect_member_searches_tool],
    instruction=(
        "Do NOT ask questions. Do NOT describe what you are going to do.\n\n"
        "Call collect_member_searches() with no arguments.\n"
        "When it returns, confirm how many signals were collected."
    ),
)
