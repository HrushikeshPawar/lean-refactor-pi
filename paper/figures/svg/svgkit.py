"""Tiny SVG builder for the paper figures: rounded boxes, Lucide icons, wrapped text, arrows."""
import re
from pathlib import Path
from xml.sax.saxutils import escape

ICONS = Path(__file__).resolve().parent / "icons"
FONT = "Lato, 'DejaVu Sans', sans-serif"
INK, MUTED, ARROW = "#1F2937", "#4B5563", "#374151"


def _w(text: str, size: float, bold: bool) -> float:
    """Approximate rendered width of Lato text."""
    return len(text) * size * (0.53 if bold else 0.5)


def wrap(text: str, size: float, width: float, bold=False) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and _w(trial, size, bold) > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + [cur] if cur else lines


def _rounded(pts, r: float) -> str:
    """Polyline path with each bend rounded by a quadratic curve of radius up to r."""
    d = f"M {pts[0][0]},{pts[0][1]}"
    for (x0, y0), (x1, y1), (x2, y2) in zip(pts, pts[1:], pts[2:]):
        a = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        b = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        k = min(r, a / 2, b / 2)
        p = (x1 - (x1 - x0) / a * k, y1 - (y1 - y0) / a * k)
        q = (x1 + (x2 - x1) / b * k, y1 + (y2 - y1) / b * k)
        d += f" L {p[0]:.1f},{p[1]:.1f} Q {x1},{y1} {q[0]:.1f},{q[1]:.1f}"
    return d + f" L {pts[-1][0]},{pts[-1][1]}"


class Svg:
    def __init__(self, w: float, h: float):
        self.w, self.h, self.parts = w, h, []

    def add(self, s: str):
        self.parts.append(s)

    def rect(self, x, y, w, h, fill="#fff", stroke="#D5DBE3", rx=8, sw=1.2, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def text(self, x, y, s, size=15, bold=False, color=INK, anchor="middle", italic=False):
        weight = "700" if bold else "400"
        style = ' font-style="italic"' if italic else ""
        self.add(f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
                 f'fill="{color}" text-anchor="{anchor}"{style}>{escape(s)}</text>')

    def para(self, cx, top, s, width, size=15, bold=False, color=INK, lh=1.22, anchor="middle"):
        """Wrapped text block starting at `top`; returns the y just below it."""
        y = top + size * 0.82
        for line in wrap(s, size, width, bold):
            self.text(cx, y, line, size, bold, color, anchor)
            y += size * lh
        return y - size * 0.82 + size * (lh - 1)

    def icon(self, name, cx, cy, size=20, color=INK, sw=2.0):
        body = (ICONS / f"{name}.svg").read_text()
        inner = re.search(r"<svg[^>]*>(.*)</svg>", re.sub(r"<!--.*?-->", "", body, flags=re.S), re.S).group(1)
        k = size / 24
        self.add(f'<g transform="translate({cx - size / 2},{cy - size / 2}) scale({k})" fill="none" stroke="{color}" '
                 f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round">{inner}</g>')

    def arrow(self, pts, label=None, lx=None, ly=None, both=False, color=ARROW, sw=1.6, dash=None, size=13.5,
              anchor="middle", bg=None):
        d = _rounded(pts, 9)
        start = ' marker-start="url(#ah-start)"' if both else ""
        dd = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linejoin="round"'
                 f' marker-end="url(#ah)"{start}{dd}/>')
        if label:
            if bg:
                w = _w(label, size, False) + 8
                x0 = lx - w / 2 if anchor == "middle" else (lx - 4 if anchor == "start" else lx - w + 4)
                self.rect(x0, ly - size * 0.95, w, size * 1.3, fill=bg, stroke="none", rx=3, sw=0)
            self.text(lx, ly, label, size, color=MUTED, anchor=anchor)

    def handoff(self, cx, cy, color="#475569"):
        """Hand-off marker straddling the gap between two panels: white disc with a chevron."""
        self.add(f'<circle cx="{cx}" cy="{cy}" r="11" fill="#fff" stroke="#CBD2DC" stroke-width="1.2"/>')
        self.add(f'<path d="M {cx - 3},{cy - 5.5} L {cx + 3},{cy} L {cx - 3},{cy + 5.5}" fill="none" stroke="{color}" '
                 f'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>')

    def badge(self, cx, cy, n, color):
        self.add(f'<circle cx="{cx}" cy="{cy}" r="11" fill="{color}"/>')
        self.text(cx, cy + 5, str(n), 14, True, "#fff")

    def pill(self, x, y, label, fill, stroke, size=13):
        w = _w(label, size, False) + 16
        self.rect(x, y, w, size * 1.6, fill, stroke, rx=size * 0.8, sw=1)
        self.text(x + w / 2, y + size * 1.15, label, size)
        return w

    def svg(self) -> str:
        defs = (f'<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                f'orient="auto-start-reverse"><path d="M0,1 L9,5 L0,9 z" fill="{ARROW}"/></marker>'
                f'<marker id="ah-start" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                f'orient="auto-start-reverse"><path d="M0,1 L9,5 L0,9 z" fill="{ARROW}"/></marker></defs>')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}">{defs}<rect width="100%" height="100%" fill="#fff"/>'
                + "".join(self.parts) + "</svg>")

    def save(self, stem: Path):
        import cairosvg
        stem.with_suffix(".svg").write_text(self.svg(), encoding="utf-8")
        cairosvg.svg2pdf(bytestring=self.svg().encode(), write_to=str(stem.with_suffix(".pdf")))
        cairosvg.svg2png(bytestring=self.svg().encode(), write_to=str(stem.with_suffix(".png")), scale=3)
