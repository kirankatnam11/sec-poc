"""
Gap analysis tool — chunked LLM analysis with deterministic Python scoring.

Architecture:
  1. LLM per-chunk: identifies which queries are content gaps and matches each
     to a CMS Stars measure. Does NOT compute scores — qualitative work only.
  2. Python _score_gap(): deterministic 3-factor scoring after each chunk.
     Stars Weight + Search Demand + Content Effort = Total Score (max 9)
  3. Python _assign_priority(): score thresholds 7-9/4-6/1-3 → P1/P2/P3.
  4. _generate_summary(): one small final LLM call for exec summary + quick win.

Reads 'site_content' and 'member_searches' from ADK session state via
ToolContext — GapAnalysisAgent instruction never injects large data blobs.

Chunking (settings.gap_analysis_chunk_size) and time.sleep(2) between chunks
prevent OpenAI tokens-per-minute rate limit errors.
"""

import json
import logging
import re
import time

from litellm import completion
from google.adk.tools import FunctionTool
from google.adk.tools.tool_context import ToolContext

from agents.config.settings import settings
from agents.config.stars_measures import STARS_MEASURES, CONTENT_EFFORT_LABELS

logger = logging.getLogger(__name__)

_MODEL = "openai/gpt-4o"

_STARS_REF = "\n".join(
    f"  {code} | {info['name']} | weight={info['weight']} | "
    f"keywords: {', '.join(info['keywords'])}"
    for code, info in STARS_MEASURES.items()
)

_STARS_WEIGHT_SCORE = {"high": 3, "medium": 2, "low": 1}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _extract_json(text: str):
    """Parse JSON from text that may contain prose or markdown fences."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"(\[[\s\S]*\]|\{[\s\S]*\})", text)
        if match:
            return json.loads(match.group(1))
        raise ValueError(f"No JSON found in response: {text[:300]}")


def _compact_site_content(articles: list) -> str:
    """Compact site article list to reduce tokens per chunk call."""
    lines = []
    for a in articles:
        title = str(a.get("title", ""))[:100]
        url = str(a.get("url", ""))[:80]
        snippet = str(a.get("snippet", ""))[:80]
        lines.append(f"- {title} | {url} | {snippet}")
    return "\n".join(lines)


def _build_ms_lookup(member_searches: list) -> dict:
    """Build a query → entry lookup (case-insensitive) for O(1) access."""
    return {ms.get("query", ms.get("keyword", "")).lower(): ms for ms in member_searches}


# ---------------------------------------------------------------------------
# Scoring (deterministic Python — no LLM involvement)
# ---------------------------------------------------------------------------

def _score_gap(gap: dict, ms_entry: dict) -> dict:
    """
    Compute the 3-factor score and populate all derived fields on the gap dict.

    Modifies and returns the gap dict in-place.
    """
    code = gap.get("stars_measure_code", "")
    stars_data = STARS_MEASURES.get(code, {})

    # Factor 1 — Stars Weight (0-3)
    weight_str = stars_data.get("weight", "").lower()
    stars_weight_score = _STARS_WEIGHT_SCORE.get(weight_str, 0)

    # Factor 2 — Search Demand (1-3).
    # When DataForSEO volumes are present, demand_score is already set by
    # keyword_volume_tool (≥1000/mo→3, ≥100/mo→2, <100/mo→1).
    # Without DataForSEO, falls back to signal-type scores:
    #   seeded = 3 (clinical seeds, highest confidence)
    #   people_also_ask = 2 (verified real member questions)
    #   related_search = 1 (real but weaker signal)
    search_demand_score = int(ms_entry.get("demand_score", 2))

    # Factor 3 — Content Effort (1-3, inverted: easy=3 scores highest)
    content_effort_score = int(stars_data.get("content_effort", 2))

    total_score = stars_weight_score + search_demand_score + content_effort_score

    # Priority threshold
    if total_score >= 7:
        priority = 1
    elif total_score >= 4:
        priority = 2
    else:
        priority = 3

    gap.update({
        "topic": gap.get("query", gap.get("keyword", gap.get("topic", ""))),
        "source": ms_entry.get("source", "seeded"),
        "original_seed": ms_entry.get("original_seed", ""),
        "stars_measure_name": stars_data.get("name", "None identified"),
        "stars_weight": weight_str.capitalize() if weight_str else "None",
        "stars_weight_score": stars_weight_score,
        "search_demand_score": search_demand_score,
        "demand_score": search_demand_score,  # passthrough for report_tool
        "content_effort_score": content_effort_score,
        "content_effort_label": CONTENT_EFFORT_LABELS.get(content_effort_score, "Medium"),
        "total_score": total_score,
        "priority": priority,
    })
    return gap


# ---------------------------------------------------------------------------
# LLM calls
# ---------------------------------------------------------------------------

def _analyze_chunk(site_compact: str, chunk: list, chunk_num: int, total_chunks: int) -> list:
    """
    Send one chunk to the LLM and return raw gap dicts (unscored).

    The LLM only does qualitative work: identify gaps, match Stars measures,
    write explanations. Python handles all scoring afterwards.
    """
    chunk_json = json.dumps(chunk, indent=2)

    prompt = (
        f"You are a Medicare Advantage content gap analyst.\n\n"
        f"Published health articles from the target site (title | url | snippet):\n"
        f"{site_compact}\n\n"
        f"Member search signals — batch {chunk_num} of {total_chunks} "
        f"(each has a 'query', 'source', and 'stars_measure' from the signal pipeline):\n"
        f"{chunk_json}\n\n"
        f"CMS Stars Measures:\n{_STARS_REF}\n\n"
        f"Instructions:\n"
        f"1. For each signal, check if any published article adequately covers the query "
        f"(keyword or semantic match in title/snippet).\n"
        f"2. Covered → skip it. NOT covered → it is a content gap.\n"
        f"3. For each gap, return a JSON object with ALL fields listed below.\n\n"
        f"Return ONLY a JSON array ([] if all queries in this batch are covered).\n"
        f"Required fields — no field may be blank or omitted:\n"
        f"  query              (str) — exact query string from the input signal\n"
        f"  stars_measure_code (str) — best-matching Stars code, or use the signal's "
        f"                             stars_measure if clearly correct, or 'None'\n"
        f"  recommended_content_type (str) — be specific: 'FAQ page 600+ words' not 'FAQ'\n"
        f"  why_this_gap_exists       (str) — 1-2 sentences\n"
        f"  why_it_matters_clinically (str) — 1-2 sentences, cite the health mechanism\n"
        f"  why_it_matters_for_stars  (str) — 1-2 sentences, name the Stars measure\n"
        f"  why_it_matters_for_members (str) — 1-2 sentences, member's perspective\n"
        f"  recommended_action        (str) — concrete first step for content team this week"
    )

    response = completion(
        model=_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )
    raw = response.choices[0].message.content
    gaps = _extract_json(raw)
    if not isinstance(gaps, list):
        logger.warning(f"Chunk {chunk_num} returned non-list JSON ({type(gaps)}), coercing")
        gaps = [gaps] if isinstance(gaps, dict) else []
    return gaps


def _generate_summary(scored_gaps: list, site_count: int, queries_count: int) -> dict:
    """One small LLM call for executive_summary + quick_win, using pre-scored data."""
    if not scored_gaps:
        return {
            "executive_summary": (
                "No content gaps were identified. The published health content "
                "appears to cover the member search topics analyzed."
            ),
            "quick_win": {"topic": "N/A", "reason": "No gaps found.", "first_step": "N/A"},
            "high_weight_stars_measures_affected": 0,
        }

    p1_count = sum(1 for g in scored_gaps if g.get("priority") == 1)
    avg_score = round(sum(g.get("total_score", 0) for g in scored_gaps) / len(scored_gaps), 1)
    top_gap = max(scored_gaps, key=lambda g: g.get("total_score", 0))
    high_weight_codes = {
        g["stars_measure_code"]
        for g in scored_gaps
        if g.get("stars_weight_score", 0) == 3 and g.get("stars_measure_code", "None") != "None"
    }
    paa_count = sum(1 for g in scored_gaps if g.get("source") == "people_also_ask")
    seeded_count = sum(1 for g in scored_gaps if g.get("source") == "seeded")
    related_count = sum(1 for g in scored_gaps if g.get("source") == "related_search")

    gaps_summary = json.dumps(
        [{"topic": g.get("topic"), "source": g.get("source"),
          "stars_weight": g.get("stars_weight"),
          "stars_measure_code": g.get("stars_measure_code"),
          "total_score": g.get("total_score"), "priority": g.get("priority")}
         for g in scored_gaps],
        indent=2
    )

    prompt = (
        f"You are writing a concise executive summary for a content gap analysis report "
        f"for a Medicare Advantage health plan's published content.\n\n"
        f"Stats: {len(scored_gaps)} total gaps, {p1_count} Priority 1 (score 7+), "
        f"average score {avg_score}/9, highest scoring gap: '{top_gap.get('topic')}' "
        f"(score {top_gap.get('total_score')}/9).\n"
        f"Signal sources: {paa_count} from People Also Ask, {seeded_count} from clinical "
        f"seeds, {related_count} from related searches.\n"
        f"High-weight Stars measures affected: {len(high_weight_codes)} "
        f"({', '.join(sorted(high_weight_codes)) or 'none'}).\n"
        f"Site articles analyzed: {site_count}. Total signals checked: {queries_count}.\n\n"
        f"Gap details:\n{gaps_summary}\n\n"
        f"Return ONLY this JSON:\n"
        f"{{\n"
        f'  "executive_summary": "3-4 sentences for non-technical leadership. '
        f'Must state: how many gaps scored 7+ (Priority 1), the average score, '
        f'how many gaps came from People Also Ask versus seeded queries '
        f'(e.g. \'of {len(scored_gaps)} gaps identified, {paa_count} came from real member '
        f'questions surfaced by Google\'s People Also Ask engine\'), '
        f'and what the content team can realistically address in 30 days.",\n'
        f'  "quick_win": {{\n'
        f'    "topic": "the single highest-total-score gap that is also fastest to produce",\n'
        f'    "reason": "one sentence: why this is the highest-impact quick win",\n'
        f'    "first_step": "concrete action the content team should take this week"\n'
        f"  }}\n"
        f"}}"
    )

    response = completion(
        model=_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )
    result = _extract_json(response.choices[0].message.content)
    result["high_weight_stars_measures_affected"] = len(high_weight_codes)
    return result


# ---------------------------------------------------------------------------
# Main tool function
# ---------------------------------------------------------------------------

def analyze_gaps(tool_context: ToolContext) -> dict:
    """
    Run the full chunked gap analysis with 3-factor Python scoring.

    Steps:
      1. Read site_content and member_searches from ADK session state.
      2. Split member_searches into chunks of settings.gap_analysis_chunk_size.
      3. For each chunk: call LLM to identify gaps (log progress, sleep 2s between).
      4. Score every gap deterministically in Python (Stars Weight + Search Demand
         + Content Effort). Assign priority from total score.
      5. Generate executive_summary + quick_win via one final small LLM call.
      6. Return complete report JSON string.

    Returns:
        dict: {"success": bool, "data": str|None (JSON), "error": str|None}
    """
    try:
        print("[GapAnalysis] Starting gap analysis...", flush=True)
        raw_site = tool_context.state.get("site_content", "[]")
        raw_searches = tool_context.state.get("member_searches", "[]")

        site_content = _extract_json(raw_site) if isinstance(raw_site, str) else raw_site
        member_searches = _extract_json(raw_searches) if isinstance(raw_searches, str) else raw_searches

        if not isinstance(site_content, list):
            site_content = []
        if not isinstance(member_searches, list):
            member_searches = []

        ms_lookup = _build_ms_lookup(member_searches)
        chunk_size = settings.gap_analysis_chunk_size
        chunks = [
            member_searches[i: i + chunk_size]
            for i in range(0, len(member_searches), chunk_size)
        ] or [[]]

        site_compact = _compact_site_content(site_content)
        all_gaps = []

        print(
            f"[GapAnalysis] {len(member_searches)} signals → {len(chunks)} chunks "
            f"(chunk_size={chunk_size}), {len(site_content)} site articles",
            flush=True,
        )

        for i, chunk in enumerate(chunks):
            print(f"[GapAnalysis] Chunk {i + 1}/{len(chunks)} — {len(chunk)} signals", flush=True)
            logger.info(f"Analyzing chunk {i + 1} of {len(chunks)}...")
            raw_gaps = _analyze_chunk(site_compact, chunk, i + 1, len(chunks))

            for gap in raw_gaps:
                qtext = gap.get("query", gap.get("keyword", "")).lower()
                ms_entry = ms_lookup.get(qtext, {})
                if not ms_entry:
                    # Fuzzy fallback: find best substring match
                    ms_entry = next(
                        (v for k, v in ms_lookup.items() if qtext in k or k in qtext), {}
                    )
                _score_gap(gap, ms_entry)
                all_gaps.append(gap)

            if i < len(chunks) - 1:
                time.sleep(2)

        print(f"[GapAnalysis] All {len(chunks)} chunks done — {len(all_gaps)} gaps found. Generating summary...", flush=True)
        logger.info(f"All chunks complete. {len(all_gaps)} gaps identified.")

        summary = _generate_summary(all_gaps, len(site_content), len(member_searches))

        report = {
            "executive_summary": summary.get("executive_summary", ""),
            "high_weight_stars_measures_affected": summary.get("high_weight_stars_measures_affected", 0),
            "quick_win": summary.get("quick_win", {}),
            "site_articles_analyzed": len(site_content),
            "search_queries_run": len(member_searches),
            "gaps": all_gaps,
        }

        # Write to session state so save_report_tool can read it without passing
        # the full JSON through the LLM context (which would exceed the TPM limit).
        tool_context.state["gap_report_json"] = json.dumps(report)

        p1 = sum(1 for g in all_gaps if g.get("priority") == 1)
        p2 = sum(1 for g in all_gaps if g.get("priority") == 2)
        p3 = sum(1 for g in all_gaps if g.get("priority") == 3)
        status = (
            f"Gap analysis complete: {len(all_gaps)} gaps identified "
            f"(P1:{p1} P2:{p2} P3:{p3}) across {len(member_searches)} signals "
            f"and {len(site_content)} site articles."
        )
        print(f"[GapAnalysis] {status}", flush=True)
        return {"success": True, "data": status, "error": None}

    except Exception as e:
        print(f"[GapAnalysis] ERROR: {e}", flush=True)
        logger.error(f"analyze_gaps failed: {e}", exc_info=True)
        return {"success": False, "data": None, "error": str(e)}


analyze_gaps_tool = FunctionTool(func=analyze_gaps)
