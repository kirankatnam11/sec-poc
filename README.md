# Member Content Gap Finder

A multi-agent pipeline that identifies gaps between the target site's published member
health content and what members actually search for on Google. Gaps are
prioritised by their impact on CMS Stars ratings measures.

**Stack:** Google ADK · GPT-4 via LiteLLM · SerpAPI · Python 3.11+

---

## Architecture

```
OrchestratorAgent  (ADK SequentialAgent)
│
├── Step 1 → ContentDiscoveryAgent
│   Query:   site:[target].com health topics  (SerpAPI)
│   Output:  site_content  →  session state
│
├── Step 2 → SearchResearchAgent
│   Query:   Medicare member health search topics  (SerpAPI)
│   Output:  member_searches  →  session state
│
└── Step 3 → GapAnalysisAgent
    Input:   site_content + member_searches  (from session state)
    Scoring: CMS Stars measures  (config/stars_measures.py)
    Output:  output/gap_report.md
```

> **Note on architecture change:** Playwright was removed. Content discovery
> now uses SerpAPI `site:[target].com` queries, which surfaces Google-indexed
> [Target Plan] articles without a browser. This makes the pipeline fully headless
> and deployable to any cloud environment.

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
# Open .env and fill in OPENAI_API_KEY and SERPAPI_API_KEY
```

### 4. Run

```bash
# Web UI — best for demos (recommended)
adk web
# Open http://localhost:8000
# Select OrchestratorAgent and click Run

# CLI run — headless, writes output/gap_report.md directly
adk run agents/orchestrator.py
```

### 5. View the report

```bash
cat output/gap_report.md
```

---

## Project Structure

```
seo-poc/
├── SKILL.md                       ← Single source of truth
├── .env                           ← API keys (never commit)
├── .env.example                   ← Key names template
├── requirements.txt
├── README.md
│
├── agents/
│   ├── __init__.py                ← Exports root_agent for adk web discovery
│   ├── orchestrator.py            ← SequentialAgent (root_agent)
│   ├── content_discovery.py       ← SerpAPI site: search → site_content
│   ├── search_research.py         ← SerpAPI member queries → member_searches
│   └── gap_analysis.py            ← GPT-4 gap scoring → gap_report.md
│
├── tools/
│   ├── __init__.py
│   ├── serpapi_tool.py            ← Generic SerpAPI FunctionTool
│   └── report_tool.py             ← File-write FunctionTool
│
├── config/
│   ├── __init__.py
│   ├── settings.py                ← Pydantic settings from .env
│   └── stars_measures.py          ← CMS Stars measure definitions
│
├── tests/
│   ├── test_tools.py
│   └── test_agents.py
│
└── output/
    └── gap_report.md              ← Overwritten on each pipeline run
```

---

## Running Tests

```bash
pytest tests/ -v
```

---

## Path to Production

No agent code changes are needed to go to production — all differences are
handled by `.env` alone.

| POC (Now) | Enterprise (Next) | Change Required |
|---|---|---|
| Personal OpenAI key | [Target Plan] Azure OpenAI endpoint | `.env` only |
| Local file output | SharePoint via Graph API | Add `tools/sharepoint_tool.py` |
| Manual run | Azure Data Factory schedule | Deploy to Azure Container |
| Single market | All [Target Plan] markets | Parameterise market in orchestrator |
| SerpAPI free tier | SerpAPI paid / enterprise SEO tool | `.env` only |
