"""
High-Contrast Bento Command Center Theme Engine & UI Components for SolveMate AI.
Full widget-level theme sync for Obsidian Crimson (Dark) and High-Contrast Cream & Crimson (Light).
"""

import html
from typing import Any

import streamlit as st

THEMES: dict[str, dict[str, str]] = {
    "Obsidian Crimson": {
        "scheme": "dark",
        "bg": "#07090F",
        "bg_grad": (
            "radial-gradient(circle at 12% 6%, rgba(225, 29, 72, 0.16), transparent 36%), "
            "radial-gradient(circle at 88% 12%, rgba(56, 189, 248, 0.08), transparent 34%), "
            "#07090F"
        ),
        "sidebar_bg": "#0C1018",
        "card_bg": "rgba(18, 23, 36, 0.92)",
        "card_solid": "#131928",
        "card_elevated": "#161D2F",
        "border": "rgba(148, 163, 184, 0.24)",
        "border_strong": "rgba(203, 213, 225, 0.36)",
        "border_box": "rgba(244, 63, 94, 0.38)",
        "border_hover": "rgba(244, 63, 94, 0.85)",
        "text": "#F8FAFC",
        "muted": "#CBD5E1",
        "accent": "#E11D48",
        "accent_hover": "#F43F5E",
        "accent_soft": "rgba(225, 29, 72, 0.20)",
        "accent_glow": "0 8px 24px rgba(225, 29, 72, 0.34)",
        "chip_text": "#FFE4E6",
        "btn_bg": "#151B2B",
        "btn_hover": "#1E263D",
        "btn_text": "#F8FAFC",
        "input_bg": "#101523",
        "input_text": "#F8FAFC",
        "placeholder": "#94A3B8",
        "dropdown_bg": "#121828",
        "dropdown_hover": "#1F2840",
        "code_bg": "rgba(255, 255, 255, 0.10)",
        "code_text": "#F8FAFC",
        "info_bg": "rgba(56, 189, 248, 0.16)",
        "info_border": "rgba(56, 189, 248, 0.42)",
        "info_text": "#E0F2FE",
        "bottom_bg": "#090C14",
        "bottom_border": "rgba(148, 163, 184, 0.26)",
        "success": "#34D399",
        "success_soft": "rgba(16, 185, 129, 0.18)",
        "warn": "#FBBF24",
        "warn_soft": "rgba(245, 158, 11, 0.18)",
        "shadow_sm": "0 4px 14px rgba(0, 0, 0, 0.32)",
        "shadow_md": "0 12px 32px rgba(0, 0, 0, 0.45)",
        "scroll_thumb": "rgba(148, 163, 184, 0.36)",
    },
    "Cream & Crimson": {
        "scheme": "light",
        "bg": "#FBF7F1",
        "bg_grad": (
            "radial-gradient(circle at 8% 4%, rgba(190, 18, 60, 0.08), transparent 36%), "
            "radial-gradient(circle at 92% 8%, rgba(217, 119, 6, 0.06), transparent 34%), "
            "#FBF7F1"
        ),
        "sidebar_bg": "#EFE6D8",
        "card_bg": "#FFFFFF",
        "card_solid": "#FFFFFF",
        "card_elevated": "#FFFFFF",
        "border": "#A8A29E",
        "border_strong": "#292524",
        "border_box": "#9F1239",
        "border_hover": "#881337",
        "text": "#0B0B0D",
        "muted": "#1C1917",
        "accent": "#BE123C",
        "accent_hover": "#881337",
        "accent_soft": "#FFE4E6",
        "accent_glow": "0 6px 20px rgba(159, 18, 57, 0.28)",
        "chip_text": "#881337",
        "btn_bg": "#FFFFFF",
        "btn_hover": "#FFE4E6",
        "btn_text": "#0B0B0D",
        "input_bg": "#FFFFFF",
        "input_text": "#0B0B0D",
        "placeholder": "#44403C",
        "dropdown_bg": "#FFFFFF",
        "dropdown_hover": "#FFE4E6",
        "code_bg": "#FFE4E6",
        "code_text": "#881337",
        "info_bg": "#E0F2FE",
        "info_border": "#0369A1",
        "info_text": "#0C4A6E",
        "bottom_bg": "#FBF7F1",
        "bottom_border": "#292524",
        "success": "#065F46",
        "success_soft": "#D1FAE5",
        "warn": "#92400E",
        "warn_soft": "#FEF3C7",
        "shadow_sm": "0 2px 8px rgba(12, 10, 9, 0.08)",
        "shadow_md": "0 8px 22px rgba(12, 10, 9, 0.12)",
        "scroll_thumb": "#57534E",
    },
}


def inject_custom_css(theme_name: str = "Obsidian Crimson") -> None:
    """Inject high-contrast Bento UI styling across all Streamlit widgets and containers."""
    t = THEMES.get(theme_name, THEMES["Obsidian Crimson"])

    css = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root {{
    color-scheme: {t["scheme"]};
    --sm-bg: {t["bg"]};
    --sm-sidebar: {t["sidebar_bg"]};
    --sm-card: {t["card_bg"]};
    --sm-card-solid: {t["card_solid"]};
    --sm-card-elevated: {t["card_elevated"]};
    --sm-border: {t["border"]};
    --sm-border-strong: {t["border_strong"]};
    --sm-border-box: {t["border_box"]};
    --sm-border-hover: {t["border_hover"]};
    --sm-text: {t["text"]};
    --sm-muted: {t["muted"]};
    --sm-accent: {t["accent"]};
    --sm-accent-hover: {t["accent_hover"]};
    --sm-accent-soft: {t["accent_soft"]};
    --sm-chip-text: {t["chip_text"]};
    --sm-btn-bg: {t["btn_bg"]};
    --sm-btn-hover: {t["btn_hover"]};
    --sm-btn-text: {t["btn_text"]};
    --sm-input-bg: {t["input_bg"]};
    --sm-input-text: {t["input_text"]};
    --sm-placeholder: {t["placeholder"]};
    --sm-dropdown-bg: {t["dropdown_bg"]};
    --sm-dropdown-hover: {t["dropdown_hover"]};
    --sm-code-bg: {t["code_bg"]};
    --sm-code-text: {t["code_text"]};
    --sm-info-bg: {t["info_bg"]};
    --sm-info-border: {t["info_border"]};
    --sm-info-text: {t["info_text"]};
    --sm-bottom-bg: {t["bottom_bg"]};
    --sm-bottom-border: {t["bottom_border"]};
    --sm-success: {t["success"]};
    --sm-success-soft: {t["success_soft"]};
    --sm-warn: {t["warn"]};
    --sm-warn-soft: {t["warn_soft"]};
    --sm-shadow-sm: {t["shadow_sm"]};
    --sm-shadow-md: {t["shadow_md"]};
}}

html, body, [class*="css"] {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    color: var(--sm-text);
}}

code, pre {{
    font-family: 'JetBrains Mono', monospace !important;
}}

.stApp,
[data-testid="stAppViewContainer"],
[data-testid="stMain"] {{
    background: {t["bg_grad"]} !important;
    color: var(--sm-text) !important;
}}

header[data-testid="stHeader"] {{
    background: transparent !important;
}}

[data-testid="stToolbar"] button,
[data-testid="stToolbar"] svg,
[data-testid="stSidebarCollapseButton"] button,
[data-testid="stSidebarCollapseButton"] svg,
[data-testid="collapsedControl"] button,
[data-testid="collapsedControl"] svg {{
    color: var(--sm-text) !important;
    fill: var(--sm-text) !important;
}}

.block-container {{
    padding-top: 1.3rem !important;
    padding-bottom: 3rem !important;
    max-width: 1280px;
}}

::-webkit-scrollbar {{ width: 8px; height: 8px; }}
::-webkit-scrollbar-track {{ background: transparent; }}
::-webkit-scrollbar-thumb {{ background: {t["scroll_thumb"]}; border-radius: 999px; }}

/* High-Contrast Typography & Labels */
h1, h2, h3, h4, h5, h6,
.stMarkdown, .stMarkdown p, .stMarkdown li, .stMarkdown strong,
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] p,
[data-testid="stCheckbox"] label p,
[data-testid="stToggle"] label p,
[data-testid="stRadio"] label p {{
    color: var(--sm-text) !important;
}}

[data-testid="stCaptionContainer"],
[data-testid="stCaptionContainer"] p {{
    color: var(--sm-muted) !important;
    font-weight: 700 !important;
    letter-spacing: 0.03em !important;
}}

/* Inline Code & Code Blocks */
.stMarkdown code, p code, li code {{
    background: var(--sm-code-bg) !important;
    color: var(--sm-code-text) !important;
    padding: 0.14rem 0.44rem !important;
    border-radius: 6px !important;
    font-size: 0.85em !important;
    font-weight: 600 !important;
    border: 1px solid var(--sm-border-box) !important;
}}

[data-testid="stCode"], [data-testid="stCode"] pre {{
    background: var(--sm-card-solid) !important;
    color: var(--sm-text) !important;
    border: 1.5px solid var(--sm-border-strong) !important;
    border-radius: 12px !important;
}}

/* Sidebar Styling */
section[data-testid="stSidebar"] {{
    background: var(--sm-sidebar) !important;
    border-right: 1.5px solid var(--sm-border-strong) !important;
}}
section[data-testid="stSidebar"] hr {{
    border-color: var(--sm-border) !important;
}}

/* Brand Header inside Sidebar */
.sm-brand {{
    padding: 0.85rem 0.95rem;
    border-radius: 15px;
    background: var(--sm-card-solid);
    border: 1.8px solid var(--sm-border-box);
    box-shadow: var(--sm-shadow-sm);
    margin-bottom: 1rem;
}}
.sm-brand-title {{
    font-size: 1.24rem;
    font-weight: 800;
    letter-spacing: -0.02em;
    display: flex;
    align-items: center;
    gap: 0.5rem;
    margin: 0;
    color: var(--sm-text);
}}
.sm-brand-dot {{
    width: 10px;
    height: 10px;
    border-radius: 999px;
    background: var(--sm-accent);
    box-shadow: 0 0 12px var(--sm-accent);
    display: inline-block;
}}
.sm-brand-sub {{
    font-size: 0.70rem;
    color: var(--sm-muted);
    margin-top: 0.28rem;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    font-weight: 700;
}}

/* Status Card inside Sidebar */
.sm-status-card {{
    padding: 0.82rem 0.92rem;
    border-radius: 14px;
    background: var(--sm-card-solid);
    border: 1.5px solid var(--sm-border-strong);
    box-shadow: var(--sm-shadow-sm);
    margin-top: 0.55rem;
}}
.sm-status-meta {{
    margin-top: 0.6rem;
    font-size: 0.78rem;
    font-weight: 600;
    color: var(--sm-muted);
    line-height: 1.75;
}}
.sm-code-pill {{
    display: inline-block;
    background: var(--sm-code-bg);
    color: var(--sm-code-text);
    border: 1px solid var(--sm-border-box);
    padding: 0.05rem 0.44rem;
    border-radius: 6px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.75rem;
    font-weight: 600;
}}
.sm-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    font-size: 0.73rem;
    font-weight: 700;
    padding: 0.22rem 0.64rem;
    border-radius: 999px;
    letter-spacing: 0.03em;
}}
.sm-pill-ok {{
    background: var(--sm-success-soft);
    color: var(--sm-success);
    border: 1.5px solid var(--sm-success);
}}
.sm-pill-err {{
    background: var(--sm-accent-soft);
    color: var(--sm-chip-text);
    border: 1.5px solid var(--sm-accent);
}}
.sm-pulse {{
    width: 7px;
    height: 7px;
    border-radius: 999px;
    background: currentColor;
    animation: smPulse 1.8s infinite;
}}
@keyframes smPulse {{
    0%, 100% {{ opacity: 1; transform: scale(1); }}
    50% {{ opacity: 0.45; transform: scale(1.3); }}
}}

/* Hero Banner */
.sm-hero {{
    position: relative;
    overflow: hidden;
    padding: 1.35rem 1.6rem;
    border-radius: 18px;
    background: var(--sm-card-solid);
    border: 1.8px solid var(--sm-border-box);
    box-shadow: var(--sm-shadow-md);
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    margin-bottom: 1.25rem;
}}
.sm-hero::before {{
    content: "";
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 4px;
    background: linear-gradient(90deg, var(--sm-accent) 0%, transparent 82%);
}}
.sm-hero-title {{
    font-size: 1.74rem;
    font-weight: 800;
    letter-spacing: -0.025em;
    margin: 0;
    color: var(--sm-text);
}}
.sm-hero-sub {{
    font-size: 0.94rem;
    font-weight: 500;
    color: var(--sm-muted);
    margin: 0.25rem 0 0 0;
}}
.sm-chip-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
}}
.sm-chip {{
    font-size: 0.74rem;
    font-weight: 700;
    padding: 0.3rem 0.74rem;
    border-radius: 999px;
    background: var(--sm-accent-soft);
    color: var(--sm-chip-text);
    border: 1.5px solid var(--sm-border-box);
}}

/* KPI Telemetry Grid */
.sm-kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.95rem;
    margin-bottom: 1.3rem;
}}
@media (max-width: 900px) {{
    .sm-kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}
.sm-kpi {{
    position: relative;
    padding: 1.05rem 1.2rem;
    border-radius: 16px;
    background: var(--sm-card-solid);
    border: 1.5px solid var(--sm-border-strong);
    box-shadow: var(--sm-shadow-sm);
    transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
}}
.sm-kpi:hover {{
    transform: translateY(-2px);
    border-color: var(--sm-border-hover);
    box-shadow: var(--sm-shadow-md);
}}
.sm-kpi-top {{
    display: flex;
    align-items: center;
    justify-content: space-between;
}}
.sm-kpi-label {{
    font-size: 0.74rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--sm-muted);
    font-weight: 800;
}}
.sm-kpi-dot {{
    width: 8px;
    height: 8px;
    border-radius: 999px;
    background: var(--sm-accent);
}}
.sm-kpi-value {{
    font-size: 1.85rem;
    font-weight: 800;
    margin-top: 0.25rem;
    color: var(--sm-text);
    line-height: 1.15;
}}
.sm-kpi-foot {{
    font-size: 0.78rem;
    font-weight: 500;
    color: var(--sm-muted);
    margin-top: 0.28rem;
}}

/* Section Label with Accent Bar */
.sm-sec-head {{
    display: flex;
    align-items: center;
    gap: 0.55rem;
    margin: 0.25rem 0 0.75rem 0;
}}
.sm-sec-bar {{
    width: 4.5px;
    height: 19px;
    border-radius: 999px;
    background: var(--sm-accent);
}}
.sm-sec-title {{
    font-size: 1.14rem;
    font-weight: 800;
    letter-spacing: -0.015em;
    color: var(--sm-text);
    margin: 0;
}}

/* Elevated Bento Boxes */
[class*="st-key-bento_"] {{
    background: var(--sm-card-elevated) !important;
    border: 1.8px solid var(--sm-border-strong) !important;
    border-radius: 18px !important;
    padding: 1.15rem 1.2rem !important;
    box-shadow: var(--sm-shadow-sm) !important;
    transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease !important;
    margin-bottom: 0.85rem !important;
}}
[class*="st-key-bento_"]:hover {{
    border-color: var(--sm-border-hover) !important;
    box-shadow: var(--sm-shadow-md) !important;
    transform: translateY(-2px);
}}
[class*="st-key-bento_cmdbar"] {{
    border: 1.8px solid var(--sm-border-box) !important;
    padding: 1.05rem 1.25rem !important;
}}
[class*="st-key-bento_cmdbar"]:hover {{
    transform: none !important;
}}

/* Bento Card Inner Header */
.sm-bento-head {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.6rem;
    margin-bottom: 0.55rem;
}}
.sm-bento-icon-wrap {{
    display: flex;
    align-items: center;
    gap: 0.6rem;
}}
.sm-bento-icon {{
    width: 36px;
    height: 36px;
    border-radius: 10px;
    background: var(--sm-accent-soft);
    border: 1.5px solid var(--sm-border-box);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 1.05rem;
}}
.sm-bento-title {{
    font-size: 1rem;
    font-weight: 800;
    color: var(--sm-text);
    line-height: 1.2;
}}
.sm-bento-tag {{
    font-size: 0.69rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    padding: 0.18rem 0.56rem;
    border-radius: 999px;
    background: var(--sm-accent-soft);
    color: var(--sm-chip-text);
    border: 1.5px solid var(--sm-border-box);
    white-space: nowrap;
}}
.sm-bento-desc {{
    font-size: 0.86rem;
    font-weight: 500;
    color: var(--sm-muted);
    line-height: 1.5;
    min-height: 2.6rem;
    margin-bottom: 0.75rem;
}}

/* Subsystem Matrix */
.sm-sys-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.55rem;
    margin-top: 0.35rem;
}}
.sm-sys-item {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.55rem 0.72rem;
    border-radius: 10px;
    background: var(--sm-bg);
    border: 1.5px solid var(--sm-border);
    font-size: 0.78rem;
    font-weight: 700;
    color: var(--sm-text);
}}
.sm-sys-ok {{
    color: var(--sm-success);
    font-size: 0.72rem;
    font-weight: 800;
}}
.sm-sys-warn {{
    color: var(--sm-warn);
    font-size: 0.72rem;
    font-weight: 800;
}}

/* Bordered Containers */
[data-testid="stVerticalBlockBorderWrapper"] {{
    background: var(--sm-card-solid) !important;
    border: 1.8px solid var(--sm-border-strong) !important;
    border-radius: 16px !important;
    box-shadow: var(--sm-shadow-sm) !important;
}}

/* LangGraph Pipeline Stepper */
.sm-stepper {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.7rem;
    margin: 0.85rem 0 1.25rem 0;
}}
@media (max-width: 800px) {{
    .sm-stepper {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}
.sm-step {{
    padding: 0.85rem 0.95rem;
    border-radius: 14px;
    background: var(--sm-card-solid);
    border: 1.5px solid var(--sm-border-strong);
    box-shadow: var(--sm-shadow-sm);
}}
.sm-step-done {{
    border-color: var(--sm-success);
    background: var(--sm-success-soft);
}}
.sm-step-warn {{
    border-color: var(--sm-warn);
    background: var(--sm-warn-soft);
}}
.sm-step-num {{
    font-size: 0.70rem;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--sm-muted);
}}
.sm-step-name {{
    font-size: 0.94rem;
    font-weight: 800;
    color: var(--sm-text);
    margin-top: 0.16rem;
}}

/* Status Badges */
.sm-badge {{
    display: inline-block;
    font-size: 0.72rem;
    font-weight: 800;
    padding: 0.2rem 0.6rem;
    border-radius: 999px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}}
.sm-badge-pending {{ background: var(--sm-warn-soft); color: var(--sm-warn); border: 1.5px solid var(--sm-warn); }}
.sm-badge-executed {{ background: var(--sm-success-soft); color: var(--sm-success); border: 1.5px solid var(--sm-success); }}
.sm-badge-rejected, .sm-badge-failed {{ background: var(--sm-accent-soft); color: var(--sm-chip-text); border: 1.5px solid var(--sm-accent); }}

/* Buttons (Secondary & Download) */
.stButton > button,
.stDownloadButton > button,
.stFormSubmitButton > button,
button[data-testid="stBaseButton-secondary"],
button[data-testid="stBaseButton-secondaryFormSubmit"] {{
    background: var(--sm-btn-bg) !important;
    color: var(--sm-btn-text) !important;
    border: 1.6px solid var(--sm-border-strong) !important;
    border-radius: 11px !important;
    font-weight: 700 !important;
    box-shadow: var(--sm-shadow-sm) !important;
    transition: all 0.15s ease !important;
}}
.stButton > button *,
.stDownloadButton > button *,
.stFormSubmitButton > button *,
button[data-testid="stBaseButton-secondary"] *,
button[data-testid="stBaseButton-secondaryFormSubmit"] * {{
    color: var(--sm-btn-text) !important;
}}
.stButton > button:hover,
.stDownloadButton > button:hover,
.stFormSubmitButton > button:hover,
button[data-testid="stBaseButton-secondary"]:hover {{
    background: var(--sm-btn-hover) !important;
    border-color: var(--sm-border-hover) !important;
    transform: translateY(-1px);
}}

/* Buttons (Primary — Crisp White on Crimson) */
.stButton > button[kind="primary"],
.stFormSubmitButton > button[kind="primary"],
button[data-testid="stBaseButton-primary"],
button[data-testid="stBaseButton-primaryFormSubmit"] {{
    background: var(--sm-accent) !important;
    color: #FFFFFF !important;
    border: 1.6px solid var(--sm-accent) !important;
    box-shadow: {t["accent_glow"]} !important;
}}
.stButton > button[kind="primary"] *,
.stFormSubmitButton > button[kind="primary"] *,
button[data-testid="stBaseButton-primary"] *,
button[data-testid="stBaseButton-primaryFormSubmit"] * {{
    color: #FFFFFF !important;
}}
.stButton > button[kind="primary"]:hover,
.stFormSubmitButton > button[kind="primary"]:hover,
button[data-testid="stBaseButton-primary"]:hover,
button[data-testid="stBaseButton-primaryFormSubmit"]:hover {{
    background: var(--sm-accent-hover) !important;
    border-color: var(--sm-accent-hover) !important;
}}

/* Text Inputs & Textareas */
div[data-baseweb="input"],
div[data-baseweb="base-input"],
div[data-baseweb="textarea"] {{
    background: var(--sm-input-bg) !important;
    background-color: var(--sm-input-bg) !important;
    border: 1.8px solid var(--sm-border-strong) !important;
    border-radius: 11px !important;
    transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
}}
div[data-baseweb="input"]:focus-within,
div[data-baseweb="textarea"]:focus-within {{
    border-color: var(--sm-accent) !important;
    box-shadow: 0 0 0 3px var(--sm-accent-soft) !important;
}}
.stTextInput input,
.stTextArea textarea {{
    background: transparent !important;
    color: var(--sm-input-text) !important;
    -webkit-text-fill-color: var(--sm-input-text) !important;
    caret-color: var(--sm-accent) !important;
    font-weight: 500 !important;
}}
.stTextInput input::placeholder,
.stTextArea textarea::placeholder {{
    color: var(--sm-placeholder) !important;
    -webkit-text-fill-color: var(--sm-placeholder) !important;
    opacity: 1 !important;
}}

/* Bottom Chat Input Bar — Removes Solid Black Strip Completely */
[data-testid="stBottom"],
[data-testid="stBottom"] > div,
[data-testid="stBottomBlockContainer"],
.stBottom,
.stBottom > div {{
    background: var(--sm-bottom-bg) !important;
    background-color: var(--sm-bottom-bg) !important;
}}
[data-testid="stBottom"] {{
    border-top: 1.5px solid var(--sm-bottom-border) !important;
}}

[data-testid="stChatInput"] {{
    background: var(--sm-input-bg) !important;
    background-color: var(--sm-input-bg) !important;
    border: 2px solid var(--sm-border-strong) !important;
    border-radius: 14px !important;
    box-shadow: var(--sm-shadow-sm) !important;
}}
[data-testid="stChatInput"] > div,
[data-testid="stChatInput"] > div > div {{
    background: transparent !important;
    background-color: transparent !important;
    border: none !important;
    box-shadow: none !important;
}}
[data-testid="stChatInput"] textarea {{
    background: transparent !important;
    color: var(--sm-input-text) !important;
    -webkit-text-fill-color: var(--sm-input-text) !important;
    caret-color: var(--sm-accent) !important;
    font-weight: 600 !important;
    font-size: 0.96rem !important;
}}
[data-testid="stChatInput"] textarea::placeholder {{
    color: var(--sm-placeholder) !important;
    -webkit-text-fill-color: var(--sm-placeholder) !important;
    opacity: 1 !important;
    font-weight: 500 !important;
}}
button[data-testid="stChatInputSubmitButton"] {{
    background: var(--sm-accent) !important;
    background-color: var(--sm-accent) !important;
    border: 1.5px solid var(--sm-accent) !important;
    border-radius: 10px !important;
    color: #FFFFFF !important;
    opacity: 1 !important;
}}
button[data-testid="stChatInputSubmitButton"] svg {{
    fill: #FFFFFF !important;
    color: #FFFFFF !important;
    stroke: #FFFFFF !important;
}}
button[data-testid="stChatInputSubmitButton"]:hover {{
    background: var(--sm-accent-hover) !important;
    border-color: var(--sm-accent-hover) !important;
}}

/* Selectbox & Dropdown Menus */
[data-testid="stSelectbox"] div[data-baseweb="select"] > div,
div[data-baseweb="select"] > div {{
    background: var(--sm-input-bg) !important;
    background-color: var(--sm-input-bg) !important;
    border: 1.8px solid var(--sm-border-strong) !important;
    border-radius: 11px !important;
    color: var(--sm-input-text) !important;
    box-shadow: var(--sm-shadow-sm) !important;
}}
[data-testid="stSelectbox"] div[data-baseweb="select"] > div > div,
div[data-baseweb="select"] > div > div {{
    background: transparent !important;
    color: var(--sm-input-text) !important;
}}
[data-testid="stSelectbox"] div[data-baseweb="select"] span,
[data-testid="stSelectbox"] div[data-baseweb="select"] input,
div[data-baseweb="select"] span,
div[data-baseweb="select"] input {{
    color: var(--sm-input-text) !important;
    -webkit-text-fill-color: var(--sm-input-text) !important;
    font-weight: 600 !important;
}}
[data-testid="stSelectbox"] div[data-baseweb="select"] svg,
div[data-baseweb="select"] svg {{
    fill: var(--sm-text) !important;
    color: var(--sm-text) !important;
}}
div[data-baseweb="popover"],
div[data-baseweb="popover"] > div,
div[data-baseweb="menu"],
ul[role="listbox"] {{
    background: var(--sm-dropdown-bg) !important;
    background-color: var(--sm-dropdown-bg) !important;
    border: 1.8px solid var(--sm-border-strong) !important;
    border-radius: 12px !important;
    box-shadow: var(--sm-shadow-md) !important;
}}
li[role="option"],
li[role="option"] * {{
    background-color: transparent !important;
    color: var(--sm-text) !important;
    font-weight: 600 !important;
}}
li[role="option"]:hover,
li[role="option"][aria-selected="true"] {{
    background-color: var(--sm-dropdown-hover) !important;
}}
li[role="option"]:hover *,
li[role="option"][aria-selected="true"] * {{
    color: var(--sm-accent) !important;
    font-weight: 700 !important;
}}

/* Chat Messages */
div[data-testid="stChatMessage"] {{
    background: var(--sm-card-solid) !important;
    border: 1.8px solid var(--sm-border-strong) !important;
    border-radius: 16px !important;
    padding: 0.95rem 1.2rem !important;
    margin-bottom: 0.85rem !important;
    box-shadow: var(--sm-shadow-sm) !important;
}}
div[data-testid="stChatMessage"] p,
div[data-testid="stChatMessage"] span,
div[data-testid="stChatMessage"] li {{
    color: var(--sm-text) !important;
    font-weight: 500 !important;
}}

/* Expanders & st.status (Fixes Faint/Invisible "Execution failed" Label) */
details,
details[data-testid="stExpander"],
[data-testid="stStatusWidget"] {{
    background: var(--sm-card-solid) !important;
    border: 1.5px solid var(--sm-border-strong) !important;
    border-radius: 13px !important;
    color: var(--sm-text) !important;
}}
details summary,
details summary *,
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary *,
[data-testid="stExpanderDetails"],
[data-testid="stExpanderDetails"] *,
[data-testid="stStatusWidget"],
[data-testid="stStatusWidget"] * {{
    color: var(--sm-text) !important;
    -webkit-text-fill-color: var(--sm-text) !important;
    opacity: 1 !important;
    font-weight: 600 !important;
}}
details summary svg,
[data-testid="stExpander"] summary svg {{
    fill: var(--sm-text) !important;
    color: var(--sm-text) !important;
}}

/* High-Contrast Alerts */
[data-testid="stAlert"],
[data-testid="stAlertContainer"] {{
    background-color: var(--sm-info-bg) !important;
    border: 1.8px solid var(--sm-info-border) !important;
    border-radius: 12px !important;
    color: var(--sm-info-text) !important;
}}
[data-testid="stAlert"] *,
[data-testid="stAlertContainer"] * {{
    color: var(--sm-info-text) !important;
    -webkit-text-fill-color: var(--sm-info-text) !important;
    font-weight: 600 !important;
}}

/* Tabs & File Uploader */
button[data-baseweb="tab"] {{
    color: var(--sm-muted) !important;
    font-weight: 700 !important;
}}
button[data-baseweb="tab"][aria-selected="true"] {{
    color: var(--sm-accent) !important;
}}
[data-testid="stFileUploaderDropzone"] {{
    background: var(--sm-input-bg) !important;
    border: 2px dashed var(--sm-border-strong) !important;
    border-radius: 14px !important;
    color: var(--sm-text) !important;
}}
[data-testid="stFileUploaderDropzone"] * {{
    color: var(--sm-text) !important;
    font-weight: 600 !important;
}}
</style>
"""
    st.markdown(css, unsafe_allow_html=True)


def render_brand_block() -> None:
    st.markdown(
        '<div class="sm-brand">'
        '<div class="sm-brand-title"><span class="sm-brand-dot"></span><span>SolveMate AI</span></div>'
        '<div class="sm-brand-sub">Think · Research · Plan · Execute · Verify</div>'
        '</div>',
        unsafe_allow_html=True,
    )


def render_status_card(health: dict[str, Any] | None, error: str | None, backend_url: str) -> None:
    if health:
        model = html.escape(str(health.get("model", "unknown")))
        env = html.escape(str(health.get("environment", "local")))
        api = html.escape(backend_url)
        st.markdown(
            f'<div class="sm-status-card">'
            f'<span class="sm-pill sm-pill-ok"><span class="sm-pulse"></span> ONLINE · {env.upper()}</span>'
            f'<div class="sm-status-meta">'
            f'Model: <span class="sm-code-pill">{model}</span><br/>'
            f'API: <span class="sm-code-pill">{api}</span>'
            f'</div></div>',
            unsafe_allow_html=True,
        )
    else:
        err_msg = html.escape(error or "Backend offline")
        st.markdown(
            f'<div class="sm-status-card">'
            f'<span class="sm-pill sm-pill-err">● OFFLINE</span>'
            f'<div class="sm-status-meta">{err_msg}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )


def render_hero(title: str, subtitle: str, chips: list[str] | None = None) -> None:
    safe_title = html.escape(title)
    safe_sub = html.escape(subtitle)
    chip_html = "".join(f'<span class="sm-chip">{html.escape(c)}</span>' for c in (chips or []))
    st.markdown(
        f'<div class="sm-hero">'
        f'<div><h1 class="sm-hero-title">{safe_title}</h1><p class="sm-hero-sub">{safe_sub}</p></div>'
        f'<div class="sm-chip-row">{chip_html}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def render_kpi_grid(cards: list[tuple[str, str, str]]) -> None:
    blocks = [
        f'<div class="sm-kpi">'
        f'<div class="sm-kpi-top"><span class="sm-kpi-label">{html.escape(label)}</span><span class="sm-kpi-dot"></span></div>'
        f'<div class="sm-kpi-value">{html.escape(value)}</div>'
        f'<div class="sm-kpi-foot">{html.escape(foot)}</div>'
        f'</div>'
        for label, value, foot in cards
    ]
    st.markdown(f'<div class="sm-kpi-grid">{"".join(blocks)}</div>', unsafe_allow_html=True)


def render_section_heading(title: str) -> None:
    st.markdown(
        f'<div class="sm-sec-head"><span class="sm-sec-bar"></span><h3 class="sm-sec-title">{html.escape(title)}</h3></div>',
        unsafe_allow_html=True,
    )


def render_bento_card_header(icon: str, title: str, tag: str, description: str) -> None:
    st.markdown(
        f'<div class="sm-bento-head">'
        f'<div class="sm-bento-icon-wrap">'
        f'<span class="sm-bento-icon">{html.escape(icon)}</span>'
        f'<span class="sm-bento-title">{html.escape(title)}</span>'
        f'</div>'
        f'<span class="sm-bento-tag">{html.escape(tag)}</span>'
        f'</div>'
        f'<div class="sm-bento-desc">{html.escape(description)}</div>',
        unsafe_allow_html=True,
    )


def render_capability_matrix(items: list[tuple[str, str, bool]]) -> None:
    cells = []
    for name, state_text, is_ok in items:
        cls = "sm-sys-ok" if is_ok else "sm-sys-warn"
        dot = "●" if is_ok else "◐"
        cells.append(
            f'<div class="sm-sys-item">'
            f'<span>{html.escape(name)}</span>'
            f'<span class="{cls}">{dot} {html.escape(state_text)}</span>'
            f'</div>'
        )
    st.markdown(f'<div class="sm-sys-grid">{"".join(cells)}</div>', unsafe_allow_html=True)


def render_pipeline_stepper(
    completed: bool = False,
    verified: bool = False,
    attempts: int = 0,
    queued_count: int = 0,
) -> None:
    s1 = "sm-step-done" if completed else ""
    s2 = "sm-step-done" if completed else ""
    s3 = ("sm-step-done" if verified else "sm-step-warn") if completed else ""
    s4 = "sm-step-done" if completed and queued_count > 0 else ""

    verify_label = (
        f"Verified ({attempts} try)" if completed and verified else
        (f"Warnings ({attempts} try)" if completed else "Quality Gate")
    )
    queue_label = f"{queued_count} Queued" if completed else "Human Approval"

    st.markdown(
        f'<div class="sm-stepper">'
        f'<div class="sm-step {s1}"><div class="sm-step-num">Stage 01</div><div class="sm-step-name">Research &amp; RAG</div></div>'
        f'<div class="sm-step {s2}"><div class="sm-step-num">Stage 02</div><div class="sm-step-name">Structured Plan</div></div>'
        f'<div class="sm-step {s3}"><div class="sm-step-num">Stage 03</div><div class="sm-step-name">{html.escape(verify_label)}</div></div>'
        f'<div class="sm-step {s4}"><div class="sm-step-num">Stage 04</div><div class="sm-step-name">{html.escape(queue_label)}</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def status_badge_html(status: str) -> str:
    safe = html.escape(status)
    cls = {
        "pending_approval": "sm-badge-pending",
        "executed": "sm-badge-executed",
        "rejected": "sm-badge-rejected",
        "failed": "sm-badge-failed",
    }.get(status, "sm-badge-pending")
    return f'<span class="sm-badge {cls}">{safe.replace("_", " ")}</span>'