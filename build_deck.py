#!/usr/bin/env python3
"""
Generate the Member Content Gap Finder executive presentation.
Run: python3 build_deck.py
Output: content_gap_finder.pptx
"""

import os
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from lxml import etree

# ── Palette ───────────────────────────────────────────────────────────────────
C_TEAL      = RGBColor(0x00, 0x5F, 0x73)
C_TEAL_LT   = RGBColor(0x0A, 0x93, 0x96)
C_TEAL_PAL  = RGBColor(0xCA, 0xE9, 0xF0)
C_AMBER     = RGBColor(0xEE, 0x9B, 0x00)
C_AMBER_DK  = RGBColor(0xB4, 0x53, 0x09)
C_DARK      = RGBColor(0x1E, 0x29, 0x3B)
C_SLATE     = RGBColor(0x47, 0x55, 0x69)
C_BG        = RGBColor(0xF1, 0xF5, 0xF9)
C_WHITE     = RGBColor(0xFF, 0xFF, 0xFF)
C_RED       = RGBColor(0xEF, 0x44, 0x44)
C_RED_LT    = RGBColor(0xFE, 0xF2, 0xF2)
C_AMBER_LT  = RGBColor(0xFF, 0xFB, 0xEB)
C_GREEN     = RGBColor(0x22, 0xC5, 0x5E)
C_GREEN_LT  = RGBColor(0xF0, 0xFD, 0xF4)
C_RULE      = RGBColor(0xCB, 0xD5, 0xE1)

SLIDE_W = Inches(13.33)
SLIDE_H = Inches(7.5)


# ── Low-level helpers ─────────────────────────────────────────────────────────

def _rgb_hex(color: RGBColor) -> str:
    return f"{color[0]:02X}{color[1]:02X}{color[2]:02X}"


def _fill_solid(shape, color: RGBColor):
    fill = shape.fill
    fill.solid()
    fill.fore_color.rgb = color


def _no_fill(shape):
    shape.fill.background()


def _no_line(shape):
    shape.line.fill.background()


def _add_rect(slide, x, y, w, h, fill=None, line=None, line_width=None, radius=None):
    if radius:
        from pptx.enum.shapes import MSO_SHAPE_TYPE
        from pptx.util import Emu
        shape = slide.shapes.add_shape(
            1,  # MSO_SHAPE.ROUNDED_RECTANGLE
            Inches(x), Inches(y), Inches(w), Inches(h),
        )
        # Set rounding — adjustValue controls radius
        sp = shape._element
        spPr = sp.find(qn('p:spPr'))
        prstGeom = spPr.find(qn('a:prstGeom'))
        if prstGeom is not None:
            avLst = prstGeom.find(qn('a:avLst'))
            if avLst is None:
                avLst = etree.SubElement(prstGeom, qn('a:avLst'))
            gd = etree.SubElement(avLst, qn('a:gd'))
            gd.set('name', 'adj')
            gd.set('fmla', f'val {radius}')
    else:
        shape = slide.shapes.add_shape(
            1,  # MSO_SHAPE.RECTANGLE
            Inches(x), Inches(y), Inches(w), Inches(h),
        )

    if fill is not None:
        _fill_solid(shape, fill)
    else:
        _no_fill(shape)

    if line is not None:
        shape.line.color.rgb = line
        if line_width:
            shape.line.width = Pt(line_width)
    else:
        _no_line(shape)
    return shape


def _add_text(slide, text, x, y, w, h,
              size=14, bold=False, color=C_DARK, align=PP_ALIGN.LEFT,
              wrap=True, italic=False):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = wrap
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return tb


def _add_para(tf, text, size=12, bold=False, color=C_DARK,
              align=PP_ALIGN.LEFT, space_before=0, italic=False):
    p = tf.add_paragraph()
    p.alignment = align
    p.space_before = Pt(space_before)
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return p


def _set_bg(slide, color: RGBColor):
    background = slide.background
    fill = background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_arrow(slide, x1, y1, x2, y2, color=C_TEAL_LT, width=2):
    """Add a right-pointing connector arrow."""
    from pptx.util import Inches, Pt
    connector = slide.shapes.add_connector(
        1,  # MSO_CONNECTOR.STRAIGHT
        Inches(x1), Inches(y1), Inches(x2), Inches(y2),
    )
    connector.line.color.rgb = color
    connector.line.width = Pt(width)


# ── Slide builders ─────────────────────────────────────────────────────────────

def slide_title(prs):
    """Slide 1 — Title."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank
    _set_bg(slide, C_TEAL)

    # Decorative accent bar (amber, bottom)
    _add_rect(slide, 0, 6.9, 13.33, 0.6, fill=C_AMBER)

    # Subtle teal-light overlay block on right
    _add_rect(slide, 8.5, 0, 4.83, 6.9, fill=C_TEAL_LT)

    # Client logo placeholder text
    _add_text(slide, "[CLIENT]", 0.5, 0.35, 3, 0.5,
              size=11, bold=True, color=C_WHITE)

    # Main title
    tb = slide.shapes.add_textbox(Inches(0.6), Inches(1.6), Inches(7.5), Inches(2.2))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    run = p.add_run()
    run.text = "Member Content"
    run.font.size = Pt(48)
    run.font.bold = True
    run.font.color.rgb = C_WHITE

    _add_para(tf, "Gap Finder", size=48, bold=True, color=C_AMBER)

    # Subtitle
    _add_text(slide, "AI-Powered Content Intelligence for CMS Stars Performance",
              0.6, 3.95, 7.5, 0.7, size=16, color=C_TEAL_PAL, italic=False)

    # Divider
    _add_rect(slide, 0.6, 4.75, 3.5, 0.04, fill=C_AMBER)

    # Meta
    _add_text(slide, "Proof of Concept  ·  March 2026",
              0.6, 4.9, 5, 0.4, size=11, color=C_TEAL_PAL)

    # Right-side visual element — 3 stacked stat blocks
    stats = [
        ("~$21B", "Revenue tied to Star ratings"),
        ("40+",   "CMS Stars quality measures"),
        ("10×",   "ROI on closing content gaps"),
    ]
    for i, (val, label) in enumerate(stats):
        yy = 1.5 + i * 1.6
        _add_rect(slide, 9.1, yy, 3.0, 1.25,
                  fill=C_TEAL, line=C_WHITE, line_width=0.5, radius=20000)
        _add_text(slide, val, 9.1, yy + 0.08, 3.0, 0.6,
                  size=30, bold=True, color=C_AMBER, align=PP_ALIGN.CENTER)
        _add_text(slide, label, 9.1, yy + 0.68, 3.0, 0.5,
                  size=10, color=C_WHITE, align=PP_ALIGN.CENTER)


def slide_business_context(prs):
    """Slide 2 — Business Context."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _set_bg(slide, C_BG)

    # Header band
    _add_rect(slide, 0, 0, 13.33, 1.15, fill=C_TEAL)
    _add_text(slide, "Business Context", 0.45, 0.08, 6, 0.5,
              size=11, color=C_TEAL_PAL, bold=False)
    _add_text(slide, "CMS Stars Ratings Drive Revenue — and Content Drives Stars",
              0.45, 0.45, 10, 0.65, size=20, bold=True, color=C_WHITE)

    # Three context cards
    cards = [
        (C_TEAL_PAL, C_TEAL, "⭐  CMS Stars\nRatings",
         "Medicare Advantage plans are rated 1–5 stars by CMS. Higher-rated plans receive "
         "quality bonuses worth billions annually — and attract more enrollees."),
        (C_AMBER_LT, C_AMBER_DK, "🔍  Member\nSearch Behavior",
         "Seniors actively search online for health guidance. These real-world queries "
         "signal where members need education, support, and reassurance."),
        (C_TEAL_PAL, C_TEAL, "📄  Content\n& Outcomes",
         "When members find authoritative answers on the plan's properties, they follow "
         "care guidance more consistently — directly supporting Stars-measured outcomes."),
    ]

    for i, (bg, accent, title, body) in enumerate(cards):
        x = 0.45 + i * 4.25
        # Card bg
        shape = _add_rect(slide, x, 1.4, 3.95, 5.55,
                          fill=bg, radius=20000)
        # Accent top bar
        _add_rect(slide, x, 1.4, 3.95, 0.22, fill=accent, radius=20000)
        # Title
        _add_text(slide, title, x + 0.18, 1.65, 3.6, 0.85,
                  size=14, bold=True, color=C_DARK)
        # Divider
        _add_rect(slide, x + 0.18, 2.6, 1.2, 0.04, fill=accent)
        # Body
        _add_text(slide, body, x + 0.18, 2.75, 3.6, 3.5,
                  size=12, color=C_SLATE, wrap=True)

    # Bottom connector arrow — left to right conceptual flow
    _add_text(slide,
              "Stars bonuses  →  Fund member programs  →  Better health outcomes  →  Higher Stars ratings",
              0.45, 7.05, 12.5, 0.35, size=10, color=C_SLATE,
              italic=True, align=PP_ALIGN.CENTER)


def slide_challenge(prs):
    """Slide 3 — The Challenge."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _set_bg(slide, C_BG)

    _add_rect(slide, 0, 0, 13.33, 1.15, fill=C_RED)
    _add_text(slide, "The Challenge", 0.45, 0.08, 6, 0.5,
              size=11, color=RGBColor(0xFE, 0xE2, 0xE2), bold=False)
    _add_text(slide, "We're Missing the Member Moments That Matter Most",
              0.45, 0.43, 10, 0.68, size=20, bold=True, color=C_WHITE)

    problems = [
        ("No Visibility Into\nMember Search Intent",
         "Without systematic tracking of what members search for, content strategy "
         "relies on assumptions rather than evidence.",
         "Teams work on topics that may not align with what members actually need."),
        ("No Systematic\nContent Gap Analysis",
         "Identifying where published content falls short requires "
         "manual research across hundreds of pages.",
         "Gaps go unnoticed for months, leaving members without authoritative answers."),
        ("No Connection to\nCMS Stars Priorities",
         "Content decisions are not explicitly mapped to the measures that drive "
         "Stars ratings and plan performance bonuses.",
         "Effort is spread thin instead of focused on highest-impact health topics."),
    ]

    for i, (title, problem, impact) in enumerate(problems):
        x = 0.45 + i * 4.25
        _add_rect(slide, x, 1.38, 3.95, 5.6,
                  fill=C_WHITE, line=C_RED, line_width=0.8, radius=20000)
        _add_rect(slide, x, 1.38, 3.95, 0.22, fill=C_RED, radius=20000)

        # Number badge
        badge = _add_rect(slide, x + 0.18, 1.65, 0.42, 0.42,
                          fill=C_RED, radius=30000)
        _add_text(slide, str(i + 1), x + 0.18, 1.65, 0.42, 0.42,
                  size=13, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER)

        _add_text(slide, title, x + 0.72, 1.65, 3.05, 0.72,
                  size=13, bold=True, color=C_DARK, wrap=True)
        _add_rect(slide, x + 0.18, 2.5, 1.1, 0.04, fill=C_RED)

        _add_text(slide, "Problem", x + 0.18, 2.62, 3.6, 0.28,
                  size=9, bold=True, color=C_RED)
        _add_text(slide, problem, x + 0.18, 2.9, 3.6, 1.6,
                  size=11, color=C_DARK, wrap=True)

        _add_text(slide, "Impact", x + 0.18, 4.65, 3.6, 0.28,
                  size=9, bold=True, color=C_RED)
        _add_text(slide, impact, x + 0.18, 4.9, 3.6, 1.9,
                  size=11, color=C_SLATE, wrap=True, italic=True)


def slide_solution_overview(prs):
    """Slide 4 — Solution Overview."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _set_bg(slide, C_BG)

    _add_rect(slide, 0, 0, 13.33, 1.15, fill=C_TEAL)
    _add_text(slide, "Our Solution", 0.45, 0.08, 6, 0.5,
              size=11, color=C_TEAL_PAL, bold=False)
    _add_text(slide, "An Automated Content Intelligence Pipeline",
              0.45, 0.43, 10, 0.68, size=20, bold=True, color=C_WHITE)

    # Left — description
    _add_rect(slide, 0.45, 1.38, 5.8, 5.65, fill=C_WHITE,
              line=C_RULE, line_width=0.5, radius=20000)
    _add_rect(slide, 0.45, 1.38, 5.8, 0.22, fill=C_TEAL, radius=20000)

    tb = slide.shapes.add_textbox(Inches(0.7), Inches(1.65), Inches(5.35), Inches(5.2))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = "What It Does"
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.color.rgb = C_TEAL

    bullets = [
        ("Discovers", "Enumerates the target site's published health content using real Google search results."),
        ("Researches", "Captures what Medicare Advantage members are actually searching for, including real questions surfaced by Google's People Also Ask engine."),
        ("Identifies Gaps", "Compares member demand against the target site's content to find what's missing."),
        ("Prioritises", "Scores every gap against CMS Stars measures using a 3-factor model — so the content team works on what matters most."),
        ("Reports", "Delivers a structured, actionable HTML report with scoring breakdowns and recommended next steps."),
    ]

    for keyword, detail in bullets:
        _add_para(tf, "", size=6, color=C_WHITE)
        p2 = tf.add_paragraph()
        r1 = p2.add_run()
        r1.text = f"{keyword}  "
        r1.font.size = Pt(12)
        r1.font.bold = True
        r1.font.color.rgb = C_TEAL
        r2 = p2.add_run()
        r2.text = detail
        r2.font.size = Pt(11)
        r2.font.color.rgb = C_DARK

    # Right — key outcomes
    _add_rect(slide, 6.7, 1.38, 6.18, 5.65, fill=C_WHITE,
              line=C_RULE, line_width=0.5, radius=20000)
    _add_rect(slide, 6.7, 1.38, 6.18, 0.22, fill=C_AMBER, radius=20000)

    tb2 = slide.shapes.add_textbox(Inches(6.95), Inches(1.65), Inches(5.75), Inches(0.45))
    tf2 = tb2.text_frame
    p = tf2.paragraphs[0]
    run = p.add_run()
    run.text = "Key Outputs"
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.color.rgb = C_AMBER_DK

    outputs = [
        ("Prioritised Gap List",
         "Every gap scored P1 / P2 / P3 with a total score out of 9",
         C_RED_LT, C_RED),
        ("Stars Alignment",
         "Each gap mapped to the CMS Stars measure it supports",
         C_AMBER_LT, C_AMBER_DK),
        ("Quick Win",
         "Single highest-impact gap the team can address this week",
         C_TEAL_PAL, C_TEAL),
        ("Recommended Actions",
         "Concrete first step per gap: content type, word count, owner",
         C_GREEN_LT, C_GREEN),
    ]

    for i, (title, desc, bg, accent) in enumerate(outputs):
        yy = 2.25 + i * 1.15
        _add_rect(slide, 6.95, yy, 5.65, 0.95,
                  fill=bg, line=accent, line_width=0.8, radius=15000)
        _add_text(slide, title, 7.12, yy + 0.06, 5.3, 0.35,
                  size=12, bold=True, color=accent)
        _add_text(slide, desc, 7.12, yy + 0.42, 5.3, 0.45,
                  size=10, color=C_SLATE)


def slide_architecture(prs):
    """Slide 5 — Technical Architecture."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _set_bg(slide, C_DARK)

    _add_rect(slide, 0, 0, 13.33, 1.15, fill=C_TEAL_LT)
    _add_text(slide, "Technical Architecture", 0.45, 0.08, 8, 0.5,
              size=11, color=C_DARK, bold=False)
    _add_text(slide, "Three-Agent Pipeline Orchestrated by Google ADK",
              0.45, 0.42, 10, 0.68, size=20, bold=True, color=C_DARK)

    # Background label
    _add_text(slide, "GOOGLE ADK  ·  SEQUENTIAL ORCHESTRATION",
              0.45, 1.3, 12.5, 0.35, size=9, color=C_SLATE,
              align=PP_ALIGN.CENTER, italic=True)

    # ── Row 1: Data Sources ────────────────────────────────────────────────────
    _add_text(slide, "DATA SOURCES", 0.45, 1.65, 3, 0.3,
              size=9, bold=True, color=C_SLATE)

    src_labels = [
        ("SerpAPI\nsite:[target].com", C_TEAL),
        ("SerpAPI\nGoogle Search + PAA", C_TEAL),
    ]
    for i, (label, color) in enumerate(src_labels):
        x = 0.45 + i * 3.5
        _add_rect(slide, x, 1.95, 2.8, 0.75,
                  fill=RGBColor(0x2D, 0x3F, 0x50), line=color, line_width=1.2, radius=15000)
        _add_text(slide, label, x + 0.1, 1.98, 2.6, 0.7,
                  size=10, bold=True, color=color, align=PP_ALIGN.CENTER)

    # ── Row 2: Agents ──────────────────────────────────────────────────────────
    _add_text(slide, "AGENTS", 0.45, 3.0, 3, 0.3,
              size=9, bold=True, color=C_SLATE)

    agents_info = [
        ("Content Discovery\nAgent", "Finds all target site health articles", C_TEAL_LT),
        ("Search Research\nAgent", "Collects member search signals", C_TEAL_LT),
        ("Gap Analysis\nAgent", "Identifies & scores content gaps", C_AMBER),
    ]
    agent_xs = [0.45, 4.1, 7.75]
    for i, ((title, desc, color), ax) in enumerate(zip(agents_info, agent_xs)):
        _add_rect(slide, ax, 3.3, 3.0, 1.55,
                  fill=C_TEAL, line=color, line_width=1.8, radius=20000)
        _add_text(slide, title, ax + 0.15, 3.38, 2.7, 0.7,
                  size=13, bold=True, color=color, align=PP_ALIGN.CENTER)
        _add_text(slide, desc, ax + 0.15, 4.1, 2.7, 0.6,
                  size=10, color=C_WHITE, align=PP_ALIGN.CENTER)

    # Arrows between agents
    for ax in [3.5, 7.15]:
        _add_rect(slide, ax, 3.98, 0.55, 0.04, fill=C_TEAL_LT)
        _add_text(slide, "▶", ax + 0.38, 3.82, 0.3, 0.3,
                  size=10, color=C_TEAL_LT, align=PP_ALIGN.CENTER)

    # Arrows data sources → agents
    for i, ax in enumerate([0.9, 4.6]):
        _add_rect(slide, ax + 0.5, 2.7, 0.04, 0.6, fill=C_TEAL)
        _add_text(slide, "▼", ax + 0.36, 3.12, 0.35, 0.25,
                  size=10, color=C_TEAL, align=PP_ALIGN.CENTER)

    # ── GPT-4o cloud box ───────────────────────────────────────────────────────
    _add_rect(slide, 7.75, 1.65, 3.0, 1.45,
              fill=RGBColor(0x2D, 0x3F, 0x50),
              line=RGBColor(0x60, 0xA5, 0xFA), line_width=1.2, radius=15000)
    _add_text(slide, "OpenAI GPT-4o", 7.75, 1.72, 3.0, 0.45,
              size=11, bold=True, color=RGBColor(0x60, 0xA5, 0xFA),
              align=PP_ALIGN.CENTER)
    _add_text(slide, "Chunked calls · ≤5 signals/call\nDeterministic Python scoring",
              7.75, 2.18, 3.0, 0.75, size=9, color=C_SLATE,
              align=PP_ALIGN.CENTER)

    # Arrow GPT-4o → Gap Analysis Agent
    _add_rect(slide, 9.25, 3.1, 0.04, 0.22, fill=RGBColor(0x60, 0xA5, 0xFA))
    _add_text(slide, "▼", 9.12, 3.24, 0.35, 0.22,
              size=10, color=RGBColor(0x60, 0xA5, 0xFA), align=PP_ALIGN.CENTER)

    # ── Session State ──────────────────────────────────────────────────────────
    _add_rect(slide, 11.3, 3.3, 1.75, 1.55,
              fill=RGBColor(0x2D, 0x3F, 0x50),
              line=C_SLATE, line_width=0.8, radius=15000)
    _add_text(slide, "Session\nState", 11.3, 3.42, 1.75, 0.7,
              size=11, bold=True, color=C_SLATE, align=PP_ALIGN.CENTER)
    _add_text(slide, "site_content\nmember_searches\ngap_report_json",
              11.3, 4.1, 1.75, 0.65, size=8, color=C_SLATE,
              align=PP_ALIGN.CENTER, italic=True)

    # Agents → State arrows
    for ax in [1.95, 5.6]:
        _add_rect(slide, ax + 0.7, 4.84, 0.04, 0.5, fill=C_SLATE)
    _add_rect(slide, 2.65, 5.34, 9.25, 0.04, fill=C_SLATE)
    _add_rect(slide, 11.86, 4.84, 0.04, 0.5, fill=C_SLATE)
    _add_text(slide, "▲", 11.74, 4.72, 0.3, 0.25,
              size=10, color=C_SLATE, align=PP_ALIGN.CENTER)

    # ── Output ─────────────────────────────────────────────────────────────────
    _add_rect(slide, 7.75, 5.1, 3.0, 1.5,
              fill=C_AMBER_DK, line=C_AMBER, line_width=1.5, radius=20000)
    _add_text(slide, "HTML Report", 7.75, 5.22, 3.0, 0.48,
              size=14, bold=True, color=C_AMBER, align=PP_ALIGN.CENTER)
    _add_text(slide, "Prioritised gaps · Score breakdown\nExecutive summary · Quick Win",
              7.75, 5.72, 3.0, 0.7, size=9, color=C_WHITE,
              align=PP_ALIGN.CENTER)

    # Gap analysis → Report arrow
    _add_rect(slide, 9.25, 4.85, 0.04, 0.27, fill=C_AMBER)
    _add_text(slide, "▼", 9.12, 5.04, 0.35, 0.22,
              size=10, color=C_AMBER, align=PP_ALIGN.CENTER)

    # ── Bottom tech tags ────────────────────────────────────────────────────────
    tags = ["Google ADK 1.0", "LiteLLM", "SerpAPI", "Python 3.11", "Zero browser deps"]
    for i, tag in enumerate(tags):
        x = 0.45 + i * 2.45
        _add_rect(slide, x, 6.9, 2.1, 0.38,
                  fill=RGBColor(0x2D, 0x3F, 0x50), line=C_SLATE, line_width=0.5, radius=15000)
        _add_text(slide, tag, x, 6.92, 2.1, 0.32,
                  size=9, color=C_SLATE, align=PP_ALIGN.CENTER)


def slide_scoring(prs):
    """Slide 6 — The Scoring Model."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _set_bg(slide, C_BG)

    _add_rect(slide, 0, 0, 13.33, 1.15, fill=C_TEAL)
    _add_text(slide, "How We Prioritise", 0.45, 0.08, 8, 0.5,
              size=11, color=C_TEAL_PAL, bold=False)
    _add_text(slide, "A 3-Factor Scoring Model — Deterministic, Transparent, Auditable",
              0.45, 0.42, 11, 0.68, size=20, bold=True, color=C_WHITE)

    # Formula bar
    _add_rect(slide, 0.45, 1.38, 12.4, 0.8, fill=C_TEAL, radius=15000)
    _add_text(slide, "Total Score  =  Stars Weight  +  Search Demand  +  Content Effort   (max 9)",
              0.45, 1.45, 12.4, 0.65, size=14, bold=True, color=C_WHITE,
              align=PP_ALIGN.CENTER)

    # Three factor cards
    factors = [
        (C_RED_LT, C_RED, "Stars Weight",
         "How important is this measure\nto CMS Stars ratings?",
         [("High  (triple-weighted)", "3 pts"), ("Medium  (double-weighted)", "2 pts"), ("Low", "1 pt")]),
        (C_AMBER_LT, C_AMBER_DK, "Search Demand",
         "How strong is the evidence\nthat members need this content?",
         [("Clinical seed  (Stars-aligned topic)", "3 pts"), ("People Also Ask  (verified question)", "2 pts"), ("Related search  (Google suggestion)", "1 pt")]),
        (C_GREEN_LT, C_GREEN, "Content Effort",
         "How quickly can the\ncontent team ship this?",
         [("Easy  (FAQ / checklist)", "3 pts"), ("Medium  (long-form article)", "2 pts"), ("Hard  (video / interactive tool)", "1 pt")]),
    ]

    for i, (bg, accent, title, subtitle, rows) in enumerate(factors):
        x = 0.45 + i * 4.25
        _add_rect(slide, x, 2.35, 3.95, 3.85,
                  fill=bg, line=accent, line_width=1, radius=20000)
        _add_rect(slide, x, 2.35, 3.95, 0.22, fill=accent, radius=20000)

        _add_text(slide, title, x + 0.2, 2.62, 3.55, 0.45,
                  size=14, bold=True, color=accent)
        _add_text(slide, subtitle, x + 0.2, 3.1, 3.55, 0.55,
                  size=10, color=C_SLATE, italic=True)
        _add_rect(slide, x + 0.2, 3.72, 1.5, 0.03, fill=accent)

        for j, (label, score) in enumerate(rows):
            yy = 3.88 + j * 0.72
            _add_rect(slide, x + 0.2, yy, 3.55, 0.6,
                      fill=C_WHITE, line=C_RULE, line_width=0.5, radius=10000)
            _add_text(slide, label, x + 0.35, yy + 0.1, 2.5, 0.4,
                      size=10, color=C_DARK)
            _add_text(slide, score, x + 3.0, yy + 0.1, 0.6, 0.4,
                      size=11, bold=True, color=accent, align=PP_ALIGN.RIGHT)

    # Priority thresholds
    _add_rect(slide, 0.45, 6.35, 12.4, 0.85, fill=C_WHITE,
              line=C_RULE, line_width=0.5, radius=10000)
    _add_text(slide, "Priority Assignment:", 0.65, 6.45, 2.0, 0.45,
              size=11, bold=True, color=C_DARK)

    thresholds = [
        ("P1  Score 7–9", "Immediate — address this quarter", C_RED, C_RED_LT),
        ("P2  Score 4–6", "Plan for next quarter", C_AMBER_DK, C_AMBER_LT),
        ("P3  Score 1–3", "Opportunistic", C_GREEN, C_GREEN_LT),
    ]
    for i, (label, desc, color, bg) in enumerate(thresholds):
        x = 2.85 + i * 3.35
        _add_rect(slide, x, 6.42, 3.1, 0.68, fill=bg, radius=10000)
        _add_text(slide, label, x + 0.12, 6.47, 2.85, 0.3,
                  size=11, bold=True, color=color)
        _add_text(slide, desc, x + 0.12, 6.77, 2.85, 0.28,
                  size=9, color=C_SLATE)


def slide_addresses_challenges(prs):
    """Slide 7 — How the solution addresses the challenges."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _set_bg(slide, C_BG)

    _add_rect(slide, 0, 0, 13.33, 1.15, fill=C_TEAL)
    _add_text(slide, "Solution Impact", 0.45, 0.08, 8, 0.5,
              size=11, color=C_TEAL_PAL, bold=False)
    _add_text(slide, "How the Pipeline Directly Addresses Each Challenge",
              0.45, 0.42, 11, 0.68, size=20, bold=True, color=C_WHITE)

    # Column headers
    _add_text(slide, "CHALLENGE", 0.45, 1.28, 4.5, 0.32,
              size=9, bold=True, color=C_RED)
    _add_text(slide, "HOW WE SOLVE IT", 5.2, 1.28, 4.5, 0.32,
              size=9, bold=True, color=C_TEAL)
    _add_text(slide, "OUTCOME", 9.95, 1.28, 3.1, 0.32,
              size=9, bold=True, color=C_AMBER_DK)

    rows = [
        (
            "No visibility into what members actually search for",
            "SearchResearchAgent captures live Google search signals: seeded topics, People Also Ask questions, and related searches — all sourced from real Google data via SerpAPI.",
            "Evidence-based content roadmap grounded in real member demand",
        ),
        (
            "Manual content auditing is slow and inconsistent",
            "ContentDiscoveryAgent automatically enumerates the target site's indexed health content. GapAnalysisAgent runs the comparison in minutes, not days.",
            "Repeatable, consistent gap analysis that runs on demand",
        ),
        (
            "Content effort is not tied to Stars measure impact",
            "Every gap is scored against CMS Stars weights. The 3-factor model ensures the team focuses on high-weight measures that are also quick to produce.",
            "Content investment aligned to the measures that drive plan performance",
        ),
    ]

    for i, (challenge, solution, outcome) in enumerate(rows):
        y = 1.65 + i * 1.85
        bg = C_WHITE if i % 2 == 0 else RGBColor(0xF8, 0xFA, 0xFC)

        _add_rect(slide, 0.45, y, 13.0, 1.72,
                  fill=bg, line=C_RULE, line_width=0.5, radius=15000)

        # Challenge
        _add_rect(slide, 0.45, y, 0.22, 1.72, fill=C_RED, radius=15000)
        _add_text(slide, challenge, 0.82, y + 0.18, 4.1, 1.35,
                  size=11, color=C_DARK, wrap=True)

        # Divider
        _add_rect(slide, 5.1, y + 0.2, 0.04, 1.32, fill=C_RULE)

        # Solution
        _add_rect(slide, 5.14, y, 0.22, 1.72, fill=C_TEAL, radius=15000)
        _add_text(slide, solution, 5.52, y + 0.18, 4.15, 1.35,
                  size=11, color=C_DARK, wrap=True)

        # Divider
        _add_rect(slide, 9.82, y + 0.2, 0.04, 1.32, fill=C_RULE)

        # Outcome
        _add_rect(slide, 9.86, y, 0.22, 1.72, fill=C_AMBER, radius=15000)
        _add_text(slide, outcome, 10.22, y + 0.28, 2.95, 1.15,
                  size=11, color=C_DARK, wrap=True, bold=False, italic=True)


def slide_extensibility(prs):
    """Slide 8 — Extensibility."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _set_bg(slide, C_BG)

    _add_rect(slide, 0, 0, 13.33, 1.15, fill=C_TEAL)
    _add_text(slide, "Extensibility", 0.45, 0.08, 8, 0.5,
              size=11, color=C_TEAL_PAL, bold=False)
    _add_text(slide, "Built to Scale — The Architecture Grows With the Business",
              0.45, 0.42, 11, 0.68, size=20, bold=True, color=C_WHITE)

    # Foundation block
    _add_rect(slide, 0.45, 1.38, 12.45, 1.1, fill=C_TEAL, radius=15000)
    _add_text(slide, "Foundation  —  Current POC",
              0.45, 1.42, 4, 0.38, size=10, bold=True, color=C_TEAL_PAL,
              align=PP_ALIGN.CENTER)
    _add_text(slide,
              "6 CMS Stars measures   ·   15 seed queries   ·   3 signal types   ·   GPT-4o gap analysis   ·   HTML report",
              0.45, 1.8, 12.45, 0.45, size=11, color=C_WHITE,
              align=PP_ALIGN.CENTER)

    extensions = [
        (C_TEAL_PAL, C_TEAL,
         "Expand to Full Stars\nMeasure Set",
         "Add all 40+ CMS Stars measures to stars_measures.py. Scoring model and pipeline require no changes.",
         "Single config file\nupdate"),
        (C_AMBER_LT, C_AMBER_DK,
         "Automate Weekly\nIntelligence Reports",
         "Schedule the pipeline on a cron job. Diff reports week-over-week to track whether gaps are being closed.",
         "Cron + delta\nreporting"),
        (C_RED_LT, C_RED,
         "Add Competitor\nContent Analysis",
         "Extend ContentDiscoveryAgent to run site: queries against competitor domains. Identify where rivals outrank the target plan.",
         "New seed queries\n+ agent config"),
        (C_GREEN_LT, C_GREEN,
         "Integrate Google\nTrends Volumes",
         "Replace demand scores with real relative search volume from Google Trends API for more precise prioritisation.",
         "New data source,\nexisting scoring"),
    ]

    for i, (bg, accent, title, desc, effort) in enumerate(extensions):
        x = 0.45 + i * 3.12
        _add_rect(slide, x, 2.65, 2.88, 4.25,
                  fill=bg, line=accent, line_width=1, radius=20000)
        _add_rect(slide, x, 2.65, 2.88, 0.22, fill=accent, radius=20000)

        # Number
        _add_rect(slide, x + 0.18, 2.9, 0.38, 0.38,
                  fill=accent, radius=30000)
        _add_text(slide, str(i + 1), x + 0.18, 2.9, 0.38, 0.38,
                  size=12, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER)

        _add_text(slide, title, x + 0.68, 2.9, 2.0, 0.72,
                  size=12, bold=True, color=C_DARK, wrap=True)
        _add_rect(slide, x + 0.18, 3.72, 1.0, 0.03, fill=accent)
        _add_text(slide, desc, x + 0.18, 3.82, 2.55, 2.0,
                  size=10, color=C_DARK, wrap=True)

        # Effort tag
        _add_rect(slide, x + 0.18, 6.18, 2.55, 0.52,
                  fill=C_WHITE, line=accent, line_width=0.8, radius=10000)
        _add_text(slide, f"Effort: {effort}", x + 0.22, 6.2, 2.5, 0.46,
                  size=9, bold=True, color=accent, wrap=True,
                  align=PP_ALIGN.CENTER)

    _add_text(slide,
              "The pipeline's agent-based design means new capabilities are added by configuring agents and data sources — not rewriting core logic.",
              0.45, 7.1, 12.45, 0.32, size=10, color=C_SLATE,
              align=PP_ALIGN.CENTER, italic=True)


def slide_next_steps(prs):
    """Slide 9 — Next Steps."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _set_bg(slide, C_TEAL)

    # Top accent
    _add_rect(slide, 0, 0, 13.33, 0.18, fill=C_AMBER)

    _add_text(slide, "Next Steps", 0.55, 0.35, 6, 0.45,
              size=12, color=C_TEAL_PAL)
    _add_text(slide, "Recommended Path to Production",
              0.55, 0.72, 10, 0.72, size=24, bold=True, color=C_WHITE)

    steps = [
        ("Validate Stars Measure Weights",
         "Cross-reference the 6 POC measures against the current CMS Stars Technical Notes. "
         "Update weights and expand to the full measure set. Estimated: 1–2 days.",
         "Week 1"),
        ("Run First Live Analysis & Stakeholder Review",
         "Execute the pipeline against the full target site content library. "
         "Review output with content strategy team. Identify quick wins to ship immediately.",
         "Week 2"),
        ("Define Automation & Ownership",
         "Agree on run cadence (weekly / monthly), report distribution, "
         "and which team owns the content gap backlog. Scope full production build.",
         "Week 3–4"),
    ]

    for i, (title, desc, timing) in enumerate(steps):
        y = 1.65 + i * 1.82
        _add_rect(slide, 0.55, y, 11.6, 1.65,
                  fill=C_TEAL_LT, line=C_WHITE, line_width=0.5, radius=20000)

        # Step number badge
        _add_rect(slide, 0.55, y + 0.32, 0.9, 0.9,
                  fill=C_AMBER, radius=30000)
        _add_text(slide, str(i + 1), 0.55, y + 0.32, 0.9, 0.9,
                  size=22, bold=True, color=C_DARK, align=PP_ALIGN.CENTER)

        # Timing tag
        _add_rect(slide, 10.55, y + 0.5, 1.5, 0.55,
                  fill=C_TEAL, line=C_WHITE, line_width=0.8, radius=10000)
        _add_text(slide, timing, 10.55, y + 0.52, 1.5, 0.48,
                  size=10, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER)

        _add_text(slide, title, 1.65, y + 0.2, 8.7, 0.45,
                  size=13, bold=True, color=C_WHITE)
        _add_text(slide, desc, 1.65, y + 0.72, 8.7, 0.8,
                  size=11, color=C_TEAL_PAL, wrap=True)

    # Footer
    _add_rect(slide, 0, 7.18, 13.33, 0.32, fill=RGBColor(0x00, 0x4A, 0x5C))
    _add_text(slide,
              "Member Content Gap Finder  ·  POC v1.0  ·  March 2026",
              0, 7.2, 13.33, 0.28, size=9, color=C_TEAL_PAL,
              align=PP_ALIGN.CENTER)


# ── Build ──────────────────────────────────────────────────────────────────────

def build():
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    slide_title(prs)
    slide_business_context(prs)
    slide_challenge(prs)
    slide_solution_overview(prs)
    slide_architecture(prs)
    slide_scoring(prs)
    slide_addresses_challenges(prs)
    slide_extensibility(prs)
    slide_next_steps(prs)

    out = "content_gap_finder.pptx"
    prs.save(out)
    print(f"Saved: {out}  ({os.path.getsize(out):,} bytes, {len(prs.slides)} slides)")


if __name__ == "__main__":
    build()
