"""SVG u-chart for one family. No plotting library."""
from xml.sax.saxutils import escape

W, H = 760, 340
LEFT, RIGHT, TOP, BOTTOM = 60, 20, 40, 60


def render(family, baseline, rows):
    """Return an SVG document: rate points, center line, and the UCL step line (per 1000)."""
    n = len(rows)
    ymax = max([r["rate"] for r in rows] + [r["ucl"] for r in rows]) * 1000 * 1.1 or 1.0
    pw, ph = W - LEFT - RIGHT, H - TOP - BOTTOM

    def x(i):
        return LEFT + (pw * (i + 0.5) / n)

    def y(rate):
        return TOP + ph - ph * (rate * 1000) / ymax

    step = pw / n
    ucl_pts = []
    for i, r in enumerate(rows):
        ucl_pts += [f"{x(i) - step / 2:.1f},{y(r['ucl']):.1f}", f"{x(i) + step / 2:.1f},{y(r['ucl']):.1f}"]
    rate_pts = " ".join(f"{x(i):.1f},{y(r['rate']):.1f}" for i, r in enumerate(rows))
    center_y = y(rows[0]["center"]) if rows else TOP + ph
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="{LEFT}" y="22" font-family="sans-serif" font-size="14">'
        f'{escape(family)}: complaints per 1000 units (baseline {escape(baseline)})</text>',
        f'<line x1="{LEFT}" y1="{TOP + ph}" x2="{LEFT + pw}" y2="{TOP + ph}" stroke="black"/>',
        f'<line x1="{LEFT}" y1="{TOP}" x2="{LEFT}" y2="{TOP + ph}" stroke="black"/>',
        f'<text x="{LEFT - 6}" y="{TOP + 4}" font-family="sans-serif" font-size="10" '
        f'text-anchor="end">{ymax:.2f}</text>',
        f'<text x="{LEFT - 6}" y="{TOP + ph}" font-family="sans-serif" font-size="10" text-anchor="end">0</text>',
        f'<line x1="{LEFT}" y1="{center_y:.1f}" x2="{LEFT + pw}" y2="{center_y:.1f}" stroke="green"/>',
        f'<polyline points="{" ".join(ucl_pts)}" fill="none" stroke="red" stroke-dasharray="4 3"/>',
        f'<polyline points="{rate_pts}" fill="none" stroke="steelblue"/>',
    ]
    for i, r in enumerate(rows):
        flagged = any(s in ("CTS001", "CTS002", "CTS003", "CTS004", "CTS005") for s in r["ids"])
        color = "red" if flagged else "steelblue"
        title = escape(f"{r['period']}: {r['count']} / {r['units']} {' '.join(r['ids'])}".strip())
        out.append(f'<circle cx="{x(i):.1f}" cy="{y(r["rate"]):.1f}" r="3.5" fill="{color}"><title>{title}</title></circle>')
        if i % max(1, n // 8) == 0 or i == n - 1:
            out.append(f'<text x="{x(i):.1f}" y="{TOP + ph + 16}" font-family="sans-serif" font-size="10" '
                       f'text-anchor="middle">{escape(r["period"])}</text>')
    out.append(f'<text x="{LEFT}" y="{H - 12}" font-family="sans-serif" font-size="10">'
               'blue: rate; green: center u0; red dashed: UCL; red point: signal</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"
