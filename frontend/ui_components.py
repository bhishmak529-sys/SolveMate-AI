"""
Advanced UI Theme Engine & Visual Components for SolveMate AI Command Center.
Supports live theme switching: Obsidian Crimson (Dark) and Cream & Crimson (Light).
"""

import html
from typing import Any

import streamlit as st

THEMES: dict[str, dict[str, str]] = {
    "Obsidian Crimson": {
        "bg": "#080A10",
        "bg_grad": "radial-gradient(circle at 12% 8%, rgba(225, 29, 72, 0.14), transparent 36%), radial-gradient(circle at 88% 15%, rgba(56, 189, 248, 0.08), transparent 34%), #080A10",
        "sidebar_bg": "#0D1018",
        "card_bg": "rgba(18, 22, 34, 0.78)",
        "card_solid": "#121622",
        "border": "rgba(148, 163, 184, 0.16)",
        "border_hover": "rgba(225, 29, 72, 0.55)",
        "text": "#F1F5F9",
        "muted": "#94A3B8",
        "accent": "#E11D48",
        "accent_soft": "rgba(225, 29, 72, 0.16)",
        "accent_glow": "0 0 24px rgba(225, 29, 72, 0.28)",
        "success": "#10B981",
        "success_soft": "rgba(16, 185, 129, 0.15)",
        "warn": "#F59E0B",
        "warn_soft": "rgba(245, 158, 11, 0.16)",
        "input_bg": "#111624",
    },
    "Cream & Crimson": {
        "bg": "#FAF6F0",
        "bg_grad": "radial-gradient(circle at 10% 6%, rgba(190, 18, 60, 0.09), transparent 38%), radial-gradient(circle at 90% 10%, rgba(217, 119, 6, 0.07), transparent 35%), #FAF6F0",
        "sidebar_bg": "#F3ECE1",
        "card_bg": "rgba(255, 255, 255, 0.88)",
        "card_solid": "#FFFFFF",
        "border": "rgba(120, 113, 108, 0.22)",
        "border_hover": "rgba(190, 18, 60, 0.6)",
        "text": "#1C1917",
        "muted": "#57534E",
        "accent": "#BE123C",
        "accent_soft": "rgba(190, 18, 60, 0.10)",
        "accent_glow": "0 8px 24px rgba(190, 18, 60, 0.18)",
        "success": "#059669",
        "success_soft": "rgba(5, 150, 105, 0.12)",
        "warn": "#D97706",
        "warn_soft": "rgba(217, 119, 6, 0.12)",
        "input_bg": "#FFFFFF",
    },
}


def inject_custom_css(theme_name: str = "Obsidian Crimson") -> None:
    """Inject modern glassmorphic styling, animations, and custom widget overrides."""
    t = THEMES.get(theme_name, THEMES["Obsidian Crimson"])

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

        :root {{
            --sm-bg: {t["bg"]};
            --sm-sidebar: {t["sidebar_bg"]};
            --sm-card: {t["card_bg"]};
            --sm-card-solid: {t["card_solid"]};
            --sm-border: {t["border"]};
            --sm-border-hover: {t["border_hover"]};
            --sm-text: {t["text"]};
            --sm-muted: {t["muted"]};
            --sm-accent: {t["accent"]};
            --sm-accent-soft: {t["accent_soft"]};
            --sm-success: {t["success"]};
            --sm-success-soft: {t["success_soft"]};
            --sm-warn: {t["warn"]};
            --sm-warn-soft: {t["warn_soft"]};
            --sm-input: {t["input_bg"]};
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

        .block-container {{
            padding-top: 1.4rem !important;
            padding-bottom: 3rem !important;
            max-width: 1280px;
        }}

        /* Sidebar Styling */
        section[data-testid="stSidebar"] {{
            background: var(--sm-sidebar) !important;
            border-right: 1px solid var(--sm-border) !important;
        }}
        section[data-testid="stSidebar"] * {{
            color: var(--sm-text);
        }}

        /* Brand Header inside Sidebar */
        .sm-brand {{
            padding: 0.75rem 0.9rem;
            border-radius: 14px;
            background: var(--sm-card);
            border: 1px solid var(--sm-border);
            margin-bottom: 0.9rem;
        }}
        .sm-brand-title {{
            font-size: 1.25rem;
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
            font-size: 0.72rem;
            color: var(--sm-muted);
            margin-top: 0.25rem;
            letter-spacing: 0.04em;
            text-transform: uppercase;
        }}

        /* Status Pill */
        .sm-status-card {{
            padding: 0.7rem 0.85rem;
            border-radius: 12px;
            background: var(--sm-card);
            border: 1px solid var(--sm-border);
            margin-top: 0.4rem;
        }}
        .sm-pill {{
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            font-size: 0.74rem;
            font-weight: 600;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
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

        /* Hero Top Banner */
        .sm-hero {{
            padding: 1.25rem 1.5rem;
            border-radius: 18px;
            background: var(--sm-card);
            border: 1px solid var(--sm-border);
            backdrop-filter: blur(14px);
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
            margin-bottom: 1.2rem;
        }}
        .sm-hero-title {{
            font-size: 1.65rem;
            font-weight: 800;
            letter-spacing: -0.025em;
            margin: 0;
            color: var(--sm-text);
        }}
        .sm-hero-sub {{
            font-size: 0.9rem;
            color: var(--sm-muted);
            margin: 0.2rem 0 0 0;
        }}
        .sm-chip-row {{
            display: flex;
            flex-wrap: wrap;
            gap: 0.45rem;
        }}
        .sm-chip {{
            font-size: 0.74rem;
            font-weight: 600;
            padding: 0.28rem 0.68rem;
            border-radius: 999px;
            background: var(--sm-accent-soft);
            color: var(--sm-accent);
            border: 1px solid var(--sm-border-hover);
        }}

        /* KPI Telemetry Grid */
        .sm-kpi-grid {{
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 0.85rem;
            margin-bottom: 1.25rem;
        }}
        @media (max-width: 900px) {{
            .sm-kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        }}
        .sm-kpi {{
            padding: 1rem 1.1rem;
            border-radius: 15px;
            background: var(--sm-card);
            border: 1px solid var(--sm-border);
            backdrop-filter: blur(10px);
            transition: transform 0.18s ease, border-color 0.18s ease;
        }}
        .sm-kpi:hover {{
            transform: translateY(-2px);
            border-color: var(--sm-border-hover);
        }}
        .sm-kpi-label {{
            font-size: 0.73rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--sm-muted);
            font-weight: 600;
        }}
        .sm-kpi-value {{
            font-size: 1.7rem;
            font-weight: 800;
            margin-top: 0.2rem;
            color: var(--sm-text);
            line-height: 1.15;
        }}
        .sm-kpi-foot {{
            font-size: 0.75rem;
            color: var(--sm-muted);
            margin-top: 0.25rem;
        }}

        /* LangGraph Pipeline Stepper */
        .sm-stepper {{
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 0.65rem;
            margin: 0.85rem 0 1.2rem 0;
        }}
        @media (max-width: 800px) {{
            .sm-stepper {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        }}
        .sm-step {{
            padding: 0.75rem 0.9rem;
            border-radius: 12px;
            background: var(--sm-card);
            border: 1px solid var(--sm-border);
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
            font-size: 0.7rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--sm-muted);
        }}
        .sm-step-name {{
            font-size: 0.92rem;
            font-weight: 700;
            color: var(--sm-text);
            margin-top: 0.15rem;
        }}

        /* Badges */
        .sm-badge {{
            display: inline-block;
            font-size: 0.72rem;
            font-weight: 700;
            padding: 0.18rem 0.55rem;
            border-radius: 999px;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }}
        .sm-badge-pending {{ background: var(--sm-warn-soft); color: var(--sm-warn); }}
        .sm-badge-executed {{ background: var(--sm-success-soft); color: var(--sm-success); }}
        .sm-badge-rejected, .sm-badge-failed {{ background: var(--sm-accent-soft); color: var(--sm-accent); }}

        /* Buttons & Inputs Polish */
        .stButton > button {{
            border-radius: 11px !important;
            font-weight: 600 !important;
            border: 1px solid var(--sm-border) !important;
            transition: all 0.16s ease !important;
        }}
        .stButton > button:hover {{
            border-color: var(--sm-border-hover) !important;
            transform: translateY(-1px);
        }}
        .stButton > button[kind="primary"] {{
            background: var(--sm-accent) !important;
            color: #FFFFFF !important;
            border-color: var(--sm-accent) !important;
            box-shadow: {t["accent_glow"]} !important;
        }}
        .stTextInput input, .stTextArea textarea, div[data-baseweb="select"] > div {{
            background-color: var(--sm-input) !important;
            color: var(--sm-text) !important;
            border-radius: 11px !important;
            border-color: var(--sm-border) !important;
        }}

        /* Chat Messages */
        div[data-testid="stChatMessage"] {{
            background: var(--sm-card) !important;
            border: 1px solid var(--sm-border) !important;
            border-radius: 15px !important;
            padding: 0.9rem 1.1rem !important;
            margin-bottom: 0.75rem !important;
            backdrop-filter: blur(8px);
        }}

        /* Expander & Tabs */
        details[data-testid="stExpander"] {{
            background: var(--sm-card) !important;
            border: 1px solid var(--sm-border) !important;
            border-radius: 12px !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_brand_block() -> None:
    st.markdown(
        """
        <div class="sm-brand">
            <div class="sm-brand-title">
                <span class="sm-brand-dot"></span>
                <span>SolveMate AI</span>
            </div>
            <div class="sm-brand-sub">Think · Research · Plan · Execute · Verify</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_status_card(health: dict[str, Any] | None, error: str | None, backend_url: str) -> None:
    if health:
        model = html.escape(str(health.get("model", "unknown")))
        env = html.escape(str(health.get("environment", "local")))
        api = html.escape(backend_url)
        st.markdown(
            f"""
            <div class="sm-status-card">
                <span class="sm-pill sm-pill-ok"><span class="sm-pulse"></span> ONLINE · {env.upper()}</span>
                <div style="margin-top:0.55rem; font-size:0.78rem; color:var(--sm-muted);">
                    Model: <code style="color:var(--sm-text);">{model}</code><br/>
                    API: <code style="color:var(--sm-text);">{api}</code>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        err_msg = html.escape(error or "Backend offline")
        st.markdown(
            f"""
            <div class="sm-status-card">
                <span class="sm-pill sm-pill-err">● OFFLINE</span>
                <div style="margin-top:0.45rem; font-size:0.76rem; color:var(--sm-muted);">{err_msg}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_hero(title: str, subtitle: str, chips: list[str] | None = None) -> None:
    safe_title = html.escape(title)
    safe_sub = html.escape(subtitle)
    chip_html = "".join(f'<span class="sm-chip">{html.escape(c)}</span>' for c in (chips or []))
    st.markdown(
        f"""
        <div class="sm-hero">
            <div>
                <h1 class="sm-hero-title">{safe_title}</h1>
                <p class="sm-hero-sub">{safe_sub}</p>
            </div>
            <div class="sm-chip-row">{chip_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_grid(cards: list[tuple[str, str, str]]) -> None:
    blocks = []
    for label, value, foot in cards:
        blocks.append(
            f"""
            <div class="sm-kpi">
                <div class="sm-kpi-label">{html.escape(label)}</div>
                <div class="sm-kpi-value">{html.escape(value)}</div>
                <div class="sm-kpi-foot">{html.escape(foot)}</div>
            </div>
            """
        )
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
        f"""
        <div class="sm-stepper">
            <div class="sm-step {s1}">
                <div class="sm-step-num">Stage 01</div>
                <div class="sm-step-name">Research & RAG</div>
            </div>
            <div class="sm-step {s2}">
                <div class="sm-step-num">Stage 02</div>
                <div class="sm-step-name">Structured Plan</div>
            </div>
            <div class="sm-step {s3}">
                <div class="sm-step-num">Stage 03</div>
                <div class="sm-step-name">{html.escape(verify_label)}</div>
            </div>
            <div class="sm-step {s4}">
                <div class="sm-step-num">Stage 04</div>
                <div class="sm-step-name">{html.escape(queue_label)}</div>
            </div>
        </div>
        """,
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