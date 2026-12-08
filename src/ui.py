"""Shared look and feel for the BSC Growth Lab apps.

Palette, fonts, CSS components and a Plotly template. Kept in one file so both
projects (the audit and the value model) look identical.
"""
from __future__ import annotations

import html
import re

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# ---- Palette -------------------------------------------------------------
CHARCOAL = "#141414"
OFF_WHITE = "#F7F4EF"
BRASS = "#B08D57"        # fills, rules, highlights (never small text: 2.8:1)
BRASS_INK = "#7A5A26"    # darker brass for text accents (5.8:1 on off-white, AA)
GREY = "#D9D4CC"         # borders only
TEAL = "#2F5D62"         # second chart colour (6.7:1 on off-white)
MUTED = "#5C574F"        # secondary text (6.5:1 on off-white, AA)
WHITE = "#FFFFFF"

CHART_COLOURS = [TEAL, BRASS, CHARCOAL, GREY]
HEATMAP_SCALE = [[0.0, OFF_WHITE], [0.5, BRASS], [1.0, CHARCOAL]]

DISCLAIMER = (
    "Independent portfolio project by Riya R Kamath. Not affiliated with or "
    "endorsed by Bombay Shaving Company. Uses public information and synthetic "
    "sample data."
)

_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Playfair+Display:wght@500;600&display=swap');
:root {{
  --charcoal:{CHARCOAL}; --offwhite:{OFF_WHITE}; --brass:{BRASS}; --brass-ink:{BRASS_INK};
  --grey:{GREY}; --teal:{TEAL}; --muted:{MUTED};
}}
html, body, [class*="css"], .stApp, .stMarkdown, button, input, textarea, select {{
  font-family: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif;
}}
.stApp {{ background: var(--offwhite); color: var(--charcoal); }}
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {{ visibility: hidden; height: 0; }}
header[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 2.2rem; padding-bottom: 4rem; max-width: 1240px; }}
h1, h2, h3 {{ font-family: 'Playfair Display', Georgia, serif !important; color: var(--charcoal); font-weight: 600; letter-spacing: -0.01em; }}
h2 {{ font-size: 1.9rem; }} h3 {{ font-size: 1.35rem; }}
a {{ color: var(--teal); }}

/* Slim header bar */
.gl-header {{ display:flex; align-items:baseline; justify-content:space-between; gap:1rem; flex-wrap:wrap; }}
.gl-brand {{ font-family:'Playfair Display', Georgia, serif; font-size:2.1rem; font-weight:600; color:var(--charcoal); line-height:1.1; }}
.gl-project {{ font-size:0.74rem; letter-spacing:0.16em; text-transform:uppercase; color:var(--brass-ink); font-weight:600; }}
.gl-rule {{ height:2px; background:var(--brass); border:0; margin:0.7rem 0 0.5rem 0; width:100%; }}
.gl-disclaimer {{ font-size:0.78rem; color:var(--muted); margin-bottom:1.2rem; }}

/* Section label */
.gl-label {{ font-size:0.72rem; letter-spacing:0.16em; text-transform:uppercase; color:var(--muted); font-weight:600; margin:1.6rem 0 0.5rem 0; }}
.gl-lede {{ font-family:'Playfair Display', Georgia, serif; font-size:1.45rem; line-height:1.4; color:var(--charcoal); max-width:60rem; margin-bottom:0.8rem; }}
.gl-body {{ font-size:0.98rem; line-height:1.6; color:var(--charcoal); max-width:60rem; }}

/* KPI cards */
.gl-kpi {{ background:#fff; border:1px solid var(--grey); border-radius:10px; padding:1.1rem 1.2rem 1rem 1.2rem; height:100%; }}
.gl-kpi-label {{ font-size:0.7rem; letter-spacing:0.14em; text-transform:uppercase; color:var(--muted); font-weight:600; }}
.gl-kpi-value {{ font-size:2.1rem; font-weight:600; color:var(--charcoal); line-height:1.15; margin-top:0.35rem; font-variant-numeric: tabular-nums; }}
.gl-kpi-note {{ font-size:0.78rem; color:var(--muted); margin-top:0.25rem; }}
.gl-kpi-value.small {{ font-size:1.35rem; line-height:1.25; margin-top:0.55rem; }}
.gl-kpi.accent {{ border-color:var(--brass); box-shadow: inset 0 3px 0 var(--brass); }}

/* Pills */
.gl-pill {{ display:inline-block; padding:0.18rem 0.65rem; margin:0 0.3rem 0.3rem 0; border:1px solid var(--grey); border-radius:999px; font-size:0.75rem; background:#fff; color:var(--charcoal); }}
.gl-pill.issue {{ border-color:var(--teal); color:var(--teal); }}
.gl-pill.good {{ border-color:var(--brass); color:var(--brass-ink); }}

/* Banners */
.gl-banner {{ border:1px solid var(--brass); background:#FBF7EE; border-left:4px solid var(--brass); border-radius:8px; padding:0.65rem 0.9rem; font-size:0.86rem; color:var(--charcoal); margin-bottom:1rem; }}
.gl-banner b {{ letter-spacing:0.08em; }}
.gl-note {{ border:1px solid var(--grey); background:#fff; border-radius:8px; padding:0.9rem 1rem; font-size:0.9rem; color:var(--charcoal); line-height:1.55; }}
.gl-takeaway {{ border:1px solid var(--brass); background:#fff; border-radius:10px; padding:1.1rem 1.3rem; box-shadow: inset 4px 0 0 var(--brass); font-size:1.05rem; line-height:1.55; }}
.gl-foot {{ font-size:0.78rem; color:var(--muted); margin-top:2rem; border-top:1px solid var(--grey); padding-top:0.8rem; }}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {{ gap:1.4rem; border-bottom:1px solid var(--grey); flex-wrap:wrap; }}
.stTabs [data-baseweb="tab"] {{ font-size:0.82rem; letter-spacing:0.08em; text-transform:uppercase; font-weight:600; color:var(--muted); padding: 0.6rem 0; }}
.stTabs [aria-selected="true"] {{ color:var(--charcoal); }}
.stTabs [data-baseweb="tab-highlight"] {{ background-color:var(--brass); }}

/* Buttons: charcoal fill keeps AA contrast (brass fill + white text would not) */
.stButton > button, .stDownloadButton > button, .stLinkButton > a {{ border-radius:8px; border:1px solid var(--charcoal); color:var(--charcoal); background:#fff; font-weight:500; }}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"], .stLinkButton > a[kind="primary"] {{ background:var(--charcoal); color:#fff; }}
.stButton > button:hover, .stDownloadButton > button:hover, .stLinkButton > a:hover {{ border-color:var(--brass); color:var(--charcoal); background:#FBF7EE; }}

/* Sidebar */
section[data-testid="stSidebar"] {{ background:#EFEAE2; border-right:1px solid var(--grey); }}
section[data-testid="stSidebar"] h2, section[data-testid="stSidebar"] h3 {{ font-size:1.15rem; }}

/* Slider value labels default to the brass primary colour (2.8:1): use darker brass for AA */
[data-testid="stSliderThumbValue"], [data-testid="stSliderTickBarMin"], [data-testid="stSliderTickBarMax"] {{ color: var(--brass-ink) !important; }}
[data-testid="stDataFrame"], [data-testid="stDataEditor"] {{ border:1px solid var(--grey); border-radius:8px; }}

@media (max-width: 640px) {{
  .gl-brand {{ font-size:1.6rem; }}
  .gl-kpi-value {{ font-size:1.6rem; }}
  .gl-lede {{ font-size:1.15rem; }}
  .block-container {{ padding-left:1rem; padding-right:1rem; }}
}}
@media (min-width: 1800px) {{
  .block-container {{ max-width: 1500px; }}
  .gl-body, .gl-note {{ font-size:1.08rem; }}
}}
</style>
"""


def inject_css() -> None:
    # Strip comments and blank lines: a blank line would end Markdown's HTML block
    # and the rest of the stylesheet would show up as text.
    css = re.sub(r"/\*.*?\*/", "", _CSS, flags=re.S)
    css = "\n".join(line for line in css.splitlines() if line.strip())
    st.markdown(css, unsafe_allow_html=True)


def header(project_title: str) -> None:
    """Text-only header (no brand assets), brass rule, always-visible disclaimer."""
    st.markdown(
        f"""
        <div class="gl-header">
          <div class="gl-brand">BSC Growth Lab</div>
          <div class="gl-project">{html.escape(project_title)}</div>
        </div>
        <hr class="gl-rule"/>
        <div class="gl-disclaimer">{html.escape(DISCLAIMER)}</div>
        """,
        unsafe_allow_html=True,
    )


def label(text: str) -> None:
    st.markdown(f'<div class="gl-label">{html.escape(text)}</div>', unsafe_allow_html=True)


def lede(text: str) -> None:
    st.markdown(f'<div class="gl-lede">{html.escape(text)}</div>', unsafe_allow_html=True)


def body(text_html: str) -> None:
    """Paragraph text. Caller is responsible for escaping user data."""
    st.markdown(f'<div class="gl-body">{text_html}</div>', unsafe_allow_html=True)


def note(text_html: str) -> None:
    st.markdown(f'<div class="gl-note">{text_html}</div>', unsafe_allow_html=True)


def banner(text_html: str) -> None:
    st.markdown(f'<div class="gl-banner">{text_html}</div>', unsafe_allow_html=True)


def synthetic_banner(extra: str = "") -> None:
    banner(
        "<b>SYNTHETIC SAMPLE DATA</b> &nbsp;·&nbsp; The numbers on this page are made up "
        "to demonstrate the method. They are not findings about Bombay Shaving Company."
        + (f" {extra}" if extra else "")
    )


def kpi(label_text: str, value: str, note_text: str = "", accent: bool = False, small: bool = False) -> str:
    cls = "gl-kpi accent" if accent else "gl-kpi"
    vcls = "gl-kpi-value small" if small else "gl-kpi-value"
    note_html = f'<div class="gl-kpi-note">{html.escape(note_text)}</div>' if note_text else ""
    return (
        f'<div class="{cls}"><div class="gl-kpi-label">{html.escape(label_text)}</div>'
        f'<div class="{vcls}">{html.escape(value)}</div>{note_html}</div>'
    )


def kpi_row(cards: list[str]) -> None:
    cols = st.columns(len(cards))
    for col, card in zip(cols, cards):
        col.markdown(card, unsafe_allow_html=True)


def pills(tags: list[str], kind: str = "issue") -> str:
    return "".join(f'<span class="gl-pill {kind}">{html.escape(t)}</span>' for t in tags)


def footer(text_html: str) -> None:
    st.markdown(f'<div class="gl-foot">{text_html}</div>', unsafe_allow_html=True)


def _lum(hex_colour: str) -> float:
    rgb = [int(hex_colour.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    rgb = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def scale_colour(fraction: float, scale: list | None = None) -> str:
    """Colour at `fraction` (0-1) along a two-or-more-stop colour scale."""
    scale = scale or HEATMAP_SCALE
    f = min(max(fraction, 0.0), 1.0)
    for (p0, c0), (p1, c1) in zip(scale, scale[1:]):
        if f <= p1:
            t = 0 if p1 == p0 else (f - p0) / (p1 - p0)
            a = [int(c0[i:i + 2], 16) for i in (1, 3, 5)]
            b = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
            return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(a, b))
    return scale[-1][1]


def text_on(fill_hex: str) -> str:
    """Charcoal or white, whichever has more contrast on the fill (keeps WCAG AA)."""
    lf = _lum(fill_hex)
    return WHITE if (1.05) / (lf + 0.05) > (lf + 0.05) / (_lum(CHARCOAL) + 0.05) else CHARCOAL


def plotly_template() -> go.layout.Template:
    t = go.layout.Template()
    t.layout = go.Layout(
        font=dict(family="Inter, system-ui, sans-serif", color=CHARCOAL, size=13),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        colorway=CHART_COLOURS,
        title=dict(font=dict(family="Playfair Display, Georgia, serif", size=18, color=CHARCOAL)),
        xaxis=dict(gridcolor=GREY, linecolor=GREY, zerolinecolor=GREY, tickcolor=GREY, automargin=True),
        yaxis=dict(gridcolor=GREY, linecolor=GREY, zerolinecolor=GREY, tickcolor=GREY, automargin=True),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=CHARCOAL)),
        hoverlabel=dict(bgcolor=WHITE, bordercolor=GREY, font=dict(color=CHARCOAL)),
        margin=dict(l=10, r=10, t=40, b=10),
        colorscale=dict(sequential=HEATMAP_SCALE),
    )
    return t


def register_plotly_template() -> None:
    pio.templates["growthlab"] = plotly_template()
    pio.templates.default = "growthlab"


def show_chart(fig: go.Figure, key: str | None = None) -> None:
    """Render with our template, not Streamlit's theme (which would override colours)."""
    fig.update_layout(template="growthlab")
    st.plotly_chart(fig, theme=None, key=key, config={"displaylogo": False, "responsive": True})
