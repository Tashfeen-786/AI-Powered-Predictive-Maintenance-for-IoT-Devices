#!/usr/bin/env python3
"""Build the 16-slide PowerPoint deck for the predictive maintenance project.

Usage:  python scripts/build_presentation.py
Output: presentation/AI_Predictive_Maintenance_Presentation.pptx
"""
from __future__ import annotations

import pathlib

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "presentation"
OUT = OUT_DIR / "AI_Predictive_Maintenance_Presentation.pptx"

# ---- palette (matches the web app's industrial dark theme) -----------------
BG = RGBColor(0x0D, 0x15, 0x24)
PANEL = RGBColor(0x14, 0x20, 0x36)
FG = RGBColor(0xF1, 0xF5, 0xF9)
MUTED = RGBColor(0x94, 0xA3, 0xB8)
ACCENT = RGBColor(0x4A, 0x9E, 0xFF)   # blue
GREEN = RGBColor(0x2D, 0xD4, 0xA7)
AMBER = RGBColor(0xFF, 0xB0, 0x20)
RED = RGBColor(0xFF, 0x5C, 0x5C)

W, H = Inches(13.333), Inches(7.5)

prs = Presentation()
prs.slide_width, prs.slide_height = W, H
BLANK = prs.slide_layouts[6]


def slide():
    s = prs.slides.add_slide(BLANK)
    bg = s.shapes.add_shape(1, 0, 0, W, H)  # rectangle
    bg.fill.solid()
    bg.fill.fore_color.rgb = BG
    bg.line.fill.background()
    bg.shadow.inherit = False
    return s


def textbox(s, x, y, w, h, text, size=16, color=FG, bold=False,
            align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, italic=False,
            font="Calibri", line_spacing=1.0):
    tb = s.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    lines = text.split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.alignment = align
        p.line_spacing = line_spacing
        for r in p.runs:
            r.font.size = Pt(size)
            r.font.color.rgb = color
            r.font.bold = bold
            r.font.italic = italic
            r.font.name = font
    return tb


def bullets(s, x, y, w, h, items, size=16, color=FG, gap=6):
    tb = s.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = f"•  {item}" if not item.startswith("  ") else f"     {item}"
        p.space_after = Pt(gap)
        for r in p.runs:
            r.font.size = Pt(size)
            r.font.color.rgb = color
            r.font.name = "Calibri"
    return tb


def header(s, title, kicker=""):
    textbox(s, Inches(0.6), Inches(0.35), Inches(12.1), Inches(0.6),
            title, size=30, bold=True)
    bar = s.shapes.add_shape(1, Inches(0.62), Inches(1.02), Inches(1.4), Pt(4))
    bar.fill.solid()
    bar.fill.fore_color.rgb = ACCENT
    bar.line.fill.background()
    bar.shadow.inherit = False
    if kicker:
        textbox(s, Inches(0.6), Inches(1.12), Inches(12.1), Inches(0.4),
                kicker, size=14, color=MUTED)


def footer(s, n):
    textbox(s, Inches(0.6), Inches(7.05), Inches(9), Inches(0.35),
            "AI-Powered Predictive Maintenance System for IoT Devices · "
            "Developed by Mohammad Tashfeen", size=11, color=MUTED)
    textbox(s, Inches(12.4), Inches(7.05), Inches(0.6), Inches(0.35),
            str(n), size=11, color=MUTED, align=PP_ALIGN.RIGHT)


def panel(s, x, y, w, h, fill=PANEL):
    r = s.shapes.add_shape(1, x, y, w, h)
    r.fill.solid()
    r.fill.fore_color.rgb = fill
    r.line.color.rgb = RGBColor(0x25, 0x35, 0x52)
    r.line.width = Pt(1)
    r.shadow.inherit = False
    return r


def image_fit(s, path, x, y, max_w, max_h, border=True):
    """Insert image scaled to fit the box, centred."""
    pic = s.shapes.add_picture(str(path), x, y)
    iw, ih = pic.width, pic.height
    scale = min(max_w / iw, max_h / ih)
    pic.width, pic.height = int(iw * scale), int(ih * scale)
    pic.left = int(x + (max_w - pic.width) / 2)
    pic.top = int(y + (max_h - pic.height) / 2)
    if border:
        pic.line.color.rgb = RGBColor(0x25, 0x35, 0x52)
        pic.line.width = Pt(1)
    return pic


def table(s, x, y, w, h, data, col_w=None, font_size=13, header_fill=ACCENT):
    rows, cols = len(data), len(data[0])
    shape = s.shapes.add_table(rows, cols, x, y, w, h)
    tbl = shape.table
    if col_w:
        for i, cw in enumerate(col_w):
            tbl.columns[i].width = cw
    for ri, row in enumerate(data):
        for ci, val in enumerate(row):
            cell = tbl.cell(ri, ci)
            cell.text = str(val)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            if ri == 0:
                cell.fill.solid()
                cell.fill.fore_color.rgb = header_fill
            else:
                cell.fill.solid()
                cell.fill.fore_color.rgb = PANEL if ri % 2 else RGBColor(0x1A, 0x29, 0x44)
            for p in cell.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(font_size)
                    r.font.name = "Calibri"
                    r.font.bold = ri == 0
                    r.font.color.rgb = RGBColor(0x0D, 0x15, 0x24) if ri == 0 else FG
    return shape


# ============================== SLIDES ======================================

# 1 — title
s = slide()
panel(s, Inches(0.9), Inches(1.2), Inches(11.5), Inches(5.1))
textbox(s, Inches(1.3), Inches(1.7), Inches(10.7), Inches(1.5),
        "AI-Powered Predictive\nMaintenance System for IoT Devices",
        size=40, bold=True, align=PP_ALIGN.CENTER)
textbox(s, Inches(1.3), Inches(3.35), Inches(10.7), Inches(0.5),
        "Developed by Mohammad Tashfeen", size=22, color=AMBER,
        align=PP_ALIGN.CENTER, bold=True)
textbox(s, Inches(1.3), Inches(4.0), Inches(10.7), Inches(1.0),
        "Presentation date: December 2026   ·   Audience: academic review / instructors\n"
        "Purpose: demonstrate an end-to-end predictive-maintenance workflow — "
        "genuine public dataset, trained ML models,\nFlask REST API, virtual IoT "
        "simulation, alerts, and a 22-page monitoring web application",
        size=15, color=MUTED, align=PP_ALIGN.CENTER)
textbox(s, Inches(1.3), Inches(5.35), Inches(10.7), Inches(0.7),
        "Demo disclaimer: student demonstration · public dataset (CC BY 4.0) · "
        "software-only — no physical hardware,\ncloud deployment, or company "
        "affiliation is claimed.", size=13, color=MUTED, align=PP_ALIGN.CENTER,
        italic=True)
footer(s, 1)

# 2 — overview & problem
s = slide(); header(s, "Project Overview & Problem",
                    "From reactive breakdowns to condition-based decisions")
bullets(s, Inches(0.7), Inches(1.6), Inches(6.0), Inches(4.6), [
    "Traditional maintenance = reactive fixes or fixed calendar schedules → "
    "downtime, waste, missed failures",
    "Goal: detect the patterns that precede failure and act early",
    "End-to-end pipeline implemented as working software:",
    "Sensor Data / Public Dataset → Collection → Validation → Cleaning → "
    "Feature Engineering → Model → Failure Prediction → Risk → Alerts → "
    "Dashboard → Maintenance Advice",
    "Runs on any laptop — no hardware required (virtual IoT simulator)",
], size=16)
panel(s, Inches(7.1), Inches(1.6), Inches(5.6), Inches(4.6))
textbox(s, Inches(7.4), Inches(1.8), Inches(5.0), Inches(0.4),
        "What the reviewer will see", size=16, bold=True, color=GREEN)
bullets(s, Inches(7.4), Inches(2.3), Inches(5.0), Inches(3.8), [
    "Real dataset: AI4I 2020 (UCI), 10,000 rows",
    "2 trained models compared (LR vs RF)",
    "Live failure scoring of simulated sensor streams",
    "Dual-layer alerts with acknowledge/resolve",
    "22-page responsive web app + guest access",
    "78 automated tests · 27 genuine screenshots",
], size=15, color=FG)
footer(s, 2)

# 3 — objectives & applications
s = slide(); header(s, "Objectives & Industrial Relevance")
bullets(s, Inches(0.7), Inches(1.6), Inches(6.0), Inches(4.8), [
    "Identify potential machine problems before breakdown",
    "Reduce unexpected downtime and emergency repairs",
    "Improve maintenance planning with risk levels",
    "Monitor equipment condition from live sensor readings",
    "Reduce unnecessary calendar-based maintenance",
    "Make data-driven maintenance decisions",
], size=17)
panel(s, Inches(7.1), Inches(1.6), Inches(5.6), Inches(4.8))
textbox(s, Inches(7.4), Inches(1.8), Inches(5.0), Inches(0.4),
        "Target applications", size=16, bold=True, color=GREEN)
bullets(s, Inches(7.4), Inches(2.3), Inches(5.0), Inches(4.0), [
    "Industrial IoT / smart manufacturing",
    "Motor, fan, pump & conveyor monitoring",
    "Production equipment fault detection",
    "Preventive maintenance optimization",
    "Equipment condition monitoring",
    "Real-time production monitoring",
], size=15)
footer(s, 3)

# 4 — dataset
s = slide(); header(s, "Dataset & Preprocessing",
                    "AI4I 2020 Predictive Maintenance Dataset — UCI · CC BY 4.0")
table(s, Inches(0.7), Inches(1.6), Inches(6.1), Inches(3.0), [
    ["Property", "Value"],
    ["Records × columns", "10,000 × 14"],
    ["Target", "Machine failure (339 = 3.39%)"],
    ["Imbalance", "≈ 28.5 : 1"],
    ["Failure modes", "TWF 46 · HDF 115 · PWF 95 · OSF 98 · RNF 19"],
    ["Quality", "0 missing · 0 duplicates · labels ⊆ {0,1}"],
], col_w=[Inches(2.1), Inches(4.0)], font_size=13)
bullets(s, Inches(0.7), Inches(4.8), Inches(6.1), Inches(2.0), [
    "Cleaning: dtype normalisation, missing-value policy, duplicate check, "
    "physical range validation, IQR inspection (report only), label integrity",
    "Outliers are inspected, never auto-deleted — they may be genuine early "
    "signs of machine problems",
], size=14, color=MUTED)
panel(s, Inches(7.2), Inches(1.6), Inches(5.5), Inches(5.2))
textbox(s, Inches(7.5), Inches(1.8), Inches(5.0), Inches(0.4),
        "Split strategy (anti-leakage)", size=16, bold=True, color=GREEN)
bullets(s, Inches(7.5), Inches(2.3), Inches(4.9), Inches(4.3), [
    "Stratified 80/20 shuffle split, seed 42 → 8,000 train / 2,000 test",
    "5-fold stratified CV on the train partition for model selection",
    "Test partition touched exactly once, after selection",
    "Scaler + one-hot encoder fit inside the sklearn Pipeline on training "
    "folds only",
    "No aggregate / target-derived features; identifiers (UDI, Product ID) "
    "excluded",
    "Cross-sectional data → chronological split & rolling features N/A "
    "(documented, not faked)",
], size=14)
footer(s, 4)

# 5 — feature engineering
s = slide(); header(s, "Feature Engineering & Data Flow")
table(s, Inches(0.7), Inches(1.6), Inches(6.2), Inches(3.4), [
    ["Feature", "Definition"],
    ["air_temperature_k", "Air temperature [K]"],
    ["process_temperature_k", "Process temperature [K]"],
    ["process_air_delta_k", "process − air temperature"],
    ["rotational_speed_rpm", "Spindle speed [rpm]"],
    ["torque_nm", "Torque [Nm]"],
    ["tool_wear_min", "Accumulated tool wear [min]"],
    ["mechanical_power_kw", "torque × rpm / 9549"],
    ["type", "L/M/H — one-hot inside pipeline"],
], col_w=[Inches(2.6), Inches(3.6)], font_size=12)
panel(s, Inches(7.3), Inches(1.6), Inches(5.4), Inches(3.4))
textbox(s, Inches(7.6), Inches(1.8), Inches(4.8), Inches(0.4),
        "Inference-time input mapping", size=15, bold=True, color=GREEN)
bullets(s, Inches(7.6), Inches(2.3), Inches(4.8), Inches(2.6), [
    "temperature in °C → converted to K (required)",
    "process temp = air + training-median delta if omitted",
    "torque = current × 2.5 Nm/A when only current is given",
    "rpm / wear default to training medians",
    "vibration / current / humidity drive the threshold-alert layer",
], size=13.5)
textbox(s, Inches(0.7), Inches(5.3), Inches(12.0), Inches(1.4),
        "Data flow:  simulator / API payload  →  validation  →  feature builder "
        "(training medians & temperature calibration from training_context.json)\n"
        "→  sklearn Pipeline (StandardScaler + OneHotEncoder + RandomForest)  →  "
        "score  →  risk band  →  alerts  →  SQLite  →  dashboard",
        size=15, color=MUTED)
footer(s, 5)

# 6 — ML approach
s = slide(); header(s, "Machine-Learning Approach",
                    "Implemented: Logistic Regression + Random Forest (Option B)")
bullets(s, Inches(0.7), Inches(1.65), Inches(6.1), Inches(4.4), [
    "Why no LSTM: the dataset is cross-sectional — one row per unit, no "
    "timestamps, no sequences. Training a recurrent model would require "
    "fabricating data.",
    "Documented as an explicit limitation (Model Information page + model card).",
    "Selection rule: highest mean 5-fold CV ROC-AUC, tie-break failure recall "
    "— never accuracy alone (28.5:1 imbalance makes accuracy meaningless).",
    "Both models trained with identical splits; final numbers reported on the "
    "untouched 2,000-sample test set.",
    "Risk bands derived from held-out score distributions: "
    "<0.35 normal · <0.752 warning · ≥0.752 high (UI bands, not calibrated "
    "probabilities).",
], size=15.5)
panel(s, Inches(7.2), Inches(1.65), Inches(5.5), Inches(4.4))
textbox(s, Inches(7.5), Inches(1.85), Inches(5.0), Inches(0.4),
        "Training facts (actual run)", size=16, bold=True, color=GREEN)
bullets(s, Inches(7.5), Inches(2.35), Inches(4.9), Inches(3.5), [
    "Seed 42 · Python 3.13 · scikit-learn 1.6.1",
    "8,000 train / 2,000 test, failure rate 3.39% vs 3.40%",
    "Selected: RandomForest (200 trees, joblib-persisted)",
    "Inference: 57.3 ms mean, 59.9 ms p95 (single row)",
    "Artifacts: pipeline.joblib + model_card.json + metrics.json",
    "Figures: distributions, CM, ROC/PR, comparison, importance, scores",
], size=14)
footer(s, 6)

# 7 — results
s = slide(); header(s, "Results: Logistic Regression vs Random Forest")
table(s, Inches(0.7), Inches(1.55), Inches(12.0), Inches(4.5), [
    ["Metric", "Logistic Regression (baseline)", "Random Forest (selected)"],
    ["CV ROC-AUC (5-fold)", "0.9196 ± 0.0121", "0.9797 ± 0.0116"],
    ["Test accuracy", "0.8585", "0.9905"],
    ["Test recall (failure)", "0.8676", "0.7794"],
    ["Test precision (failure)", "0.1772", "0.9298"],
    ["Test F1 (failure)", "0.2943", "0.8480"],
    ["Test ROC-AUC / PR-AUC", "0.9340 / 0.4659", "0.9743 / 0.8613"],
    ["Confusion matrix", "TN 1658 · FP 274 · FN 9 · TP 59",
     "TN 1928 · FP 4 · FN 15 · TP 53"],
], col_w=[Inches(3.2), Inches(4.4), Inches(4.4)], font_size=13)
textbox(s, Inches(0.7), Inches(6.2), Inches(12.0), Inches(0.7),
        "Trade-off (honest): Logistic Regression misses only 9 failures but raises "
        "274 false alarms — ~68× more unnecessary inspections. Random Forest "
        "keeps failure recall at 0.78 with just 4 false positives.",
        size=14.5, color=AMBER)
footer(s, 7)

# 8 — evaluation figures
s = slide(); header(s, "Model Evaluation",
                    "ROC/PR curves and confusion matrix from the actual test set")
fig_roc = ROOT / "outputs" / "05_roc_pr_curves.png"
fig_cm = ROOT / "outputs" / "04_confusion_matrix.png"
if fig_roc.exists():
    image_fit(s, fig_roc, Inches(0.6), Inches(1.55), Inches(6.4), Inches(4.4))
if fig_cm.exists():
    image_fit(s, fig_cm, Inches(7.2), Inches(1.55), Inches(5.6), Inches(4.4))
textbox(s, Inches(0.7), Inches(6.15), Inches(12.0), Inches(0.7),
        "Threshold 0.5 · RF separates failure scores (0.60–1.0) from normal "
        "(0.00–0.16) · LR shows the cost of imbalance: 274 false positives.",
        size=14, color=MUTED)
footer(s, 8)

# 9 — prediction demo
s = slide(); header(s, "Failure Prediction — Live Demo Screen",
                    "Manual what-if scoring through the real API")
img = ROOT / "screenshots" / "19_Prediction_Result.png"
if img.exists():
    image_fit(s, img, Inches(1.4), Inches(1.5), Inches(10.5), Inches(4.9))
textbox(s, Inches(0.7), Inches(6.5), Inches(12.0), Inches(0.5),
        "Dataset failure row → model score 0.9832 → High risk · disclaimer and "
        "warnings displayed with every result (never a hardcoded verdict).",
        size=14, color=MUTED, align=PP_ALIGN.CENTER)
footer(s, 9)

# 10 — simulation
s = slide(); header(s, "Virtual IoT Simulation",
                    "6 machines × 6 scenarios — no hardware required")
img = ROOT / "screenshots" / "16_Vibration_Scenario.png"
if img.exists():
    image_fit(s, img, Inches(0.6), Inches(1.5), Inches(7.6), Inches(4.9))
panel(s, Inches(8.5), Inches(1.5), Inches(4.3), Inches(4.9))
textbox(s, Inches(8.8), Inches(1.7), Inches(3.8), Inches(0.4),
        "Scenarios A – F", size=16, bold=True, color=GREEN)
bullets(s, Inches(8.8), Inches(2.2), Inches(3.8), Inches(4.0), [
    "A Normal — baseline + noise",
    "B Overheating — temperature rise",
    "C Vibration — 4.5→7 mm/s ramp",
    "D Current fluctuation — load swings",
    "E Combined degradation",
    "F Failure-risk — model raises the alert",
    "Controls: start/pause/resume/stop/reset, 0.5×–4× speed, live switch",
], size=13.5)
footer(s, 10)

# 11 — alerts
s = slide(); header(s, "Alert Management & Maintenance Advice",
                    "Model alerts + documented sensor thresholds")
img = ROOT / "screenshots" / "20_Alert_Management.png"
if img.exists():
    image_fit(s, img, Inches(0.6), Inches(1.5), Inches(7.8), Inches(4.9))
panel(s, Inches(8.7), Inches(1.5), Inches(4.1), Inches(4.9))
textbox(s, Inches(9.0), Inches(1.7), Inches(3.6), Inches(0.4),
        "Dual-layer design", size=16, bold=True, color=GREEN)
bullets(s, Inches(9.0), Inches(2.2), Inches(3.6), Inches(4.0), [
    "Model layer — failure predicted / high risk",
    "Threshold layer — temperature ≥28.5/30 °C, vibration ≥4.5/7 mm/s, "
    "current ±30/50%, humidity 30–70%",
    "Lifecycle: new → acknowledged → resolved with history",
    "Each alert: ID, sensor, readings, model verdict, timestamp",
    "Software inspection suggestions only — no motor control",
], size=13)
footer(s, 11)

# 12 — website
s = slide(); header(s, "Monitoring Website (22 pages)",
                    "Guest access: “Continue as Guest” — name: Mohammad Tashfeen")
img = ROOT / "screenshots" / "05_Dashboard.png"
if img.exists():
    image_fit(s, img, Inches(0.6), Inches(1.5), Inches(7.8), Inches(4.9))
panel(s, Inches(8.7), Inches(1.5), Inches(4.1), Inches(4.9))
textbox(s, Inches(9.0), Inches(1.7), Inches(3.6), Inches(0.4),
        "Pages", size=16, bold=True, color=GREEN)
bullets(s, Inches(9.0), Inches(2.15), Inches(3.6), Inches(4.2), [
    "Homepage, Login, Signup, Guest",
    "Dashboard · Equipment · Sensors",
    "Simulation · Historical data",
    "Dataset · Preprocessing · Model · Evaluation",
    "Prediction · Results · Alerts",
    "Maintenance · Reports",
    "Profile · Settings · Help (+404/500)",
    "Responsive · live Chart.js streams",
], size=13)
footer(s, 12)

# 13 — architecture & tech
s = slide(); header(s, "Technology & Architecture")
table(s, Inches(0.7), Inches(1.55), Inches(5.9), Inches(3.6), [
    ["Layer", "Technology"],
    ["Data", "Pandas · NumPy"],
    ["ML", "Scikit-learn (LR, RandomForest)"],
    ["Viz", "Matplotlib · Seaborn · Chart.js"],
    ["Backend", "Flask · REST API · session auth"],
    ["Storage", "SQLite (users, readings, alerts…)"],
    ["Messaging", "MQTT-ready module + local fallback"],
    ["Testing", "Pytest (78) · Playwright (27 shots)"],
], col_w=[Inches(1.7), Inches(4.2)], font_size=13)
panel(s, Inches(7.0), Inches(1.55), Inches(5.7), Inches(3.6))
textbox(s, Inches(7.3), Inches(1.75), Inches(5.1), Inches(0.4),
        "Runtime path", size=15, bold=True, color=GREEN)
bullets(s, Inches(7.3), Inches(2.25), Inches(5.1), Inches(2.8), [
    "Simulator tick → publish iot/<id>/telemetry",
    "Backend subscriber → validate → predict",
    "→ record reading/prediction → dual-layer alerts",
    "→ SQLite → polled JSON → live dashboard charts",
    "Same code path an external sensor/MQTT source would use",
], size=14)
textbox(s, Inches(0.7), Inches(5.5), Inches(12.0), Inches(1.2),
        "Security: PBKDF2 password hashing (200k iterations) · CSRF on forms · "
        "HttpOnly SameSite cookies · 64 KB request cap · no hardcoded secrets · "
        "parameterised SQL.", size=14.5, color=MUTED)
footer(s, 13)

# 14 — testing
s = slide(); header(s, "Testing & Quality Assurance")
panel(s, Inches(0.7), Inches(1.6), Inches(3.7), Inches(2.0))
textbox(s, Inches(0.9), Inches(1.85), Inches(3.3), Inches(0.9),
        "78 / 78", size=40, bold=True, color=GREEN, align=PP_ALIGN.CENTER)
textbox(s, Inches(0.9), Inches(2.75), Inches(3.3), Inches(0.7),
        "pytest tests passing\n(unit + integration, ~7 s)", size=14, color=MUTED,
        align=PP_ALIGN.CENTER)
panel(s, Inches(4.8), Inches(1.6), Inches(3.7), Inches(2.0))
textbox(s, Inches(5.0), Inches(1.85), Inches(3.3), Inches(0.9),
        "27 / 27", size=40, bold=True, color=ACCENT, align=PP_ALIGN.CENTER)
textbox(s, Inches(5.0), Inches(2.75), Inches(3.3), Inches(0.7),
        "genuine screenshots captured\nfrom the live app (Playwright)",
        size=14, color=MUTED, align=PP_ALIGN.CENTER)
panel(s, Inches(8.9), Inches(1.6), Inches(3.7), Inches(2.0))
textbox(s, Inches(9.1), Inches(1.85), Inches(3.3), Inches(0.9),
        "22 + 6", size=40, bold=True, color=AMBER, align=PP_ALIGN.CENTER)
textbox(s, Inches(9.1), Inches(2.75), Inches(3.3), Inches(0.7),
        "web pages + JSON API\nendpoint families", size=14, color=MUTED,
        align=PP_ALIGN.CENTER)
bullets(s, Inches(0.7), Inches(4.0), Inches(12.0), Inches(2.6), [
    "Coverage: dataset integrity & split disjointness · feature/leakage checks · "
    "model persistence & card consistency · API happy-path and every error path · "
    "simulation controls and all six scenarios · alert thresholds/lifecycle · "
    "auth, CSRF, guest mode, verification tokens",
    "Hermetic: every test runs on a temporary database — the demo data and "
    "trained artifacts are never mutated",
    "Browser verification: capture script drives the real UI (starts scenarios, "
    "runs a genuine model prediction, waits for real alerts) — no mocked screens",
], size=15)
footer(s, 14)

# 15 — limitations
s = slide(); header(s, "Hardware, Safety & Honest Limitations")
bullets(s, Inches(0.7), Inches(1.6), Inches(12.0), Inches(5.2), [
    "No physical hardware is connected or claimed — the virtual simulator is the "
    "primary architecture (optional wiring for Raspberry Pi/DHT11/SW-420/ACS712/"
    "MCP3008/ESP8266 documented as future integration only)",
    "No motor shutdown / safety interlock code exists — advice is a software "
    "suggestion for a human operator; this is a student demo, not a certified "
    "control system",
    "Dataset is synthetic (simulated turbofan units) and cross-sectional → no "
    "LSTM/time-series modelling, no failure lead-time analysis",
    "Model scores are not calibrated probabilities — risk bands are display "
    "categories; test recall(failure) 0.78 means ~22% of failures would be missed "
    "at threshold 0.5",
    "MQTT runs in documented local-fallback mode (no broker in this environment); "
    "Google OAuth and real email delivery stay disabled until real credentials "
    "exist — nothing is faked",
    "No cloud/public deployment is claimed; no company endorsement implied",
], size=15.5)
footer(s, 15)

# 16 — future work / conclusion
s = slide(); header(s, "Future Work & Conclusion")
bullets(s, Inches(0.7), Inches(1.6), Inches(6.2), Inches(4.8), [
    "Sequence models (LSTM/transformers) on genuine run-to-failure time-series "
    "data with chronological splits",
    "Probability calibration (Platt/Isotonic) + cost-sensitive thresholds",
    "Real MQTT broker + ESP32/Raspberry Pi bridge (code path already isolated)",
    "Email/Slack alert notifications; per-user routing",
    "Concept-drift monitoring and automated retraining",
    "HTTPS/OAuth production deployment (guide provided)",
], size=15.5)
panel(s, Inches(7.2), Inches(1.6), Inches(5.5), Inches(4.8))
textbox(s, Inches(7.5), Inches(1.85), Inches(5.0), Inches(0.5),
        "Conclusion", size=18, bold=True, color=GREEN)
textbox(s, Inches(7.5), Inches(2.4), Inches(4.9), Inches(3.6),
        "A complete, honest predictive-maintenance pipeline:\n\n"
        "• real public dataset & trained models\n"
        "• measurable results (0.974 ROC-AUC)\n"
        "• live IoT-style simulation & alerts\n"
        "• professional 22-page web application\n"
        "• 78 tests · 27 screenshots · full docs\n\n"
        "Everything runs offline on CPU.",
        size=15.5, color=FG)
textbox(s, Inches(0.7), Inches(6.55), Inches(12.0), Inches(0.5),
        "Developed by Mohammad Tashfeen  ·  Thank you — questions welcome",
        size=18, bold=True, color=AMBER, align=PP_ALIGN.CENTER)
footer(s, 16)

OUT_DIR.mkdir(parents=True, exist_ok=True)
prs.save(str(OUT))
print(f"saved {OUT} with {len(prs.slides._sldIdLst)} slides")
