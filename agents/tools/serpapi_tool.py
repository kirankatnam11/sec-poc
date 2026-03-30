"""
SerpAPI wrapper exposed as an ADK FunctionTool.

This is the single external-data tool for the entire pipeline.
It is used by two different agents with different query strategies:

  ContentDiscoveryAgent  — queries like "site:example.com health wellness"
                           to enumerate what the target site already publishes.
  SearchResearchAgent    — queries like "how to lower A1C Medicare"
                           to surface what members are searching for.

The tool is intentionally query-agnostic: the agent decides the query string.
"""

import logging

import requests

from google.adk.tools import FunctionTool
from agents.config.settings import settings

logger = logging.getLogger(__name__)

_SERPAPI_ENDPOINT = "https://serpapi.com/search"


def search_google(query: str, num_results: int = 10) -> dict:
    """
    Run a Google search via SerpAPI and return organic results and related queries.

    Args:
        query: The search query string (e.g. "site:example.com diabetes" or
               "how to lower A1C naturally Medicare").
        num_results: Number of organic results to request (max 10 per SerpAPI free tier).

    Returns:
        dict with keys:
            success (bool): True if the call succeeded.
            data (dict | None): On success, contains:
                query (str): The query that was run.
                organic_results (list[dict]): Each item has title, link, snippet.
                related_searches (list[str]): Related query strings from Google.
            error (str | None): Error message if success is False.
    """
    try:
        params = {
            "q": query,
            "api_key": settings.serpapi_api_key,
            "engine": "google",
            "num": num_results,
            "gl": "us",
            "hl": "en",
        }
        response = requests.get(_SERPAPI_ENDPOINT, params=params, timeout=15)
        response.raise_for_status()
        payload = response.json()

        organic = [
            {
                "title": r.get("title", ""),
                "link": r.get("link", ""),
                "snippet": r.get("snippet", ""),
            }
            for r in payload.get("organic_results", [])
        ]
        related = [r.get("query", "") for r in payload.get("related_searches", [])]
        paa = [r.get("question", "") for r in payload.get("people_also_ask", []) if r.get("question")]

        return {
            "success": True,
            "data": {
                "query": query,
                "organic_results": organic,
                "people_also_ask": paa,
                "related_searches": related,
            },
            "error": None,
        }
    except Exception as e:
        logger.error(f"search_google failed for query '{query}': {e}")
        return {"success": False, "data": None, "error": str(e)}


# Register as ADK FunctionTool — name and docstring become the LLM's tool description
search_google_tool = FunctionTool(func=search_google)
