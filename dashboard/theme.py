"""Single-source Light/Dark theme dictionary, CSS generator, Plotly template, and HTML tables."""

import html

# One theme dictionary drives both CSS variables and Plotly chart templates.
THEMES = {
    "light": {
        "bg": "#FFFFFF",
        "surface": "#F8FAFC",
        "surface_alt": "#F1F5F9",
        "border": "#D0D7DE",
        "text": "#0F172A",
        "muted": "#475569",
        "header_bg": "#1E2A5A",
        "header_text": "#FFFFFF",
        "header_sub": "#CBD5E1",
        "night": "#1E2A5A",
        "day": "#F5A524",
        "green": "#15803D",
        "green_bg": "#DCFCE7",
        "amber": "#B45309",
        "amber_bg": "#FEF3C7",
        "red": "#B91C1C",
        "red_bg": "#FEE2E2",
        "grid": "#E2E8F0",
        "input_bg": "#FFFFFF",
    },
    "dark": {
        "bg": "#0B1120",
        "surface": "#111827",
        "surface_alt": "#1E293B",
        "border": "#334155",
        "text": "#F1F5F9",
        "muted": "#94A3B8",
        "header_bg": "#1E2A5A",
        "header_text": "#FFFFFF",
        "header_sub": "#CBD5E1",
        "night": "#60A5FA",  # lighter blue for dark-mode readability
        "day": "#F5A524",
        "green": "#4ADE80",
        "green_bg": "#064E3B",
        "amber": "#FBBF24",
        "amber_bg": "#78350F",
        "red": "#F87171",
        "red_bg": "#7F1D1D",
        "grid": "#1E293B",
        "input_bg": "#1E293B",
    },
}


def get_theme(dark_mode=False):
    """Return the active theme dictionary."""
    return THEMES["dark" if dark_mode else "light"]


def build_css(dark_mode=False):
    """Generate all CSS from the active theme dictionary."""
    t = get_theme(dark_mode)
    return f"""
    <style>
    :root {{
        --bg: {t['bg']};
        --surface: {t['surface']};
        --surface-alt: {t['surface_alt']};
        --border: {t['border']};
        --text: {t['text']};
        --muted: {t['muted']};
        --header-bg: {t['header_bg']};
        --header-text: {t['header_text']};
        --header-sub: {t['header_sub']};
        --night: {t['night']};
        --day: {t['day']};
        --green: {t['green']};
        --green-bg: {t['green_bg']};
        --amber: {t['amber']};
        --amber-bg: {t['amber_bg']};
        --red: {t['red']};
        --red-bg: {t['red_bg']};
        --input-bg: {t['input_bg']};
    }}

    /* Global page, sidebar, and typography */
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{
        background-color: var(--bg) !important;
        color: var(--text) !important;
    }}
    [data-testid="stSidebar"], [data-testid="stSidebarContent"] {{
        background-color: var(--surface) !important;
        color: var(--text) !important;
        border-right: 1px solid var(--border);
    }}
    .block-container {{
        padding-top: 3.2rem !important;
        max-width: 1280px;
    }}
    h1, h2, h3, h4, p, label {{
        color: var(--text);
    }}
    [data-testid="stCaptionContainer"] *, .stCaption {{
        color: var(--muted) !important;
    }}

    /* Header banner */
    .owl-header {{
        display: flex;
        align-items: center;
        gap: 14px;
        background-color: var(--header-bg);
        color: var(--header-text);
        padding: 14px 20px;
        border-radius: 8px;
        margin-bottom: 14px;
        border: 1px solid var(--border);
    }}
    .owl-header-title {{
        color: var(--header-text) !important;
        font-size: 1.45rem;
        font-weight: 700;
        margin: 0;
        line-height: 1.2;
    }}
    .owl-header-sub {{
        color: var(--header-sub) !important;
        font-size: 0.88rem;
        margin: 2px 0 0 0;
    }}

    /* Cards & panels */
    div[data-testid="stMetric"] {{
        background-color: var(--surface) !important;
        border: 1px solid var(--border) !important;
        border-radius: 8px !important;
        padding: 12px 14px !important;
    }}
    .owl-card {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        border-radius: 8px;
        padding: 12px 14px;
        margin-bottom: 10px;
    }}
    .owl-city-card {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        border-radius: 8px;
        padding: 12px 14px;
        height: 100%;
    }}
    .owl-badge {{
        display: inline-block;
        font-size: 0.75rem;
        font-weight: 600;
        padding: 2px 8px;
        border-radius: 999px;
    }}
    .owl-badge-keep {{ background-color: var(--green-bg); color: var(--green) !important; }}
    .owl-badge-prob {{ background-color: var(--amber-bg); color: var(--amber) !important; }}
    .owl-badge-pause {{ background-color: var(--red-bg); color: var(--red) !important; }}

    /* Inputs, selects, dropdown menus, tags, steppers, code, expanders, tabs */
    [data-baseweb="select"] > div,
    [data-baseweb="select"] > div > div,
    div[data-baseweb="input"] > div,
    input, textarea {{
        background-color: {t['input_bg']} !important;
        color: {t['text']} !important;
        border-color: {t['border']} !important;
    }}
    [data-baseweb="select"] svg {{
        fill: {t['text']} !important;
        color: {t['text']} !important;
    }}
    [data-baseweb="tag"] {{
        background: {t['surface_alt']} !important;
        background-color: {t['surface_alt']} !important;
        color: {t['text']} !important;
        border: 1px solid {t['border']} !important;
    }}
    [data-baseweb="tag"] span, [data-baseweb="tag"] svg {{
        color: {t['text']} !important;
        fill: {t['text']} !important;
    }}
    div[data-baseweb="popover"],
    div[data-baseweb="popover"] > div,
    [data-testid="stSelectboxVirtualDropdown"],
    [data-testid="stSelectboxVirtualDropdown"] *,
    [role="listbox"],
    [role="listbox"] *,
    ul[data-baseweb="menu"],
    ul[data-baseweb="menu"] li,
    li[role="option"] {{
        background-color: {t['surface']} !important;
        color: {t['text']} !important;
    }}
    li[role="option"]:hover, li[aria-selected="true"] {{
        background-color: {t['surface_alt']} !important;
    }}
    button[data-testid="stNumberInputStepDown"],
    button[data-testid="stNumberInputStepUp"] {{
        background-color: {t['surface_alt']} !important;
        color: {t['text']} !important;
        border-color: {t['border']} !important;
    }}
    [data-testid="stRadio"] input[type="radio"] + div,
    [data-testid="stRadio"] div[role="radiogroup"] label > div:first-child {{
        background-color: {t['surface_alt']} !important;
        border-color: {t['border']} !important;
    }}
    div[data-testid="stMetricDelta"] {{
        background-color: {t['surface_alt']} !important;
        color: {t['text']} !important;
        border-radius: 6px;
        padding: 2px 6px;
    }}
    code, pre {{
        background-color: {t['surface_alt']} !important;
        color: {t['text']} !important;
        border: 1px solid {t['border']} !important;
    }}
    button[kind="secondary"], button[data-testid="stBaseButton-secondary"] {{
        background-color: {t['surface_alt']} !important;
        color: {t['text']} !important;
        border: 1px solid {t['border']} !important;
        border-radius: 6px !important;
    }}
    details, [data-testid="stExpander"],
    details > summary, details[open] > summary,
    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary:hover,
    [data-testid="stExpander"] summary:focus {{
        background-color: {t['surface']} !important;
        color: {t['text']} !important;
        border-color: {t['border']} !important;
        border-radius: 8px !important;
    }}
    button[data-baseweb="tab"] {{
        color: var(--muted) !important;
    }}
    button[data-baseweb="tab"][aria-selected="true"] {{
        color: var(--night) !important;
        border-bottom-color: var(--night) !important;
    }}

    /* Styled HTML tables (replaces st.dataframe so dark/light CSS applies) */
    .owl-table-wrap {{
        overflow-x: auto;
        border: 1px solid var(--border);
        border-radius: 8px;
        margin-bottom: 12px;
    }}
    .owl-table {{
        width: 100%;
        border-collapse: collapse;
        font-size: 0.86rem;
        background-color: var(--bg);
        color: var(--text);
    }}
    .owl-table th {{
        background-color: var(--surface-alt);
        color: var(--text);
        text-align: left;
        padding: 8px 10px;
        border-bottom: 1px solid var(--border);
        font-weight: 600;
        white-space: nowrap;
    }}
    .owl-table td {{
        padding: 7px 10px;
        border-bottom: 1px solid var(--border);
        color: var(--text);
        white-space: nowrap;
    }}
    .owl-table td:first-child {{
        white-space: normal;
    }}
    .owl-table tr:last-child td {{
        border-bottom: none;
    }}
    .owl-pos {{ color: var(--green) !important; font-weight: 600; }}
    .owl-neg {{ color: var(--red) !important; font-weight: 600; }}
    .owl-warn {{ color: var(--amber) !important; font-weight: 600; }}

    /* Footer */
    .owl-footer {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        border-radius: 8px;
        padding: 10px 14px;
        margin-top: 20px;
        font-size: 0.84rem;
        color: var(--muted);
    }}
    .owl-footer a {{
        color: var(--night) !important;
        text-decoration: underline;
    }}
    </style>
    """


def apply_plotly_theme(fig, dark_mode=False):
    """Apply the active theme colors to a Plotly figure."""
    t = get_theme(dark_mode)
    fig.update_layout(
        paper_bgcolor=t["bg"],
        plot_bgcolor=t["bg"],
        font=dict(color=t["text"]),
        title_font=dict(color=t["text"]),
        xaxis=dict(gridcolor=t["grid"], linecolor=t["border"], tickfont=dict(color=t["text"]), title_font=dict(color=t["text"])),
        yaxis=dict(gridcolor=t["grid"], linecolor=t["border"], tickfont=dict(color=t["text"]), title_font=dict(color=t["text"])),
        legend=dict(font=dict(color=t["text"]), title_font=dict(color=t["text"])),
        coloraxis_colorbar=dict(tickfont=dict(color=t["text"]), title_font=dict(color=t["text"])),
        hoverlabel=dict(bgcolor=t["surface_alt"], font_color=t["text"], bordercolor=t["border"]),
    )
    return fig


def render_html_table(df, status_cols=()):
    """Render a DataFrame as a theme-aware HTML table with no index column."""
    headers = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    rows_html = []
    for _, row in df.iterrows():
        cells = []
        for col in df.columns:
            val = str(row[col])
            cls = ""
            if col in status_cols:
                if val in ("Keep", "Pass") or (val.startswith("₹") and not val.startswith("₹0.00")) or val.startswith("+"):
                    cls = "owl-pos"
                elif "Probation" in val:
                    cls = "owl-warn"
                elif val in ("Pause", "Fail", "Negative") or val.startswith("-"):
                    cls = "owl-neg"
            cells.append(f'<td class="{cls}">{html.escape(val)}</td>')
        rows_html.append("<tr>" + "".join(cells) + "</tr>")
    return f'<div class="owl-table-wrap"><table class="owl-table"><thead><tr>{headers}</tr></thead><tbody>{"".join(rows_html)}</tbody></table></div>'
