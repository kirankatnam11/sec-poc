"""
ContentDiscoveryAgent — discovers what health content the target site already publishes.

Responsibility (single):
    Use SerpAPI with a configurable site: search query to enumerate the target
    organisation's published health and wellness articles. Extracts title, URL,
    and a short description for each result. Stores output in ADK session state
    under the key "site_content" for GapAnalysisAgent to consume.

Architectural note:
    SerpAPI's site: operator surfaces Google-indexed pages without requiring a
    browser, making the pipeline headless and cloud-deployable with no extra
    dependencies.

Tool: search_google_tool (SerpAPI wrapper)
"""

import logging

from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm
from agents.tools.serpapi_tool import search_google_tool
from agents.config.settings import settings

logger = logging.getLogger(__name__)

# Derive the site: prefix from the configured query (e.g. "site:example.com")
# and use it to build topic-specific discovery queries.
_site_prefix = settings.site_query.split()[0]  # e.g. "site:example.com"

_TOPIC_QUERIES = [
    f"{_site_prefix} diabetes blood sugar management",
    f"{_site_prefix} blood pressure hypertension",
    f"{_site_prefix} cancer screening mammogram colonoscopy",
    f"{_site_prefix} medication adherence",
    f"{_site_prefix} preventive care Medicare wellness",
]

ContentDiscoveryAgent = LlmAgent(
    name="ContentDiscoveryAgent",
    description=(
        "Discovers what health and wellness content the target site has already "
        "published by running SerpAPI site: searches. Builds a structured list of "
        "existing articles to be used in gap analysis. Stores results as "
        "'site_content' in session state."
    ),
    model=LiteLlm(model="openai/gpt-4o"),
    tools=[search_google_tool],
    output_key="site_content",
    instruction=(
        "You are a content discovery agent. Do NOT ask the user any questions. "
        "Do NOT describe what you are going to do. "
        "Immediately start calling search_google — no preamble, no confirmation.\n\n"
        f"Base site query: '{settings.site_query}'\n"
        f"Maximum site: queries to run: {settings.max_site_queries}\n\n"
        "Additional topic queries to run (run as many as the limit allows):\n"
        + "\n".join(f"  - {q}" for q in _TOPIC_QUERIES)
        + "\n\n"
        "Execution steps — follow these NOW:\n"
        "1. Call search_google with the base site query.\n"
        "2. Call search_google with each topic query until you hit the query limit.\n"
        "3. Deduplicate results by URL.\n"
        "4. For each unique result, record: title, url, snippet.\n\n"
        "Output ONLY a raw JSON array (no prose, no markdown fences):\n"
        "[\n"
        "  {\"title\": \"...\", \"url\": \"...\", \"snippet\": \"...\"},\n"
        "  ...\n"
        "]\n\n"
        "Do not follow links. Do not include any PII or member-specific data."
    ),
)
