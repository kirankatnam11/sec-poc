---
name: member-content-gap-finder
description: "Build and extend a multi-agent system that identifies gaps between target site's published member health content and what members actually search for. Uses Google ADK, GPT-4o via LiteLLM, and SerpAPI. Outputs a prioritized HTML report scored by a 3-factor model (Stars Weight + Search Demand + Content Effort)."
---

# Member Content Gap Finder — Claude Code SKILL

You are building a **production-quality multi-agent POC** for the target organisation's
Solution Architecture team. Every file you create must be clean, documented,
and enterprise-ready — not a script, not a notebook, not a hack.

This SKILL is your single source of truth. Read it fully before touching
any file in this project.

---

## 1. What This Project Does

This system runs a coordinated team of AI agents that:

1. **Discovers** the target site's public member health content via SerpAPI `site:[target].com` queries
2. **Researches** what members actually search for (via SerpAPI member-facing health queries)
3. **Compares** the two datasets to find content gaps (chunked LLM analysis)
4. **Scores** each gap using a 3-factor model (Stars Weight + Search Demand + Content Effort)
5. **Outputs** a prioritized HTML report for the content and clinical teams

This is NOT a chatbot. It is a **scheduled, autonomous, multi-agent pipeline**
that runs without human interaction and produces a structured report.

---

## 2. Stack Decisions — Never Change Without a Comment Explaining Why

| Layer | Decision | Reason |
|---|---|---|
| Agent Framework | Google ADK 1.0.0 | Open-source, no new vendor approval needed |
| AI Model | GPT-4o via LiteLLM | 128k context window; [Target Plan] enterprise contract |
| Content Discovery | SerpAPI `site:[target].com` | Headless, no browser dependency, cloud-deployable |
| Search Data | SerpAPI member health queries | Real Google search data, free tier sufficient for POC |
| Language | Python 3.11+ | Standard for ADK, native support |
| Config | python-dotenv (.env) | No hardcoded secrets, ever |
| Output | Self-contained HTML (.html) | Readable in any browser, printable, email-shareable |

**LiteLLM model string:** `openai/gpt-4o`
**LiteLLM wrapper:** always use `LiteLlm(model="openai/gpt-4o")` — never pass a raw string to `LlmAgent(model=...)` for non-Gemini models.

---

## 3. Project Folder Structure — Always Maintain This Layout

```
seo-poc/
├── SKILL.md                       ← This file. Claude Code reads this first.
├── .env                           ← API keys. Never commit this.
├── .env.example                   ← Template with key names, no values.
├── requirements.txt               ← All dependencies pinned
│
├── agents/
│   ├── __init__.py                ← Exports root_agent for ADK web discovery
│   ├── agent.py                   ← ADK web entry point (imports root_agent)
│   ├── orchestrator.py            ← Root SequentialAgent. Coordinates all sub-agents.
│   ├── content_discovery.py       ← Discovers [Target Plan] content via site:[target].com SerpAPI
│   ├── search_research.py         ← Researches member health search trends via SerpAPI
│   ├── gap_analysis.py            ← Orchestrates chunked analysis + HTML report write
│   │
│   ├── config/
│   │   ├── __init__.py
│   │   ├── settings.py            ← All config loaded from .env via pydantic-settings
│   │   └── stars_measures.py      ← HEDIS/Stars measures + content_effort scores
│   │
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── serpapi_tool.py            ← SerpAPI wrapper as ADK FunctionTool
│   │   ├── search_research_tool.py    ← Autonomous Python loop: seed queries → signals → Keywords Everywhere enrich
│   │   ├── keyword_volume_tool.py     ← Keywords Everywhere monthly volume fetch + demand_score enrichment
│   │   ├── gap_analysis_tool.py       ← Chunked LLM analysis + deterministic scoring
│   │   └── report_tool.py             ← JSON → HTML renderer, writes .output/gap_report.html
│   │
│   └── tests/
│       ├── test_agents.py             ← Integration tests for all agents
│       └── test_tools.py              ← Unit tests for all tools (42 tests)
│
└── .output/
    └── gap_report.html            ← Final report. Overwritten on each run.
```

---

## 4. Agent Architecture — How the Agents Work Together

```
OrchestratorAgent (ADK SequentialAgent)
│
├── Step 1 → ContentDiscoveryAgent
│   Tool:   search_google_tool (SerpAPI site:[target].com queries)
│   Output: JSON array of {title, url, snippet} → session state key: "site_content"
│
├── Step 2 → SearchResearchAgent
│   Tool:   collect_member_searches_tool (autonomous Python loop — no LLM orchestration)
│   Logic:  Loops over _SEED_QUERIES, calls SerpAPI directly, extracts three signal types,
│           deduplicates, then enriches demand_score via Keywords Everywhere (if configured).
│   Output: Flat JSON array of search signals written to session state key: "member_searches"
│     Signal fields (all types):
│       query, source, original_seed, stars_measure, demand_score
│     Seeded also includes: top_urls (list of 3 organic result URLs)
│     When Keywords Everywhere is configured, also includes: monthly_volume (int)
│     Signal types (fallback demand_score when Keywords Everywhere absent):
│       seeded           demand_score=3  (clinical seeds)
│       people_also_ask  demand_score=2  (verified real member questions)
│       related_search   demand_score=1  (Google suggestion engine)
│
└── Step 3 → GapAnalysisAgent
    Tool 1: analyze_gaps_tool   (reads state, chunks, scores, returns JSON)
    Tool 2: save_report_tool    (renders JSON → HTML, writes file)
```

### Agent Rules
- Each agent has **one job only**. Never combine responsibilities.
- Agents communicate via ADK session state — never via global variables or tool return values.
- `ContentDiscoveryAgent` uses `output_key="site_content"` — ADK writes its final response to state automatically.
- `SearchResearchAgent` has **no `output_key`** — `collect_member_searches_tool` writes to `tool_context.state["member_searches"]` directly.
- `GapAnalysisAgent` tools read/write state via `ToolContext.state` — the LLM never sees large data payloads.
  - `analyze_gaps_tool` returns a short status string (e.g. `"Gap analysis complete: 42 gaps (P1:8 P2:20 P3:14)"`); full JSON is written to `tool_context.state["gap_report_json"]`.
  - `save_report_tool` reads `gap_report_json` from state; the LLM passes no arguments.
- Use `SequentialAgent` for the orchestrator — order matters here.
- Use `LlmAgent` for all three pipeline agents.

---

## 5. Tool Patterns — How to Build Every Tool

Every tool in `agents/tools/` must follow this exact pattern:

```python
from google.adk.tools import FunctionTool
from agents.config.settings import settings
import logging

logger = logging.getLogger(__name__)

def tool_function_name(param: str) -> dict:
    """
    One-line description of what this tool does.

    Args:
        param: Description of the parameter.

    Returns:
        dict with keys: success (bool), data (any), error (str or None)
    """
    try:
        result = {}  # replace with actual call
        return {"success": True, "data": result, "error": None}
    except Exception as e:
        logger.error(f"Tool failed: {e}")
        return {"success": False, "data": None, "error": str(e)}

tool_function_name_tool = FunctionTool(func=tool_function_name)
```

**Rules for tools:**
- Always return `{"success": bool, "data": any, "error": str|None}`
- Always wrap external calls in try/except
- Always log errors with `logger.error`
- Never raise exceptions — return them in the dict
- Never store state inside a tool function
- Tools that need ADK session state add a `tool_context: ToolContext` parameter —
  ADK injects it automatically and hides it from the LLM's tool schema

---

## 6. Configuration Pattern — settings.py

All config must flow through `agents/config/settings.py` using pydantic-settings:

```python
from dotenv import load_dotenv
load_dotenv()  # must run before pydantic reads env vars (required for LiteLLM)

from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    openai_api_key: str
    serpapi_api_key: str
    site_query: str = "site:[target].com health wellness member"
    max_site_queries: int = 5
    max_search_queries: int = 15
    output_path: str = ".output/gap_report.html"
    gap_analysis_chunk_size: int = 5  # queries per LLM call; tune to avoid TPM limits

    # Keywords Everywhere — optional real monthly search volumes (1 credit/keyword)
    keywords_everywhere_api_key: str = ""
    volume_high_threshold: int = 1000   # ≥1000/mo → demand_score 3
    volume_medium_threshold: int = 100  # 100-999/mo → demand_score 2; <100 → 1

    class Config:
        env_file = ".env"

settings = Settings()
```

**Rules:**
- Import `settings` from `agents.config.settings` — never import `os.environ` directly
- All defaults belong in `Settings`, not scattered in agent files
- `.env.example` must always be updated when a new setting is added

---

## 7. Stars Measures — The Core Business Logic

`agents/config/stars_measures.py` maps health topics to CMS Stars measures
and includes a `content_effort` score used in gap prioritization:

```python
STARS_MEASURES = {
    "C01": {
        "name": "Breast Cancer Screening",
        "keywords": ["mammogram", "breast cancer screening", "mammography"],
        "weight": "high",
        "content_effort": 3,   # Easy — FAQ / checklist, can publish in days
    },
    "C07": {
        "name": "Colorectal Cancer Screening",
        "keywords": ["colonoscopy", "colon cancer screening", "colorectal"],
        "weight": "high",
        "content_effort": 3,   # Easy
    },
    "C09": {
        "name": "Controlling Blood Sugar (Diabetes)",
        "keywords": ["A1C", "blood sugar", "diabetes management", "HbA1c"],
        "weight": "high",
        "content_effort": 2,   # Medium — requires clinical accuracy
    },
    "C10": {
        "name": "Blood Pressure Control",
        "keywords": ["blood pressure", "hypertension", "systolic"],
        "weight": "high",
        "content_effort": 2,   # Medium
    },
    "D08": {
        "name": "Medication Adherence",
        "keywords": ["medication adherence", "taking medications", "pill reminder"],
        "weight": "medium",
        "content_effort": 3,   # Easy — practical tips / checklist
    },
    "D10": {
        "name": "Statin Use in Persons with Cardiovascular Disease",
        "keywords": ["statin", "cholesterol medication", "heart disease medication"],
        "weight": "medium",
        "content_effort": 1,   # Hard — clinical, requires medical review
    },
}
```

**Rules:**
- GapAnalysisAgent must always score gaps against this mapping
- Every gap in the output report must have a Stars measure code or "None"
- Never remove or rename the `weight` or `content_effort` fields — scoring depends on them

---

## 8. 3-Factor Gap Scoring Model

All scoring is deterministic Python in `agents/tools/gap_analysis_tool.py`.
The LLM identifies gaps and matches Stars measures; Python computes scores.

### Factors

| Factor | Source | High (3) | Mid (2) | Low (1) | None (0) |
|---|---|---|---|---|---|
| Stars Weight | `STARS_MEASURES[code].weight` | `high` | `medium` | `low` | no match |
| Search Demand | `member_searches[signal].demand_score` | ≥1,000/mo or seeded | 100–999/mo or PAA | <100/mo or related | — |
| Content Effort | `STARS_MEASURES[code].content_effort` | Easy (3) | Medium (2) | Hard (1) | — |

**Search Demand** uses real monthly volumes from Keywords Everywhere when the API key is configured
(thresholds: ≥1,000/mo → 3, 100–999/mo → 2, <100/mo → 1). Without Keywords Everywhere, falls back
to signal source type (seeded=3, people_also_ask=2, related_search=1).
When Keywords Everywhere is active, `monthly_volume` is added to each signal and shown in the HTML report.

**Content Effort is inverted** — easier content scores higher because it ships faster.

### Score → Priority

```
TOTAL = Stars Weight + Search Demand + Content Effort  (max 9)

7–9 → Priority 1 — Immediate action recommended
4–6 → Priority 2 — Plan for next quarter
1–3 → Priority 3 — Opportunistic
```

### Example Scores

| Gap | Stars Weight | Search Demand | Content Effort | Total | Priority |
|---|---|---|---|---|---|
| Colonoscopy FAQ | 3 (C07, high) | 3 (seeded / ≥1,000/mo) | 3 (Easy) | **9** | **P1** |
| Statin video series | 2 (D10, medium) | 2 (PAA / 100–999/mo) | 1 (Hard) | **5** | **P2** |
| Generic wellness tips | 0 (no match) | 1 (related / <100/mo) | 3 (Easy) | **4** | **P2** |

---

## 9. Output Report Format — HTML Gap Card Schema

The file `.output/gap_report.html` is a self-contained HTML file rendered by
`agents/tools/report_tool.py` from a JSON payload produced by `analyze_gaps_tool`.

### JSON payload schema (produced by GapAnalysisAgent → passed to save_report)

```json
{
  "executive_summary": "...",
  "high_weight_stars_measures_affected": 3,
  "site_articles_analyzed": 45,
  "search_queries_run": 10,
  "quick_win": {
    "topic": "colonoscopy covered by Medicare",
    "reason": "High Stars weight, high demand, easy to produce",
    "first_step": "Commission 600-word FAQ page targeting keyword X"
  },
  "gaps": [
    {
      "priority": 1,
      "topic": "colonoscopy covered by Medicare",
      "monthly_volume": 40500,
      "stars_measure_code": "C07",
      "stars_measure_name": "Colorectal Cancer Screening",
      "stars_weight": "High",
      "stars_weight_score": 3,
      "search_demand_score": 3,
      "content_effort_score": 3,
      "content_effort_label": "Easy",
      "total_score": 9,
      "recommended_content_type": "FAQ page 600+ words",
      "why_this_gap_exists": "...",
      "why_it_matters_clinically": "...",
      "why_it_matters_for_stars": "...",
      "why_it_matters_for_members": "...",
      "recommended_action": "..."
    }
  ]
}
```

### HTML report structure

- **Header** — title, generated date, 4 metric cards (total gaps, P1 count, Stars at risk, articles analyzed)
- **Quick Win callout** — highlighted box for highest-impact/fastest gap
- **Executive Summary** — 3-4 sentences for non-technical leadership
- **Gap cards per priority tier** (P1 red border, P2 amber, P3 green), each showing:
  - Topic + badges (search volume, Stars code, weight, content type)
  - **Source verification badge** + optional monthly volume pill (green, when Keywords Everywhere active):
    - Blue:  `✓ Google PAA — verified member question`
    - Teal:  `⇄ Google related search`
    - Grey:  `◆ Clinical seed — C09`
    - Green: `📈 40,500/mo`  (shown alongside source badge when monthly_volume is present)
  - **Score breakdown panel** with 3-segment progress bars:
    ```
    Stars Weight   [███] 3/3
    Search Demand  [██░] 2/3   (Keywords Everywhere volume or signal source type)
    Content Effort [███] 3/3
    Total score  8/9 → Priority 1
    ```
  - 4 explanation fields (why gap exists, clinical, Stars, member perspective)
  - Recommended action (blue highlight box)
- **CMS Stars Measures legend** — all 6 measures with weight + content effort
- **Methodology & Limitations**
- **Footer** — "Generated by [Target Plan] Member Intelligence Agent · Powered by Google ADK + GPT-4o · POC v1.0"

---

## 10. What to NEVER Do

- ✅ Use **both** `print(..., flush=True)` for live terminal progress AND `logger.*` for structured logging — `print()` ensures status is visible immediately; `logger` handles log aggregation in production
- ❌ Never use `print()` in place of `logger.error` for errors — errors must always go to the logger
- ❌ Never hardcode URLs, API keys, or file paths — use `settings`
- ❌ Never combine two agents into one file
- ❌ Never use Gemini models — always `openai/gpt-4o` via LiteLLM
- ❌ Never use a raw string for `model=` in `LlmAgent` for OpenAI models — always wrap: `LiteLlm(model="openai/gpt-4o")`
- ❌ Never use Playwright — content discovery uses SerpAPI `site:` queries
- ❌ Never store PHI, member data, or any PII — this POC uses only public data
- ❌ Never use `asyncio.run()` inside an agent — ADK handles the event loop
- ❌ Never skip the `try/except` in tool functions
- ❌ Never write a script in the root folder — everything has a home
- ❌ Never estimate search volume from SerpAPI result position or `result_count` — it is misleading
- ❌ Never fabricate volume numbers — either use real Keywords Everywhere volumes or show source verification badges

---

## 11. Requirements — Always Keep This Updated

```
google-adk==1.0.0
litellm>=1.63.11
pydantic-settings>=2.2.1
python-dotenv>=1.0.1
requests>=2.31.0
pytest>=8.2.0
deprecated>=1.2.14
```

---

## 12. .env.example — Always Keep This Updated

```
# .env.example — copy to .env and fill in values
OPENAI_API_KEY=
SERPAPI_API_KEY=

SITE_QUERY=site:[target].com health wellness member
MAX_SITE_QUERIES=5
MAX_SEARCH_QUERIES=15
OUTPUT_PATH=.output/gap_report.html
GAP_ANALYSIS_CHUNK_SIZE=5

# Keywords Everywhere — optional, enables real monthly search volumes
# Sign up at keywordseverywhere.com (accepts Gmail) — $10 for 100,000 credits (~500 full runs)
# Cost: 1 credit/keyword (~$0.0001). Without this, demand falls back to signal-type scores.
KEYWORDS_EVERYWHERE_API_KEY=
VOLUME_HIGH_THRESHOLD=1000
VOLUME_MEDIUM_THRESHOLD=100
```

---

## 13. How to Run the POC

```bash
# 1. Set up
cp .env.example .env
# Fill in OPENAI_API_KEY and SERPAPI_API_KEY

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run with ADK web UI (recommended for demos)
adk web
# Open http://localhost:8000
# Select "agents" from the dropdown and send any message to start

# 4. View output
open .output/gap_report.html  # macOS
xdg-open .output/gap_report.html  # Linux

# 5. Run tests
pytest agents/tests/ -v
```

---

## 14. Path to Enterprise Production

| POC (Now) | Enterprise (Next) | Change Required |
|---|---|---|
| Personal OpenAI key | [Target Plan] Azure OpenAI endpoint | `.env` only |
| Local file output | SharePoint via Graph API | Add `tools/sharepoint_tool.py` |
| Manual run | Azure Data Factory schedule | Deploy to Azure Container |
| Single market | All [Target Plan] markets | Parameterize market in orchestrator |
| SerpAPI free tier | SerpAPI paid or enterprise SEO tool | `.env` only |
| Keywords Everywhere (optional) | Keywords Everywhere production account | `.env` only — thresholds tunable per market |

**No agent code changes needed to move to production. That is the point of this architecture.**

---

## 15. When Claude Code Gets a New Task in This Project

Before writing any code, answer these questions:
1. Which agent owns this responsibility?
2. Does a new tool need to be created, or does an existing tool handle it?
3. Does `agents/config/stars_measures.py` need updating?
4. Does `requirements.txt` need a new dependency?
5. Does `.env.example` need a new key?
6. Does the output report JSON schema change?
7. Does the 3-factor scoring model need recalibrating?

If the answer to any of these is yes — do it as part of the same change.
Never leave the project in an inconsistent state.
