"""
Advanced UI Theme Engine & Visual Components for SolveMate AI Command Center.
Full widget-level theme sync for both Obsidian Crimson (Dark) and Cream & Crimson (Light).
"""

import html
from typing import Any

import streamlit as st

THEMES: dict[str, dict[str, str]] = {
    "Obsidian Crimson": {
        "scheme": "dark",
        "bg": "#080A10",
        "bg_grad": (
            "radial-gradient(circle at 12% 8%, rgba(225, 29, 72, 0.16), transparent 36%), "
            "radial-gradient(circle at 88% 12%, rgba(56, 189, 248, 0.08), transparent 34%), "
            "#080A10"
        ),
        "sidebar_bg": "#0D1018",
        "card_bg": "rgba(18, 22, 34, 0.82)",
        "card_solid": "#131826",
        "border": "rgba(148, 163, 184, 0.16)",
        "border_strong": "rgba(148, 163, 184, 0.28)",
        "border_hover": "rgba(225, 29, 72, 0.58)",
        "text": "#F1F5F9",
        "muted": "#94A3B8",
        "accent": "#E11D48",
        "accent_hover": "#F43F5E",
        "accent_soft": "rgba(225, 29, 72, 0.16)",
        "accent_glow": "0 6px 22px rgba(225, 29, 72, 0.32)",
        "btn_bg": "#151A28",
        "btn_hover": "#1D2437",
        "btn_text": "#E2E8F0",
        "input_bg": "#101522",
        "input_text": "#F8FAFC",
        "placeholder": "#64748B",
        "dropdown_bg": "#121726",
        "dropdown_hover": "#1E263B",
        "code_bg": "rgba(255, 255, 255, 0.08)",
        "code_text": "#F8FAFC",
        "info_bg": "rgba(56, 189, 248, 0.12)",
        "info_border": "rgba(56, 189, 248, 0.30)",
        "info_text": "#BAE6FD",
        "success": "#10B981",
        "success_soft": "rgba(16, 185, 129, 0.15)",
        "warn": "#F59E0B",
        "warn_soft": "rgba(245, 158, 11, 0.16)",
        "shadow_sm": "0 4px 14px rgba(0, 0, 0, 0.28)",
        "shadow_md": "0 10px 30px rgba(0, 0, 0, 0.38)",
        "scroll_thumb": "rgba(148, 163, 184, 0.28)",
    },
    "Cream & Crimson": {
        "scheme": "light",
        "bg": "#FAF6F0",
        "bg_grad": (
            "radial-gradient(circle at 8% 5%, rgba(190, 18, 60, 0.10), transparent 36%), "
            "radial-gradient(circle at 92% 8%, rgba(217, 119, 6, 0.08), transparent 34%), "
            "#FAF6F0"
        ),
        "sidebar_bg": "#F3ECE2",
        "card_bg": "rgba(255, 255, 255, 0.94)",
        "card_solid": "#FFFFFF",
        "border": "rgba(120, 113, 108, 0.22)",
        "border_strong": "rgba(120, 113, 108, 0.36)",
        "border_hover": "rgba(190, 18, 60, 0.55)",
        "text": "#1C1917",
        "muted": "#57534E",
        "accent": "#BE123C",
        "accent_hover": "#9F1239",
        "accent_soft": "rgba(190, 18, 60, 0.10)",
        "accent_glow": "0 6px 20px rgba(190, 18, 60, 0.22)",
        "btn_bg": "#FFFFFF",
        "btn_hover": "#FDF2F4",
        "btn_text": "#292524",
        "input_bg": "#FFFFFF",
        "input_text": "#1C1917",
        "placeholder": "#78716C",
        "dropdown_bg": "#FFFFFF",
        "dropdown_hover": "#FCE7F3",
        "code_bg": "rgba(190, 18, 60, 0.09)",
        "code_text": "#9F1239",
        "info_bg": "rgba(2, 132, 199, 0.08)",
        "info_border": "rgba(2, 132, 199, 0.28)",
        "info_text": "#075985",
        "success": "#047857",
        "success_soft": "rgba(4, 120, 87, 0.11)",
        "warn": "#B45309",
        "warn_soft": "rgba(180, 83, 9, 0.11)",
        "shadow_sm": "0 2px 10px rgba(28, 25, 23, 0.05)",
        "shadow_md": "0 8px 24px rgba(28, 25, 23, 0.08)",
        "scroll_thumb": "rgba(120, 113, 108, 0.32)",
    },
}


def inject_custom_css(theme_name: str = "Obsidian Crimson") -> None:
    """Inject full-coverage theme styling across all Streamlit widgets and custom cards."""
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
    --sm-border: {t["border"]};
    --sm-border-strong: {t["border_strong"]};
    --sm-border-hover: {t["border_hover"]};
    --sm-text: {t["text"]};
    --sm-muted: {t["muted"]};
    --sm-accent: {t["accent"]};
    --sm-accent-hover: {t["accent_hover"]};
    --sm-accent-soft: {t["accent_soft"]};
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

.stApp {{
    background: {t["bg_grad"]} !important;
    color: var(--sm-text) !important;
}}

header[data-testid="stHeader"] {{
    background: transparent !important;
}}

[data-testid="stToolbar"] button,
[data-testid="stSidebarCollapseButton"] button,
[data-testid="collapsedControl"] button {{
    color: var(--sm-text) !important;
}}

.block-container {{
    padding-top: 1.4rem !important;
    padding-bottom: 3rem !important;
    max-width: 1280px;
}}

/* Custom Scrollbar */
::-webkit-scrollbar {{
    width: 7px;
    height: 7px;
}}
::-webkit-scrollbar-track {{
    background: transparent;
}}
::-webkit-scrollbar-thumb {{
    background: {t["scroll_thumb"]};
    border-radius: 999px;
}}

/* Typography & Labels */
h1, h2, h3, h4, h5, h6,
.stMarkdown, .stMarkdown p, .stMarkdown li,
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] p,
[data-testid="stCheckbox"] label p,
[data-testid="stToggle"] label p,
[data-testid="stRadio"] label p {{
    color: var(--sm-text) !important;
}}

[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{
    color: var(--sm-muted) !important;
}}

/* Inline Code & Code Blocks */
.stMarkdown code, p code, li code {{
    background: var(--sm-code-bg) !important;
    color: var(--sm-code-text) !important;
    padding: 0.14rem 0.42rem !important;
    border-radius: 6px !important;
    font-size: 0.85em !important;
    border: 1px solid var(--sm-border) !important;
}}

[data-testid="stCode"], [data-testid="stCode"] pre {{
    background: var(--sm-card-solid) !important;
    color: var(--sm-text) !important;
    border: 1px solid var(--sm-border) !important;
    border-radius: 12px !important;
}}

/* Sidebar Styling */
section[data-testid="stSidebar"] {{
    background: var(--sm-sidebar) !important;
    border-right: 1px solid var(--sm-border) !important;
}}

section[data-testid="stSidebar"] hr {{
    border-color: var(--sm-border) !important;
}}

/* Brand Header inside Sidebar */
.sm-brand {{
    padding: 0.85rem 0.95rem;
    border-radius: 14px;
    background: var(--sm-card);
    border: 1px solid var(--sm-border);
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
    letter-spacing: 0.05em;
    text-transform: uppercase;
    font-weight: 600;
}}

/* Status Card inside Sidebar */
.sm-status-card {{
    padding: 0.8rem 0.9rem;
    border-radius: 13px;
    background: var(--sm-card);
    border: 1px solid var(--sm-border);
    box-shadow: var(--sm-shadow-sm);
    margin-top: 0.55rem;
}}
.sm-status-meta {{
    margin-top: 0.6rem;
    font-size: 0.76rem;
    color: var(--sm-muted);
    line-height: 1.65;
}}
.sm-code-pill {{
    display: inline-block;
    background: var(--sm-code-bg);
    color: var(--sm-code-text);
    border: 1px solid var(--sm-border);
    padding: 0.05rem 0.42rem;
    border-radius: 6px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.74rem;
    font-weight: 500;
}}
.sm-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    font-size: 0.72rem;
    font-weight: 700;
    padding: 0.22rem 0.62rem;
    border-radius: 999px;
    letter-spacing: 0.03em;
}}
.sm-pill-ok {{
    background: var(--sm-success-soft);
    color: var(--sm-success);
    border: 1px solid rgba(16, 185, 129, 0.35);
}}
.sm-pill-err {{
    background: var(--sm-accent-soft);
    color: var(--sm-accent);
    border: 1px solid rgba(225, 29, 72, 0.4);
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
    50% {{ opacity: 0.4; transform: scale(1.35); }}
}}

/* Hero Banner */
.sm-hero {{
    position: relative;
    overflow: hidden;
    padding: 1.35rem 1.55rem;
    border-radius: 18px;
    background: var(--sm-card);
    border: 1px solid var(--sm-border);
    box-shadow: var(--sm-shadow-md);
    backdrop-filter: blur(14px);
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
    height: 3px;
    background: linear-gradient(90deg, var(--sm-accent), transparent 78%);
}}
.sm-hero-title {{
    font-size: 1.7rem;
    font-weight: 800;
    letter-spacing: -0.025em;
    margin: 0;
    color: var(--sm-text);
}}
.sm-hero-sub {{
    font-size: 0.9rem;
    color: var(--sm-muted);
    margin: 0.25rem 0 0 0;
}}
.sm-chip-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
}}
.sm-chip {{
    font-size: 0.73rem;
    font-weight: 600;
    padding: 0.28rem 0.72rem;
    border-radius: 999px;
    background: var(--sm-accent-soft);
    color: var(--sm-accent);
    border: 1px solid var(--sm-border-hover);
}}

/* KPI Telemetry Grid */
.sm-kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.9rem;
    margin-bottom: 1.3rem;
}}
@media (max-width: 900px) {{
    .sm-kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}
.sm-kpi {{
    padding: 1.05rem 1.15rem;
    border-radius: 16px;
    background: var(--sm-card);
    border: 1px solid var(--sm-border);
    box-shadow: var(--sm-shadow-sm);
    backdrop-filter: blur(10px);
    transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
}}
.sm-kpi:hover {{
    transform: translateY(-2px);
    border-color: var(--sm-border-hover);
    box-shadow: var(--sm-shadow-md);
}}
.sm-kpi-label {{
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--sm-muted);
    font-weight: 700;
}}
.sm-kpi-value {{
    font-size: 1.75rem;
    font-weight: 800;
    margin-top: 0.22rem;
    color: var(--sm-text);
    line-height: 1.15;
}}
.sm-kpi-foot {{
    font-size: 0.75rem;
    color: var(--sm-muted);
    margin-top: 0.28rem;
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
    padding: 0.82rem 0.95rem;
    border-radius: 13px;
    background: var(--sm-card);
    border: 1px solid var(--sm-border);
    box-shadow: var(--sm-shadow-sm);
}}
.sm-step-done {{
    border-color: rgba(16, 185, 129, 0.55);
    background: var(--sm-success-soft);
}}
.sm-step-warn {{
    border-color: rgba(245, 158, 11, 0.55);
    background: var(--sm-warn-soft);
}}
.sm-step-num {{
    font-size: 0.69rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--sm-muted);
}}
.sm-step-name {{
    font-size: 0.92rem;
    font-weight: 700;
    color: var(--sm-text);
    margin-top: 0.16rem;
}}

/* Status Badges */
.sm-badge {{
    display: inline-block;
    font-size: 0.71rem;
    font-weight: 700;
    padding: 0.18rem 0.58rem;
    border-radius: 999px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}}
.sm-badge-pending {{ background: var(--sm-warn-soft); color: var(--sm-warn); }}
.sm-badge-executed {{ background: var(--sm-success-soft); color: var(--sm-success); }}
.sm-badge-rejected, .sm-badge-failed {{ background: var(--sm-accent-soft); color: var(--sm-accent); }}

/* Bordered Containers (Cards) */
[data-testid="stVerticalBlockBorderWrapper"] {{
    background: var(--sm-card) !important;
    border: 1px solid var(--sm-border) !important;
    border-radius: 16px !important;
    box-shadow: var(--sm-shadow-sm) !important;
}}

/* Buttons (Secondary & Download) */
.stButton > button,
.stDownloadButton > button,
.stFormSubmitButton > button,
button[data-testid="stBaseButton-secondary"],
button[data-testid="stBaseButton-secondaryFormSubmit"] {{
    background: var(--sm-btn-bg) !important;
    color: var(--sm-btn-text) !important;
    border: 1px solid var(--sm-border-strong) !important;
    border-radius: 11px !important;
    font-weight: 600 !important;
    box-shadow: var(--sm-shadow-sm) !important;
    transition: all 0.15s ease !important;
}}

.stButton > button p,
.stDownloadButton > button p,
.stFormSubmitButton > button p,
button[data-testid="stBaseButton-secondary"] p,
button[data-testid="stBaseButton-secondaryFormSubmit"] p {{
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

/* Buttons (Primary — always crisp white text on crimson) */
.stButton > button[kind="primary"],
.stFormSubmitButton > button[kind="primary"],
button[data-testid="stBaseButton-primary"],
button[data-testid="stBaseButton-primaryFormSubmit"] {{
    background: var(--sm-accent) !important;
    color: #FFFFFF !important;
    border: 1px solid var(--sm-accent) !important;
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

/* Text Inputs, Textareas & Chat Input */
div[data-baseweb="input"],
div[data-baseweb="base-input"],
div[data-baseweb="textarea"] {{
    background-color: var(--sm-input-bg) !important;
    border: 1px solid var(--sm-border-strong) !important;
    border-radius: 11px !important;
    transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
}}

div[data-baseweb="input"]:focus-within,
div[data-baseweb="textarea"]:focus-within {{
    border-color: var(--sm-accent) !important;
    box-shadow: 0 0 0 3px var(--sm-accent-soft) !important;
}}

.stTextInput input,
.stTextArea textarea,
[data-testid="stChatInput"] textarea {{
    background-color: transparent !important;
    color: var(--sm-input-text) !important;
    caret-color: var(--sm-accent) !important;
}}

.stTextInput input::placeholder,
.stTextArea textarea::placeholder,
[data-testid="stChatInput"] textarea::placeholder {{
    color: var(--sm-placeholder) !important;
    opacity: 1 !important;
}}

[data-testid="stChatInput"] > div {{
    background-color: var(--sm-input-bg) !important;
    border: 1px solid var(--sm-border-strong) !important;
    border-radius: 14px !important;
    box-shadow: var(--sm-shadow-sm) !important;
}}

[data-testid="stBottomBlockContainer"] {{
    background: transparent !important;
}}

/* Selectbox & Dropdown Popover Menus */
div[data-baseweb="select"] > div {{
    background-color: var(--sm-input-bg) !important;
    border: 1px solid var(--sm-border-strong) !important;
    border-radius: 11px !important;
    color: var(--sm-input-text) !important;
}}

div[data-baseweb="select"] span,
div[data-baseweb="select"] input,
div[data-baseweb="select"] div {{
    color: var(--sm-input-text) !important;
}}

div[data-baseweb="select"] svg {{
    fill: var(--sm-muted) !important;
    color: var(--sm-muted) !important;
}}

div[data-baseweb="popover"],
div[data-baseweb="popover"] > div,
ul[role="listbox"] {{
    background-color: var(--sm-dropdown-bg) !important;
    border: 1px solid var(--sm-border-strong) !important;
    border-radius: 12px !important;
    box-shadow: var(--sm-shadow-md) !important;
}}

li[role="option"] {{
    background-color: transparent !important;
    color: var(--sm-text) !important;
}}

li[role="option"]:hover,
li[role="option"][aria-selected="true"] {{
    background-color: var(--sm-dropdown-hover) !important;
    color: var(--sm-accent) !important;
    font-weight: 600 !important;
}}

/* Alerts (Info / Warning / Success / Error) */
[data-testid="stAlert"],
[data-testid="stAlertContainer"] {{
    background-color: var(--sm-info-bg) !important;
    border: 1px solid var(--sm-info-border) !important;
    border-radius: 12px !important;
    color: var(--sm-info-text) !important;
}}
[data-testid="stAlert"] p,
[data-testid="stAlertContainer"] p {{
    color: var(--sm-info-text) !important;
}}

/* Tabs */
button[data-baseweb="tab"] {{
    color: var(--sm-muted) !important;
    font-weight: 600 !important;
}}
button[data-baseweb="tab"][aria-selected="true"] {{
    color: var(--sm-accent) !important;
}}

/* File Uploader */
[data-testid="stFileUploaderDropzone"] {{
    background: var(--sm-input-bg) !important;
    border: 1.5px dashed var(--sm-border-strong) !important;
    border-radius: 14px !important;
    color: var(--sm-text) !important;
}}
[data-testid="stFileUploaderDropzone"] * {{
    color: var(--sm-text) !important;
}}

/* Chat Messages & Expanders */
div[data-testid="stChatMessage"] {{
    background: var(--sm-card) !important;
    border: 1px solid var(--sm-border) !important;
    border-radius: 15px !important;
    padding: 0.95rem 1.15rem !important;
    margin-bottom: 0.75rem !important;
    box-shadow: var(--sm-shadow-sm) !important;
}}

details[data-testid="stExpander"],
[data-testid="stStatusWidget"] {{
    background: var(--sm-card) !important;
    border: 1px solid var(--sm-border) !important;
    border-radius: 13px !important;
    color: var(--sm-text) !important;
}}
details[data-testid="stExpander"] summary,
details[data-testid="stExpander"] summary p {{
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
        f'<div class="sm-kpi-label">{html.escape(label)}</div>'
        f'<div class="sm-kpi-value">{html.escape(value)}</div>'
        f'<div class="sm-kpi-foot">{html.escape(foot)}</div>'
        f'</div>'
        for label, value, foot in cards
    ]
    st.markdown(f'<div class="sm-kpi-grid">{"".join(blocks)}</div>', unsafe_allow_html=True)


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