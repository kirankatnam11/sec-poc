"""
Report persistence tool exposed as an ADK FunctionTool.

GapAnalysisAgent calls this tool with a JSON string describing all identified
content gaps. This module parses the JSON and renders a self-contained HTML
report at settings.output_path — no external CSS or JS dependencies.
"""

import html
import json
import logging
import os

from google.adk.tools import FunctionTool
from google.adk.tools.tool_context import ToolContext

from agents.config.settings import settings
from agents.config.stars_measures import STARS_MEASURES

logger = logging.getLogger(__name__)

_WEIGHT_ORDER = {"high": 0, "medium": 1, "low": 2, "High": 0, "Medium": 1, "Low": 2}
_SOURCE_ORDER = {"seeded": 0, "people_also_ask": 1, "related_search": 2}


def _e(text) -> str:
    """HTML-escape a value for safe inline rendering."""
    return html.escape(str(text or ""), quote=False)


def _badge_weight(weight: str) -> str:
    cls = {"High": "bw-high", "Medium": "bw-med", "Low": "bw-low"}.get(weight, "bw-low")
    return f'<span class="badge {cls}">{_e(weight)} weight</span>'


def _source_badge(gap: dict) -> str:
    """Render source verification badge + optional monthly volume pill."""
    source = gap.get("source", "seeded")
    code = _e(gap.get("stars_measure_code", gap.get("stars_measure", "")))

    monthly_volume = gap.get("monthly_volume")
    vol_badge = ""
    if monthly_volume is not None:
        vol_str = f"{monthly_volume:,}"
        vol_badge = f' <span class="badge bvol">&#128200; {vol_str}/mo</span>'

    if source == "people_also_ask":
        return f'<span class="badge bpaa">&#10003; Google PAA &#8212; verified member question</span>{vol_badge}'
    elif source == "related_search":
        return f'<span class="badge brel">&#8644; Google related search</span>{vol_badge}'
    else:
        label = f"Clinical seed &#8212; {code}" if code and code != "None" else "Clinical seed"
        return f'<span class="badge bseed">&#9670; {label}</span>{vol_badge}'


def _score_segs(score: int, max_score: int, bar_cls: str) -> str:
    """Render filled/empty segments for a score bar (max 3 segs)."""
    segs = []
    for i in range(max_score):
        cls = f"seg {bar_cls}" if i < score else "seg empty"
        segs.append(f'<div class="{cls}"></div>')
    return "".join(segs)


def _score_panel(gap: dict, priority_class: str) -> str:
    """Render the 3-factor score breakdown panel."""
    sw = int(gap.get("stars_weight_score", 0))
    sd = int(gap.get("search_demand_score", 0))
    ce = int(gap.get("content_effort_score", 0))
    total = int(gap.get("total_score", sw + sd + ce))
    bar_cls = {"p1": "sp1", "p2": "sp2", "p3": "sp3"}.get(priority_class, "sp3")
    priority_num = gap.get("priority", 3)

    return f"""
  <div class="score-panel">
    <div class="score-row">
      <span class="sl">Stars Weight</span>
      <div class="segs">{_score_segs(sw, 3, bar_cls)}</div>
      <span class="sv">{sw}/3</span>
    </div>
    <div class="score-row">
      <span class="sl">Search Demand</span>
      <div class="segs">{_score_segs(sd, 3, bar_cls)}</div>
      <span class="sv">{sd}/3</span>
    </div>
    <div class="score-row">
      <span class="sl">Content Effort</span>
      <div class="segs">{_score_segs(ce, 3, bar_cls)}</div>
      <span class="sv">{ce}/3</span>
    </div>
    <div class="score-total">Total score&nbsp; <strong>{total}/9</strong> &nbsp;&#8594;&nbsp; Priority {priority_num}</div>
  </div>"""


def _gap_card(gap: dict, priority_class: str) -> str:
    topic = _e(gap.get("topic", ""))
    code = _e(gap.get("stars_measure_code", ""))
    mname = _e(gap.get("stars_measure_name", ""))
    weight = gap.get("stars_weight", "")
    ctype = _e(gap.get("recommended_content_type", ""))
    why_gap = _e(gap.get("why_this_gap_exists", ""))
    why_clin = _e(gap.get("why_it_matters_clinically", ""))
    why_stars = _e(gap.get("why_it_matters_for_stars", ""))
    why_mem = _e(gap.get("why_it_matters_for_members", ""))
    action = _e(gap.get("recommended_action", ""))

    return f"""
<div class="card {priority_class}">
  <div class="card-head">
    <div class="card-topic">&#8220;{topic}&#8221;</div>
    <div class="badges">
      {_source_badge(gap)}
      <span class="badge bm">{code}</span>
      {_badge_weight(weight)}
      <span class="badge bc">{ctype}</span>
    </div>
  </div>
  {_score_panel(gap, priority_class)}
  <div class="grid2">
    <div class="field">
      <div class="fl">Why this gap exists</div>
      <div class="fv">{why_gap}</div>
    </div>
    <div class="field">
      <div class="fl">Clinical importance</div>
      <div class="fv">{why_clin}</div>
    </div>
    <div class="field">
      <div class="fl">Stars measure &#8212; {code}: {mname}</div>
      <div class="fv">{why_stars}</div>
    </div>
    <div class="field">
      <div class="fl">Member perspective</div>
      <div class="fv">{why_mem}</div>
    </div>
  </div>
  <div class="action-box">
    <div class="fl">&#9889; Recommended next step (this week)</div>
    <div class="fv-action">{action}</div>
  </div>
</div>"""


def _render_html(data: dict) -> str:
    from datetime import datetime

    gaps = data.get("gaps", [])
    gaps.sort(key=lambda g: (
        _WEIGHT_ORDER.get(g.get("stars_weight", "Low"), 3),
        _SOURCE_ORDER.get(g.get("source", "related_search"), 2),
        -int(g.get("total_score", 0)),
    ))

    p1 = [g for g in gaps if g.get("priority") == 1]
    p2 = [g for g in gaps if g.get("priority") == 2]
    p3 = [g for g in gaps if g.get("priority") == 3]

    generated = datetime.now().strftime("%B %d, %Y at %H:%M UTC")
    total = len(gaps)
    articles = data.get("site_articles_analyzed", 0)
    queries = data.get("search_queries_run", 0)
    stars_at_risk = data.get("high_weight_stars_measures_affected", 0)
    exec_summary = _e(data.get("executive_summary", ""))

    qw = data.get("quick_win", {})
    qw_html = ""
    if qw:
        qw_html = f"""
<div class="qw-box">
  <div class="qw-title">&#9889; Quick Win &#8212; Highest-Impact Gap</div>
  <div class="qw-topic">&#8220;{_e(qw.get('topic', ''))}&#8221;</div>
  <div class="qw-body">{_e(qw.get('reason', ''))}</div>
  <div class="qw-body"><strong>First step this week:</strong> {_e(qw.get('first_step', ''))}</div>
</div>"""

    def section(title_html, cards_html, count):
        if not count:
            return ""
        return f'<div class="sec-title">{title_html} ({count})</div>\n{cards_html}\n'

    p1_cards = "\n".join(_gap_card(g, "p1") for g in p1)
    p2_cards = "\n".join(_gap_card(g, "p2") for g in p2)
    p3_cards = "\n".join(_gap_card(g, "p3") for g in p3)

    from agents.config.stars_measures import CONTENT_EFFORT_LABELS
    legend_items = ""
    for code, info in STARS_MEASURES.items():
        w = info["weight"].capitalize()
        cls = f"wt-{info['weight'].lower()}"
        effort_score = info.get("content_effort", 2)
        effort_label = CONTENT_EFFORT_LABELS.get(effort_score, "Medium")
        legend_items += f"""
<div class="leg-item">
  <div class="leg-code">{_e(code)}</div>
  <div class="leg-name">{_e(info['name'])}</div>
  <div class="leg-w">Stars weight: <span class="{cls}">{_e(w)}</span> &nbsp;&#183;&nbsp; Content effort: {_e(effort_label)}</div>
</div>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Member Content Gap Report</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#f1f5f9;color:#1e293b;line-height:1.5}}
a{{color:inherit}}
.hdr{{background:linear-gradient(135deg,#005f73 0%,#0a9396 100%);color:#fff;padding:40px 48px}}
.hdr h1{{font-size:1.75rem;font-weight:800;margin-bottom:4px}}
.hdr .meta{{opacity:.75;font-size:.875rem;margin-bottom:24px}}
.metrics{{display:flex;gap:14px;flex-wrap:wrap}}
.met{{background:rgba(255,255,255,.18);padding:14px 22px;border-radius:10px;min-width:130px}}
.met .mv{{font-size:1.9rem;font-weight:800;line-height:1.1}}
.met .ml{{font-size:.7rem;opacity:.8;text-transform:uppercase;letter-spacing:.6px;margin-top:3px}}
.wrap{{max-width:1100px;margin:0 auto;padding:28px 20px}}
.qw-box{{background:#fffbeb;border:2px solid #f59e0b;border-radius:12px;padding:22px;margin-bottom:28px}}
.qw-title{{font-size:1rem;font-weight:700;color:#b45309;margin-bottom:10px}}
.qw-topic{{font-size:1.05rem;font-weight:700;margin-bottom:6px}}
.qw-body{{font-size:.9rem;color:#374151;margin-bottom:4px}}
.exec{{background:#fff;border-radius:12px;padding:26px;margin-bottom:28px;box-shadow:0 1px 3px rgba(0,0,0,.07)}}
.exec h2{{font-size:1.1rem;margin-bottom:10px}}
.exec p{{color:#374151;font-size:.9rem;line-height:1.7}}
.sec-title{{font-size:1rem;font-weight:700;padding:8px 14px;border-radius:8px;margin:28px 0 10px}}
.p1 .sec-title,.sec-title.st1{{background:#fef2f2;color:#b91c1c}}
.p2 .sec-title,.sec-title.st2{{background:#fffbeb;color:#92400e}}
.p3 .sec-title,.sec-title.st3{{background:#f0fdf4;color:#166534}}
.sec-title.st1{{background:#fef2f2;color:#b91c1c}}
.sec-title.st2{{background:#fffbeb;color:#92400e}}
.sec-title.st3{{background:#f0fdf4;color:#166534}}
.card{{background:#fff;border-radius:12px;padding:22px;margin-bottom:12px;box-shadow:0 1px 3px rgba(0,0,0,.07);border-left:5px solid #ccc}}
.card.p1{{border-left-color:#ef4444}}
.card.p2{{border-left-color:#f59e0b}}
.card.p3{{border-left-color:#22c55e}}
.card-head{{display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:10px;margin-bottom:14px}}
.card-topic{{font-size:1rem;font-weight:700;max-width:58%}}
.badges{{display:flex;gap:5px;flex-wrap:wrap}}
.badge{{padding:3px 9px;border-radius:20px;font-size:.72rem;font-weight:600;white-space:nowrap}}
.bpaa{{background:#eff6ff;color:#1d4ed8}}
.brel{{background:#f0fdfa;color:#0f766e}}
.bseed{{background:#f1f5f9;color:#475569}}
.bm{{background:#fdf4ff;color:#7e22ce}}
.bw-high{{background:#fef2f2;color:#b91c1c}}
.bw-med{{background:#fffbeb;color:#92400e}}
.bw-low{{background:#f0fdf4;color:#166534}}
.bc{{background:#f0f9ff;color:#0369a1}}
.bvol{{background:#f0fdf4;color:#15803d}}
.grid2{{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:10px}}
.field{{padding:11px;background:#f8fafc;border-radius:8px}}
.fl{{font-size:.68rem;text-transform:uppercase;letter-spacing:.5px;color:#64748b;font-weight:600;margin-bottom:3px}}
.fv{{font-size:.86rem;color:#1e293b;line-height:1.5}}
.action-box{{background:#eff6ff;border-left:3px solid #3b82f6;padding:11px 14px;border-radius:0 8px 8px 0}}
.fv-action{{font-size:.88rem;color:#1e40af;font-weight:600;line-height:1.5}}
.score-panel{{background:#f8fafc;border-radius:8px;padding:10px 14px;margin-bottom:12px}}
.score-row{{display:flex;align-items:center;gap:8px;margin-bottom:5px}}
.sl{{font-size:.68rem;text-transform:uppercase;letter-spacing:.4px;color:#64748b;font-weight:600;width:108px;flex-shrink:0}}
.segs{{display:flex;gap:3px;flex:1}}
.seg{{height:9px;border-radius:3px;flex:1}}
.seg.empty{{background:#e2e8f0}}
.seg.sp1{{background:#ef4444}}
.seg.sp2{{background:#f59e0b}}
.seg.sp3{{background:#22c55e}}
.sv{{font-size:.75rem;font-weight:700;color:#1e293b;width:26px;text-align:right;flex-shrink:0}}
.score-total{{font-size:.8rem;color:#475569;margin-top:5px;padding-top:5px;border-top:1px solid #e2e8f0}}
.legend{{background:#fff;border-radius:12px;padding:26px;margin-top:28px;box-shadow:0 1px 3px rgba(0,0,0,.07)}}
.legend h2{{font-size:1.05rem;margin-bottom:14px}}
.leg-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:10px}}
.leg-item{{padding:11px;border:1px solid #e2e8f0;border-radius:8px}}
.leg-code{{font-weight:700;color:#7e22ce;font-size:.875rem;margin-bottom:2px}}
.leg-name{{font-size:.82rem;color:#374151;margin-bottom:3px}}
.leg-w{{font-size:.78rem}}
.wt-high{{color:#b91c1c;font-weight:700}}
.wt-medium{{color:#92400e;font-weight:700}}
.wt-low{{color:#166534;font-weight:700}}
.meth{{background:#fff;border-radius:12px;padding:26px;margin-top:16px;box-shadow:0 1px 3px rgba(0,0,0,.07)}}
.meth h2{{font-size:1.05rem;margin-bottom:10px}}
.meth h3{{font-size:.9rem;color:#374151;margin:14px 0 6px}}
.meth p,.meth li{{font-size:.86rem;color:#374151;line-height:1.6}}
.meth ul{{padding-left:18px;margin-top:4px}}
.footer{{text-align:center;padding:28px;color:#94a3b8;font-size:.78rem;margin-top:8px}}
@media(max-width:680px){{.grid2{{grid-template-columns:1fr}}.card-topic{{max-width:100%}}}}
@media print{{body{{background:#fff}}.hdr{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}
</style>
</head>
<body>
<div class="hdr">
  <h1>Member Content Gap Report</h1>
  <div class="meta">Generated {generated} &nbsp;&#183;&nbsp; {queries} search queries &nbsp;&#183;&nbsp; {articles} site articles analyzed</div>
  <div class="metrics">
    <div class="met"><div class="mv">{total}</div><div class="ml">Total Gaps Found</div></div>
    <div class="met"><div class="mv">{len(p1)}</div><div class="ml">Priority 1 Gaps</div></div>
    <div class="met"><div class="mv">{stars_at_risk}</div><div class="ml">Stars Measures at Risk</div></div>
    <div class="met"><div class="mv">{articles}</div><div class="ml">Articles Analyzed</div></div>
  </div>
</div>
<div class="wrap">
  {qw_html}
  <div class="exec">
    <h2>Executive Summary</h2>
    <p>{exec_summary}</p>
  </div>
  {section('<span style="color:#b91c1c">&#128308; Priority 1 &#8212; Immediate Action Recommended</span>', p1_cards, len(p1))}
  {section('<span style="color:#92400e">&#129000; Priority 2 &#8212; Plan for Next Quarter</span>', p2_cards, len(p2))}
  {section('<span style="color:#166534">&#128994; Priority 3 &#8212; Opportunistic</span>', p3_cards, len(p3))}
  <div class="legend">
    <h2>CMS Stars Measures Reference</h2>
    <div class="leg-grid">{legend_items}</div>
  </div>
  <div class="meth">
    <h2>Methodology &amp; Limitations</h2>
    <h3>Methodology</h3>
    <p>Target site content was enumerated via SerpAPI site: queries. Member search demand was captured via SerpAPI Google searches for Medicare Advantage health topics. Gaps were identified by comparing topic coverage and scored against CMS Stars measures.</p>
    <h3>Limitations</h3>
    <ul>
      <li>SerpAPI returns up to 10 results per query; the target site may publish more content than was captured.</li>
      <li>Search queries in this report come from three sources: clinical seeds derived from CMS Stars measures, People Also Ask questions verified by Google from real user behavior, and related searches from Google&#8217;s suggestion engine. When DataForSEO credentials are configured, real monthly US search volumes are shown per query and used for demand scoring (&#8805;1,000/mo &#8594; High, 100&#8211;999 &#8594; Medium, &lt;100 &#8594; Low). Without credentials, demand is scored by signal type (seeded=High, PAA=Medium, related=Low).</li>
      <li>Stars measure scoring is keyword-based and may miss semantic matches.</li>
      <li>This report covers only publicly indexed content; gated member content is not included.</li>
    </ul>
  </div>
</div>
<div class="footer">Generated by Member Content Intelligence Agent &nbsp;&#183;&nbsp; Powered by Google ADK + GPT-4o &nbsp;&#183;&nbsp; POC v1.0</div>
</body>
</html>"""


def save_report(tool_context: ToolContext) -> dict:
    """
    Render the gap analysis report as a self-contained HTML file.

    Reads the report JSON written to session state by analyze_gaps_tool
    (key: "gap_report_json") to avoid passing the large payload through
    the LLM context, which would exceed the OpenAI TPM limit.

    Returns:
        dict with keys:
            success (bool): True if the file was written successfully.
            data (str | None): On success, human-readable summary with path and size.
            error (str | None): Error message if success is False.
    """
    print("[SaveReport] Rendering HTML report...", flush=True)
    report_json = tool_context.state.get("gap_report_json", "")
    if not report_json:
        return {"success": False, "data": None, "error": "gap_report_json not found in session state"}

    try:
        data = json.loads(report_json)
    except json.JSONDecodeError as e:
        logger.error(f"save_report: invalid JSON — {e}")
        return {"success": False, "data": None, "error": f"Invalid JSON: {e}"}

    try:
        html_content = _render_html(data)
        output_path = settings.output_path
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html_content)
        bytes_written = len(html_content.encode("utf-8"))
        status = f"Report saved to '{output_path}' ({bytes_written:,} bytes)"
        print(f"[SaveReport] {status}", flush=True)
        logger.info(status)
        return {"success": True, "data": status, "error": None}
    except Exception as e:
        print(f"[SaveReport] ERROR: {e}", flush=True)
        logger.error(f"save_report failed: {e}")
        return {"success": False, "data": None, "error": str(e)}


# Register as ADK FunctionTool
save_report_tool = FunctionTool(func=save_report)
