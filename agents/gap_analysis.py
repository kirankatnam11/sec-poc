"""
GapAnalysisAgent — identifies content gaps and scores them against CMS Stars.

Responsibility (single):
    Orchestrate two tool calls:
      1. analyze_gaps()     — chunked LLM analysis (reads session state internally)
      2. save_report(json)  — renders the JSON as a self-contained HTML file

The heavy lifting (chunking, rate-limit sleeps, gap scoring) lives in
agents/tools/gap_analysis_tool.py, keeping this agent's prompt small and
the pipeline resilient to OpenAI tokens-per-minute limits.

Tool 1: analyze_gaps_tool   (reads state, calls OpenAI in chunks)
Tool 2: save_report_tool    (renders HTML, writes .output/gap_report.html)
"""

import logging

from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm
from agents.tools.gap_analysis_tool import analyze_gaps_tool
from agents.tools.report_tool import save_report_tool
from agents.config.settings import settings

logger = logging.getLogger(__name__)

GapAnalysisAgent = LlmAgent(
    name="GapAnalysisAgent",
    description=(
        "Compares the target site's published health content against real member "
        "search trends to identify content gaps. Scores each gap against CMS Stars "
        "ratings measures and writes a prioritised HTML report."
    ),
    model=LiteLlm(model="openai/gpt-4o"),
    tools=[analyze_gaps_tool, save_report_tool],
    instruction=(
        "Do NOT ask questions. Do NOT describe what you are going to do.\n\n"
        "Step 1: Call analyze_gaps() with no arguments.\n"
        "Step 2: Call save_report() with no arguments.\n"
        "Step 3: Confirm the report was saved.\n\n"
        f"The report will be written to '{settings.output_path}'."
    ),
)
