"""Single-source Light/Dark warm theme dictionary, Plotly template, and HTML tables."""

import html

# Warm palette derived from assets/logo_owl.png (zero blue anywhere).
THEMES = {
    "light": {
        "bg": "#FBF8F3",
        "card": "#FFFFFF",
        "card_alt": "#F5EFE6",
        "border": "#EADFCF",
        "text": "#2B1B12",
        "muted": "#6E5544",
        "accent": "#B45F1D",
        "pill_active": "#FEF3C7",
        "night": "#2B1B12",
        "day": "#F2A30F",
        "green": "#15803D",
        "green_bg": "#DCFCE7",
        "amber": "#B45309",
        "amber_bg": "#FEF3C7",
        "red": "#B91C1C",
        "red_bg": "#FEE2E2",
        "grid": "#EFE7DA",
        "input_bg": "#FFFFFF",
        "shadow": "0 2px 8px rgba(43, 27, 18, 0.05)",
    },
    "dark": {
        "bg": "#1A110B",
        "card": "#241810",
        "card_alt": "#2F2016",
        "border": "#3D2B1F",
        "text": "#F5EDE0",
        "muted": "#B8A292",
        "accent": "#D97706",
        "pill_active": "#3D2B1F",
        "night": "#F5EDE0",  # cream in dark mode for crisp contrast
        "day": "#F2A30F",
        "green": "#4ADE80",
        "green_bg": "#064E3B",
        "amber": "#FBBF24",
        "amber_bg": "#78350F",
        "red": "#F87171",
        "red_bg": "#7F1D1D",
        "grid": "#332419",
        "input_bg": "#2F2016",
        "shadow": "0 2px 8px rgba(0, 0, 0, 0.25)",
    },
}


def get_theme(dark_mode=False):
    """Return the active Light or Dark theme dictionary."""
    return THEMES["dark" if dark_mode else "light"]


def css_vars_block(dark_mode=False):
    """Emit CSS custom properties for the active theme."""
    t = get_theme(dark_mode)
    lines = [f"    --{k.replace('_', '-')}: {v};" for k, v in t.items()]
    return "<style>\n:root {\n" + "\n".join(lines) + "\n}\n</style>"


def apply_plotly_theme(fig, dark_mode=False):
    """Apply the active warm theme colors to a Plotly figure (no blue)."""
    t = get_theme(dark_mode)
    fig.update_layout(
        paper_bgcolor=t["card"],
        plot_bgcolor=t["card"],
        font=dict(color=t["text"]),
        title_font=dict(color=t["text"]),
        xaxis=dict(
            gridcolor=t["grid"],
            linecolor=t["border"],
            tickfont=dict(color=t["text"]),
            title_font=dict(color=t["text"]),
        ),
        yaxis=dict(
            gridcolor=t["grid"],
            linecolor=t["border"],
            tickfont=dict(color=t["text"]),
            title_font=dict(color=t["text"]),
        ),
        legend=dict(font=dict(color=t["text"]), title_font=dict(color=t["text"])),
        coloraxis_colorbar=dict(
            tickfont=dict(color=t["text"]), title_font=dict(color=t["text"])
        ),
        hoverlabel=dict(
            bgcolor=t["card_alt"], font_color=t["text"], bordercolor=t["border"]
        ),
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
                if val in ("Keep", "Pass") or (
                    val.startswith("₹") and not val.startswith("₹0.00")
                ) or val.startswith("+"):
                    cls = "owl-pos"
                elif "Probation" in val:
                    cls = "owl-warn"
                elif val in ("Pause", "Fail", "Negative") or val.startswith("-"):
                    cls = "owl-neg"
            cells.append(f'<td class="{cls}">{html.escape(val)}</td>')
        rows_html.append("<tr>" + "".join(cells) + "</tr>")
    return (
        f'<div class="owl-table-wrap"><table class="owl-table">'
        f'<thead><tr>{headers}</tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody></table></div>'
    )
