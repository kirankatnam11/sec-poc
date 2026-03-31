"""
Keyword volume enrichment — fetches real monthly search volumes from Keywords Everywhere
and updates demand_score on each member search signal.

Architecture:
  1. Called from collect_member_searches_tool after SerpAPI signal collection.
  2. Batches all unique queries into groups of 100 (Keywords Everywhere limit per request).
  3. Maps monthly volume to demand_score using configurable thresholds:
       ≥ volume_high_threshold   → 3  (e.g. ≥1000/mo)
       ≥ volume_medium_threshold → 2  (e.g. ≥100/mo)
       < volume_medium_threshold → 1
  4. Adds 'monthly_volume' field to each signal for display in the HTML report.

Fallback behaviour:
  If KEYWORDS_EVERYWHERE_API_KEY is not set in .env, the enrichment step is silently
  skipped and signal-type demand scores are preserved unchanged
  (seeded=3, people_also_ask=2, related_search=1).

Cost: 1 credit per keyword. A full pipeline run (~195 signals) costs ~195 credits.
Keywords Everywhere sells credits starting at $10 for 100,000 credits (~$0.0001/keyword).
Sign up at keywordseverywhere.com — accepts any email address including Gmail.
"""

import logging
import time

import requests

from agents.config.settings import settings

logger = logging.getLogger(__name__)

_ENDPOINT = "https://api.keywordseverywhere.com/v1/get_keyword_data"
_BATCH_SIZE = 100  # keywords per request (API maximum)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _auth_headers() -> dict:
    return {
        "Authorization": f"Bearer {settings.keywords_everywhere_api_key}",
        "Accept": "application/json",
    }


def _volume_to_demand_score(volume: int) -> int:
    """Map a monthly search volume integer to a 1–3 demand_score."""
    if volume >= settings.volume_high_threshold:
        return 3
    elif volume >= settings.volume_medium_threshold:
        return 2
    return 1


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_search_volumes(queries: list) -> dict:
    """
    Fetch monthly search volumes for a list of query strings.

    Args:
        queries: List of keyword strings to look up.

    Returns:
        dict mapping query_lowercase → monthly_volume (int).
        Returns empty dict if API key is not configured or all batches fail.
    """
    if not settings.keywords_everywhere_api_key:
        logger.info("Keywords Everywhere API key not configured — volume enrichment skipped")
        return {}

    headers = _auth_headers()
    batches = [queries[i: i + _BATCH_SIZE] for i in range(0, len(queries), _BATCH_SIZE)]
    volumes: dict = {}

    for i, batch in enumerate(batches):
        print(
            f"[VolumeEnrich] Batch {i + 1}/{len(batches)} — {len(batch)} keywords",
            flush=True,
        )
        try:
            resp = requests.post(
                _ENDPOINT,
                data={
                    "kw[]": batch,
                    "country": "us",
                    "currency": "usd",
                    "dataSource": "gkp",
                },
                headers=headers,
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()
            for item in data.get("data", []):
                keyword = item.get("keyword", "").lower()
                volume = item.get("vol") or 0
                volumes[keyword] = volume
        except Exception as e:
            logger.error(f"[VolumeEnrich] Batch {i + 1} failed: {e}")

        if i < len(batches) - 1:
            time.sleep(1)

    logger.info(f"[VolumeEnrich] Fetched volumes for {len(volumes)} keywords")
    return volumes


def enrich_signals_with_volumes(signals: list) -> list:
    """
    Enrich a list of member search signals with real monthly volumes.

    For each signal:
      - Adds 'monthly_volume' (int) field.
      - Overwrites 'demand_score' based on volume thresholds.

    If Keywords Everywhere is not configured, signals are returned unchanged.

    Args:
        signals: List of signal dicts as produced by collect_member_searches_tool.

    Returns:
        The same list, mutated in-place with volume data added.
    """
    queries = [s["query"] for s in signals]
    volumes = fetch_search_volumes(queries)

    if not volumes:
        # API key not set or all batches failed — preserve signal-type scores
        return signals

    enriched_count = 0
    for signal in signals:
        vol = volumes.get(signal["query"].lower(), 0)
        signal["monthly_volume"] = vol
        signal["demand_score"] = _volume_to_demand_score(vol)
        if vol > 0:
            enriched_count += 1

    print(
        f"[VolumeEnrich] {enriched_count}/{len(signals)} signals enriched with real volumes",
        flush=True,
    )
    return signals
