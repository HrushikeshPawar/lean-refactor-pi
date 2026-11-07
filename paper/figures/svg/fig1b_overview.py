"""Figure 1, alternative view: a five-stage strip on top, with stage 4 (arena run) zoomed into a detail panel."""
from pathlib import Path
from svgkit import Svg, MUTED

W, H = 920, 462
s = Svg(W, H)

GRAY = ("#F1F3F6", "#CBD2DC", "#64748B")
SAND = ("#FBF0E1", "#E7CDA6", "#B7791F")
YELL = ("#FDF7DA", "#E8D88D", "#9C7F0A")
LAV = ("#F2EFFB", "#CEC5EE", "#6B5BB5")
MINT = ("#E8F6EE", "#B5DDC7", "#2F855A")

# --- overview strip ----------------------------------------------------------------------------------------
stages = [(GRAY, "file-text", "Benchmark row", "statement, reference proof, listed Lean toolchains"),
          (SAND, "activity", "Lean measurement", "context, goal before each step, heartbeats per line, sorry floor"),
          (YELL, "package", "Packet", "≤ 40k characters of measured facts, no proof hints"),
          (LAV, "compass", "arena run", "one child process per row, shown below"),
          (MINT, "shield-check", "Submit", "static gate, cold compile on every toolchain, proofs.jsonl")]
CW, CY, CH = 160, 8, 112
for i, ((fill, stroke, accent), ic, title, sub) in enumerate(stages):
    x = 10 + i * (CW + 25)
    s.rect(x, CY, CW, CH, fill, stroke, rx=12, sw=1.4 if i == 3 else 1.2)
    s.badge(x + 20, CY + 21, i + 1, accent)
    s.text(x + 36, CY + 26, title, 14.5, True, anchor="start")
    s.para(x + CW / 2, CY + 40, sub, CW - 14, size=13, color=MUTED)
    if i < 4:
        s.handoff(x + CW + 12.5, CY + CH / 2)

# --- zoom wedge from stage 4 to the detail panel -------------------------------------------------------------
z4 = 10 + 3 * (CW + 25)
DY = 142
s.add(f'<path d="M {z4},{CY + CH} L {z4 + CW},{CY + CH} L 910,{DY} L 10,{DY} Z" fill="#E4DFF7" opacity="0.55"/>')
s.add(f'<path d="M {z4},{CY + CH} L 10,{DY} M {z4 + CW},{CY + CH} L 910,{DY}" stroke="#B4A9E4" stroke-width="1" '
      f'stroke-dasharray="3 3" fill="none"/>')

# --- detail panel: inside one arena run ---------------------------------------------------------------------
s.rect(10, DY, 900, H - DY - 6, "#F2EFFB", "#CEC5EE", rx=14, sw=1.3)
s.badge(32, DY + 22, 4, LAV[2])
s.text(50, DY + 27, "Inside one arena run", 15, True, anchor="start")
s.text(212, DY + 27, "every agent runs in the Pi coding agent", 13, color=MUTED, anchor="start", italic=True)


def box(x, y, w, h, icon, title, sub, fill, stroke, accent, size=14):
    s.rect(x, y, w, h, fill, stroke, rx=10)
    s.icon(icon, x + w / 2, y + 20, 20, accent)
    yy = s.para(x + w / 2, y + 36, title, w - 10, size=size, bold=True)
    if sub:
        s.para(x + w / 2, yy + 2, sub, w - 10, size=13, color=MUTED)


ROW = 182  # top of the main row
box(28, ROW + 8, 92, 78, "package", "Packet", "from stage 3", "#FDF7DA", "#E8D88D", YELL[2])
# Sol
s.rect(172, ROW, 118, 94, "#5B6CB8", "#4A5AA0", rx=12)
s.icon("compass", 231, ROW + 24, 22, "#fff")
s.text(231, ROW + 58, "Sol", 17, True, "#fff")
s.text(231, ROW + 77, "orchestrator", 13, False, "#E8ECFA")
s.arrow([(120, ROW + 47), (172, ROW + 47)])
s.text(146, ROW + 20, "first", 13, color=MUTED)
s.text(146, ROW + 36, "message", 13, color=MUTED)
# workers
GX, GW = 352, 290
s.rect(GX, ROW, GW, 94, "#E9EDFA", "#A9B4E0", rx=12)
s.text(GX + GW / 2, ROW + 18, "DeepSeek V4.1 Flash workers", 13.5, True, "#2D3A6E")
for k in range(5):
    bx = GX + 10 + k * 55
    merge = k == 4
    s.rect(bx, ROW + 28, 50, 56, "#F6F7FD" if merge else "#fff", "#8E9BD0", rx=8, dash="4 3" if merge else None)
    s.icon("git-merge" if merge else "cpu", bx + 25, ROW + 46, 15, "#4A5AA0")
    if merge:
        s.text(bx + 25, ROW + 66, "merge", 11.5, color="#2D3A6E")
        s.text(bx + 25, ROW + 78, "slot", 11.5, color="#2D3A6E")
    else:
        s.text(bx + 25, ROW + 72, f"worker {k + 1}", 11.5, color="#2D3A6E")
s.arrow([(290, ROW + 47), (GX, ROW + 47)])
s.text(321, ROW + 38, "delegate", 13, color=MUTED)
# graph and result
box(688, ROW + 4, 100, 86, "share-2", "Shared candidate graph", None, "#EEF1F5", "#C3CBD6", "#475569", size=13.5)
s.arrow([(GX + GW, ROW + 47), (688, ROW + 47)])
s.text(665, ROW + 38, "nodes", 13, color=MUTED)
box(818, ROW + 8, 76, 78, "file-json", "result.json", "to stage 5", "#E8F6EE", "#B5DDC7", MINT[2], size=13)
s.arrow([(788, ROW + 47), (818, ROW + 47)])

# bottom row
BY = 322
box(28, BY, 150, 126, "wallet", "Spend ledger", "actual cost after every call, one total; stop shown only in the last 10%", "#fff", "#D5DBE3", "#64748B")
box(400, BY, 194, 126, "server-cog", "Shared Lean service", "compiles on the measurement toolchain; checks each new best on all toolchains", "#FBE8D2", "#E2B57A",
    "#B7791F")
s.arrow([(497, ROW + 94), (497, BY)], both=True)
s.text(505, ROW + 120, "compile / verdict", 13, color=MUTED, anchor="start")
s.arrow([(231, ROW + 94), (231, ROW + 116), (330, ROW + 116), (330, BY + 63), (400, BY + 63)], both=True)
s.text(322, ROW + 168, "compile / verdict", 13, color=MUTED, anchor="end")
for k, (ic, lab) in enumerate([("database", "search: SQLite index"), ("layers", "patterns: 27 strategy cards")]):
    ty = BY + 40 + k * 33
    s.rect(660, ty, 222, 28, "#fff", "#CEC5EE", rx=14, sw=1)
    s.icon(ic, 677, ty + 14, 14, LAV[2], sw=2.2)
    s.text(691, ty + 19, lab, 13, anchor="start")
s.text(771, BY + 28, "tools every agent can query", 13, color=MUTED, italic=True)

s.save(Path(__file__).resolve().parent / "out" / "fig1b_overview")
print("ok")
