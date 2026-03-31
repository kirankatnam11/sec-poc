"""
Search research tool — autonomous SerpAPI loop, no LLM involvement.

Architecture (mirrors analyze_gaps_tool pattern):
  1. Loops over _SEED_QUERIES directly in Python — no LLM orchestration.
  2. Calls search_google() directly (not via agent tool dispatch).
  3. Extracts all three signal types per query:
       seeded          → demand_score 3  (the seed itself, top URLs captured)
       people_also_ask → demand_score 2  (verified real member questions)
       related_search  → demand_score 1  (Google suggestions)
  4. Deduplicates by query text (case-insensitive).
  5. Enriches demand_score with real monthly search volumes via DataForSEO
     (if DATAFORSEO_LOGIN / DATAFORSEO_PASSWORD are set in .env).
     Falls back to signal-type scores silently when credentials are absent.
  6. Writes flat JSON array to ADK session state under "member_searches".

This keeps SearchResearchAgent context tiny: one tool call, one result.
The previous approach (LlmAgent looping over search_google tool calls) caused
the conversation history to accumulate ~30k tokens after 10+ queries.
"""

import json
import logging
import time

from google.adk.tools import FunctionTool
from google.adk.tools.tool_context import ToolContext

from agents.config.settings import settings
from agents.tools.serpapi_tool import search_google
from agents.tools.keyword_volume_tool import enrich_signals_with_volumes

logger = logging.getLogger(__name__)

# Seed queries aligned with CMS Stars health domains, phrased as members would.
# Each tuple: (query, stars_measure_code)
_SEED_QUERIES = [
    ("how to lower A1C naturally",                       "C09"),
    ("mammogram screening Medicare coverage",             "C01"),
    ("colonoscopy covered by Medicare",                   "C07"),
    ("how to control blood pressure without medication",  "C10"),
    ("medication adherence tips seniors",                 "D08"),
    ("statin side effects what to do",                    "D10"),
    ("diabetes management tips Medicare",                 "C09"),
    ("preventive care visits Medicare Advantage",         "None"),
    ("how to reduce HbA1c",                              "C09"),
    ("hypertension treatment options Medicare",           "C10"),
    ("breast cancer screening age guidelines",            "C01"),
    ("colorectal cancer screening options",               "C07"),
    ("heart disease medication adherence",                "D08"),
    ("cholesterol medication side effects seniors",       "D10"),
    ("blood sugar monitoring Medicare coverage",          "C09"),
]


def collect_member_searches(tool_context: ToolContext) -> dict:
    """
    Collect all member search signals by looping over seed queries in Python.

    For each seed query, calls SerpAPI once and extracts:
      - 1 seeded signal (demand_score=3)
      - N people_also_ask signals (demand_score=2)
      - N related_search signals (demand_score=1)

    Deduplicates across all seeds. Writes the flat array to
    tool_context.state["member_searches"] and returns a summary.

    Returns:
        dict: {"success": bool, "data": str (summary), "error": str|None}
    """
    seeds_to_run = _SEED_QUERIES[: settings.max_search_queries]
    print(f"[SearchResearch] Running {len(seeds_to_run)} seed queries...", flush=True)
    all_signals = []
    seen = set()

    def _add(entry: dict):
        key = entry["query"].lower().strip()
        if key not in seen:
            seen.add(key)
            all_signals.append(entry)

    for i, (seed_query, stars_measure) in enumerate(seeds_to_run):
        print(f"[SearchResearch] [{i + 1}/{len(seeds_to_run)}] {seed_query!r}", flush=True)
        logger.info(f"Searching [{i + 1}/{len(seeds_to_run)}]: {seed_query!r}")
        result = search_google(seed_query)

        if not result.get("success"):
            logger.warning(f"search_google failed for {seed_query!r}: {result.get('error')}")
            continue

        data = result["data"]
        top_urls = [r["link"] for r in data.get("organic_results", [])[:3]]

        # Type A — seeded
        _add({
            "query": seed_query,
            "source": "seeded",
            "original_seed": seed_query,
            "stars_measure": stars_measure,
            "demand_score": 3,
            "top_urls": top_urls,
        })

        # Type B — people_also_ask
        for question in data.get("people_also_ask", []):
            if question:
                _add({
                    "query": question,
                    "source": "people_also_ask",
                    "original_seed": seed_query,
                    "stars_measure": stars_measure,
                    "demand_score": 2,
                })

        # Type C — related_search
        for rel in data.get("related_searches", []):
            if rel:
                _add({
                    "query": rel,
                    "source": "related_search",
                    "original_seed": seed_query,
                    "stars_measure": stars_measure,
                    "demand_score": 1,
                })

        if i < len(seeds_to_run) - 1:
            time.sleep(0.5)

    seeded_count = sum(1 for s in all_signals if s["source"] == "seeded")
    paa_count = sum(1 for s in all_signals if s["source"] == "people_also_ask")
    related_count = sum(1 for s in all_signals if s["source"] == "related_search")

    status_line = (
        f"Collected {len(all_signals)} signals: "
        f"{seeded_count} seeded, {paa_count} PAA, {related_count} related"
    )
    print(f"[SearchResearch] {status_line}", flush=True)
    logger.info(status_line)

    # Enrich demand_score with real monthly volumes (no-op if DataForSEO not configured)
    all_signals = enrich_signals_with_volumes(all_signals)

    tool_context.state["member_searches"] = json.dumps(all_signals)

    summary = (
        f"Collected {len(all_signals)} member search signals from "
        f"{len(seeds_to_run)} seed queries: "
        f"{seeded_count} seeded, {paa_count} People Also Ask, {related_count} related searches."
    )
    return {"success": True, "data": summary, "error": None}


collect_member_searches_tool = FunctionTool(func=collect_member_searches)
