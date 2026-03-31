"""
Centralised configuration loaded from .env via pydantic-settings.

All other modules must import `settings` from here.
Never import os.environ directly anywhere in the project.

load_dotenv() is called first so that os.environ is populated for LiteLLM,
which reads OPENAI_API_KEY directly from the environment.
"""

from dotenv import load_dotenv

load_dotenv()  # populate os.environ before pydantic reads it (required by LiteLLM)

from pydantic_settings import BaseSettings  # noqa: E402


class Settings(BaseSettings):
    # Required — no defaults; startup fails fast if missing
    openai_api_key: str
    serpapi_api_key: str

    # Display name for the target organisation — used in LLM prompts and the HTML report.
    org_name: str = "Medicare Advantage Health Plan"

    # SerpAPI site: query used by ContentDiscoveryAgent to enumerate target site content.
    # Architectural note: Playwright was removed in favour of this approach so the
    # POC has zero browser dependencies and runs in any CI/cloud environment.
    # Override in .env — e.g. SITE_QUERY=site:example.com health wellness member
    site_query: str = "site:example.com health wellness member"

    # How many SerpAPI pages to pull for target site content discovery (10 results/call)
    max_site_queries: int = 5

    # How many member-search topic queries to run via SerpAPI
    max_search_queries: int = 20

    # Where the final gap report is written (relative to CWD = project root)
    output_path: str = ".output/gap_report.html"

    # Number of member search queries to analyse per LLM call in GapAnalysisAgent.
    # Lower values reduce tokens-per-minute consumption at the cost of more API calls.
    gap_analysis_chunk_size: int = 5

    # Keywords Everywhere — optional, enables real monthly search volumes.
    # Leave blank to fall back to signal-type demand scores (seeded=3, PAA=2, related=1).
    # Sign up at keywordseverywhere.com (accepts Gmail) — $10 for 100,000 credits (~500 full runs).
    keywords_everywhere_api_key: str = ""

    # Monthly search volume thresholds for demand_score mapping (Medicare Advantage niche).
    # Volumes are lower than general health search — seniors are a narrower audience.
    volume_high_threshold: int = 1000    # ≥1000/mo → demand_score 3
    volume_medium_threshold: int = 100   # 100–999/mo → demand_score 2
                                         # <100/mo    → demand_score 1

    class Config:
        env_file = ".env"


settings = Settings()
