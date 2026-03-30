"""
CMS Stars ratings measure definitions and associated health keywords.

This is the core business logic that drives prioritisation.
GapAnalysisAgent scores every identified content gap against this mapping
using a 3-factor weighted scoring model:

    TOTAL SCORE = stars_weight_score + search_demand_score + content_effort_score

    Stars Weight score:  High=3, Medium=2, Low=1, None=0
    Search Demand score: result_count 7-10=3, 4-6=2, 1-3=1  (from SerpAPI)
    Content Effort score (inverted — easy content scores higher, faster to ship):
        Easy=3  (FAQ, checklist, short guide — can be published in days)
        Medium=2 (long-form article, infographic — one to two weeks)
        Hard=1  (video series, interactive tool — months of production)

Priority assignment:
    Score 7-9 → Priority 1 — Immediate action recommended
    Score 4-6 → Priority 2 — Plan for next quarter
    Score 1-3 → Priority 3 — Opportunistic
"""

STARS_MEASURES: dict[str, dict] = {
    "C01": {
        "name": "Breast Cancer Screening",
        "keywords": ["mammogram", "breast cancer screening", "mammography"],
        "weight": "high",
        # Short FAQ (when to screen, Medicare coverage) — no clinical depth required
        "content_effort": 3,  # Easy
    },
    "C07": {
        "name": "Colorectal Cancer Screening",
        "keywords": ["colonoscopy", "colon cancer screening", "colorectal"],
        "weight": "high",
        # FAQ covering Medicare coverage, prep, and timing — straightforward
        "content_effort": 3,  # Easy
    },
    "C09": {
        "name": "Controlling Blood Sugar (Diabetes)",
        "keywords": ["A1C", "blood sugar", "diabetes management", "HbA1c"],
        "weight": "high",
        # Requires clinical accuracy about A1C targets, lifestyle changes
        "content_effort": 2,  # Medium
    },
    "C10": {
        "name": "Blood Pressure Control",
        "keywords": ["blood pressure", "hypertension", "systolic"],
        "weight": "high",
        # Multiple treatment options (lifestyle + medication) — moderate complexity
        "content_effort": 2,  # Medium
    },
    "D08": {
        "name": "Medication Adherence",
        "keywords": ["medication adherence", "taking medications", "pill reminder"],
        "weight": "medium",
        # Practical tips and checklists — no deep clinical content needed
        "content_effort": 3,  # Easy
    },
    "D10": {
        "name": "Statin Use in Persons with Cardiovascular Disease",
        "keywords": ["statin", "cholesterol medication", "heart disease medication"],
        "weight": "medium",
        # Clinical content about statins requires medical review and precision
        "content_effort": 1,  # Hard
    },
}

# Human-readable labels for content_effort scores
CONTENT_EFFORT_LABELS: dict[int, str] = {3: "Easy", 2: "Medium", 1: "Hard"}
