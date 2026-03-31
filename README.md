# Member Content Gap Finder

A multi-agent pipeline that identifies gaps between the target site's published member
health content and what members actually search for on Google. Gaps are prioritised by
their impact on CMS Stars ratings measures.

**Stack:** Google ADK · GPT-4o via LiteLLM · SerpAPI · DataForSEO (optional) · Python 3.11+

---

## Architecture

```
OrchestratorAgent  (ADK SequentialAgent)
│
├── Step 1 → ContentDiscoveryAgent
│   Tool:    search_google_tool  (SerpAPI site:[target].com queries)
│   Output:  site_content  →  session state
│
├── Step 2 → SearchResearchAgent
│   Tool:    collect_member_searches_tool  (autonomous Python loop)
│   Logic:   Seeds 15 clinical queries → SerpAPI → extracts seeded + PAA + related signals
│            → optionally enriches demand_score with real monthly volumes via DataForSEO
│   Output:  member_searches  →  session state
│
└── Step 3 → GapAnalysisAgent
    Tool 1:  analyze_gaps_tool   (chunked LLM gap identification + deterministic scoring)
    Tool 2:  save_report_tool    (renders HTML report from session state)
    Output:  .output/gap_report.html
```

### 3-Factor Scoring Model

Each content gap is scored deterministically in Python (no LLM involvement):

| Factor | High (3) | Mid (2) | Low (1) |
|---|---|---|---|
| Stars Weight | High-weight CMS measure | Medium | Low |
| Search Demand | ≥1,000/mo or seeded query | 100–999/mo or PAA | <100/mo or related |
| Content Effort | Easy to produce | Medium | Hard (clinical review required) |

**Total score 7–9 → Priority 1 · 4–6 → Priority 2 · 1–3 → Priority 3**

---

## Setup

### 1. Prerequisites

- Python 3.11+
- [OpenAI API key](https://platform.openai.com) (or your Azure OpenAI endpoint — `.env` change only)
- [SerpAPI API key](https://serpapi.com) (free tier is sufficient for the POC)

### 2. Install

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure

```bash
cp .env.example .env
# Open .env and fill in OPENAI_API_KEY, SERPAPI_API_KEY, and SITE_QUERY
```

Key settings in `.env`:

| Variable | Required | Description |
|---|---|---|
| `OPENAI_API_KEY` | Yes | OpenAI (or Azure OpenAI) API key |
| `SERPAPI_API_KEY` | Yes | SerpAPI key — free tier covers the POC |
| `SITE_QUERY` | Yes | e.g. `site:example.com health wellness member` |
| `ORG_NAME` | No | Display name used in LLM prompts (default: `Medicare Advantage Health Plan`) |
| `MAX_SEARCH_QUERIES` | No | Seed queries to run (default: `15`, max: `15`) |
| `OUTPUT_PATH` | No | Report output path (default: `.output/gap_report.html`) |

### 4. Keywords Everywhere — Real Monthly Search Volumes (Optional)

Without a Keywords Everywhere key, demand scores are based on signal type (seeded=High,
People Also Ask=Medium, related search=Low). With the key, each keyword gets a real US
monthly search volume and demand scores are recalculated using volume thresholds. Volume
figures are displayed as green badges in the HTML report.

**Cost:** 1 credit per keyword. A full pipeline run (~195 signals) uses ~195 credits.
Credits start at **$10 for 100,000** (~$0.0001/keyword, ~500 full pipeline runs).
Keywords Everywhere accepts any email address including Gmail.

#### Setup steps

1. Sign up at [keywordseverywhere.com](https://keywordseverywhere.com) and purchase a
   credit pack (minimum $10).

2. Go to **API → Generate API Key** in your account dashboard and copy the key.

3. Add the key to `.env`:

   ```env
   KEYWORDS_EVERYWHERE_API_KEY=your_api_key_here
   ```

4. Optionally tune the volume thresholds for your audience
   (Medicare Advantage members search at lower volumes than the general population):

   ```env
   VOLUME_HIGH_THRESHOLD=1000   # ≥1,000/mo → demand_score 3 (High)
   VOLUME_MEDIUM_THRESHOLD=100  # 100–999/mo → demand_score 2 (Medium); <100 → Low
   ```

5. Run the pipeline — the terminal will print progress as volumes are fetched:

   ```
   [VolumeEnrich] Batch 1/2 — 100 keywords
   [VolumeEnrich] Batch 2/2 — 95 keywords
   [VolumeEnrich] 152/195 signals enriched with real volumes
   ```

6. The HTML report will show a green **📈 12,500/mo** badge next to each gap card that has
   volume data.

> **Fallback:** If `KEYWORDS_EVERYWHERE_API_KEY` is blank, volume enrichment is silently
> skipped and signal-type demand scores are preserved. The pipeline always completes.

### 5. Run

```bash
# Web UI — recommended for demos
adk web
# Open http://localhost:8000, select the agent and send any message to start the pipeline

# CLI — headless run
adk run agents
```

### 6. View the report

```bash
open .output/gap_report.html      # macOS
xdg-open .output/gap_report.html  # Linux
```

---

## Project Structure

```
seo-poc/
├── SKILL.md                           ← Single source of truth for Claude Code
├── .env                               ← API keys (never commit)
├── .env.example                       ← Key names template
├── requirements.txt
├── README.md
│
├── agents/
│   ├── __init__.py                    ← Exports root_agent for adk web discovery
│   ├── orchestrator.py                ← SequentialAgent (root_agent)
│   ├── content_discovery.py           ← SerpAPI site: search → site_content
│   ├── search_research.py             ← collect_member_searches_tool → member_searches
│   ├── gap_analysis.py                ← analyze_gaps_tool + save_report_tool → HTML report
│   │
│   ├── config/
│   │   ├── settings.py                ← Pydantic settings loaded from .env
│   │   └── stars_measures.py          ← CMS Stars measure definitions + content_effort scores
│   │
│   ├── tools/
│   │   ├── serpapi_tool.py            ← SerpAPI FunctionTool (organic + PAA + related)
│   │   ├── search_research_tool.py    ← Autonomous seed loop → DataForSEO enrichment
│   │   ├── keyword_volume_tool.py     ← DataForSEO monthly volume fetch + demand_score mapping
│   │   ├── gap_analysis_tool.py       ← Chunked LLM analysis + deterministic 3-factor scoring
│   │   └── report_tool.py             ← JSON → self-contained HTML renderer
│   │
│   └── tests/
│       ├── test_agents.py             ← Agent structure + pipeline integration tests
│       └── test_tools.py              ← Tool unit tests (42 tests, all external calls mocked)
│
└── .output/
    └── gap_report.html                ← Overwritten on each pipeline run
```

---

## Running Tests

```bash
pytest agents/tests/ -v
```

---

## Path to Production

No agent code changes are needed to go to production — all differences are handled by `.env`.

| POC (Now) | Enterprise (Next) | Change Required |
|---|---|---|
| Personal OpenAI key | Azure OpenAI endpoint | `.env` only |
| Local file output | SharePoint via Graph API | Add `tools/sharepoint_tool.py` |
| Manual run | Azure Data Factory schedule | Deploy to Azure Container |
| Single market | All markets | Parameterise market in orchestrator |
| SerpAPI free tier | SerpAPI paid / enterprise SEO tool | `.env` only |
| Keywords Everywhere pay-per-use | Keywords Everywhere or enterprise SEO tool | `.env` only |
