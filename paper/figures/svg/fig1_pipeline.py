"""Figure 1: the pipeline for one benchmark row. Facts checked against the code (see paperbanana/descriptions)."""
from pathlib import Path
from svgkit import Svg, MUTED

W, H = 920, 560
s = Svg(W, H)
TOP, BOT = 6, 554  # panel extent

# palette: (panel fill, panel stroke, badge/icon colour)
GRAY = ("#F1F3F6", "#CBD2DC", "#64748B")
SAND = ("#FBF0E1", "#E7CDA6", "#B7791F")
YELL = ("#FDF7DA", "#E8D88D", "#9C7F0A")
LAV = ("#F2EFFB", "#CEC5EE", "#6B5BB5")
MINT = ("#E8F6EE", "#B5DDC7", "#2F855A")
cols = [(6, 112, GRAY, "Benchmark problem", None), (132, 138, SAND, "Lean measurement", "compiles and profiles the reference proof"),
        (284, 130, YELL, "Packet", "≤ 40k characters, facts only"), (428, 366, LAV, "arena run", "one child process per problem"),
        (808, 106, MINT, "Submit", None)]

for i, (x, w, (fill, stroke, accent), title, sub) in enumerate(cols, 1):
    s.rect(x, TOP, w, BOT - TOP, fill, stroke, rx=14, sw=1.3)
    s.badge(x + w / 2, 30, i, accent)
    s.para(x + w / 2, 46, title, w - 12, size=17, bold=True)
    if sub:
        s.para(x + w / 2, 86 if title != "arena run" else 68, sub, w - 14, size=12, color=MUTED)

# gap chevrons for the two plain hand-offs (1->2, 2->3); 3->4 is only "first message", 4->5 only graph->result.json
for gx in (125, 277):
    s.handoff(gx, 262)


def card(x, y, w, h, icon, label, accent, size=14.5, fill="#fff", stroke="#D5DBE3", bold=False, dash=None):
    s.rect(x, y, w, h, fill, stroke, rx=9, dash=dash)
    s.icon(icon, x + w / 2, y + 20, 20, accent)
    s.para(x + w / 2, y + 36, label, w - 10, size=size, bold=bold)


# 1. Benchmark row
for k, (ic, lab) in enumerate([("file-text", "Theorem statement"), ("file-text", "Reference proof"),
                                ("list-checks", "Listed Lean toolchains")]):
    card(16, 100 + k * 150, 92, 132, ic, lab, GRAY[2], size=15)

# 2. Lean measurement
for k, (ic, lab) in enumerate([("book-open", "Context (imports, opens, declarations)"), ("target", "Goal before each step"),
                                ("activity", "Heartbeats per line"), ("square-dashed", "Floor (statement closed with sorry)")]):
    card(142, 140 + k * 102, 118, 94, ic, lab, SAND[2], size=13)

# 3. Packet: one document card with four facts
px, py, pw, ph = 294, 140, 110, 400
s.rect(px, py, pw, ph, "#fff", "#D5DBE3", rx=9)
s.icon("package", px + pw / 2, py + 22, 22, YELL[2])
y = py + 44
for k, item in enumerate(["Scoring rule with this problem's numbers", "Reference proof, priced per step", "Goals",
                          "Ranked declarations"]):
    if k:
        s.add(f'<line x1="{px + 14}" y1="{y + 4}" x2="{px + pw - 14}" y2="{y + 4}" stroke="#E5E7EB" stroke-width="1"/>')
        y += 26
    y = s.para(px + pw / 2, y, item, pw - 12, size=13.5) + 14

# 4. arena run
fx, fy, fw, fh = 440, 86, 342, 458
s.rect(fx, fy, fw, fh, "none", "#9C90D0", rx=10, sw=1.2, dash="5 4")
# Sol
sx, sy, sw_, sh = 494, 100, 134, 54
s.rect(sx, sy, sw_, sh, "#5B6CB8", "#4A5AA0", rx=10)
s.icon("compass", sx + 24, sy + sh / 2, 22, "#fff")
s.text(sx + 80, sy + 25, "Sol", 17, True, "#fff")
s.text(sx + 80, sy + 43, "orchestrator", 13, False, "#E8ECFA")
s.arrow([(px + pw, 176), (464, 176), (464, sy + sh / 2), (sx, sy + sh / 2)])
s.text(472, 171, "first", 12.5, color=MUTED, anchor="start")
s.text(472, 185, "message", 12.5, color=MUTED, anchor="start")
MONO = "'DejaVu Sans Mono', monospace"


def tools(x, y, w, title, rows, icon):
    """A tool card: heading plus rows of monospace chips (tool names from agent-text/tool-schemas.json)."""
    h = 28 + 24 * len(rows)
    s.rect(x, y, w, h, "#fff", "#CEC5EE", rx=10, sw=1.1)
    s.icon(icon, x + 15, y + 14, 13, LAV[2], sw=2.2)
    s.text(x + 27, y + 19, title, 13, True, anchor="start")
    for r, row in enumerate(rows):
        cx = x + 9
        for name in row:
            cw = len(name) * 12 * 0.6 + 12
            s.rect(cx, y + 27 + r * 24, cw, 19, "#F2EFFB", "#CEC5EE", rx=9.5, sw=0.9)
            s.add(f'<text x="{cx + cw / 2}" y="{y + 41 + r * 24}" font-family="{MONO}" font-size="12" '
                  f'fill="#2D3A6E" text-anchor="middle">{name}</text>')
            cx += cw + 5


# Sol-only tools (agent-text/tool-schemas.json role "sol"; run = code mode, on by default)
tools(638, 92, 138, "Sol only", [["delegate", "jobs"], ["await_results"], ["cancel", "run"]], "compass")
# workers group
gx, gy, gw, gh = 452, 196, 318, 82
s.rect(gx, gy, gw, gh, "#E9EDFA", "#A9B4E0", rx=10)
s.text(gx + gw / 2, gy + 17, "DeepSeek V4.1 Flash workers", 13.5, True, "#2D3A6E")
for k in range(5):
    bx = gx + 10 + k * 61
    merge = k == 4
    s.rect(bx, gy + 26, 54, 46, "#fff", "#8E9BD0", rx=7)
    s.icon("git-merge" if merge else "cpu", bx + 27, gy + 41, 16, "#4A5AA0")
    s.text(bx + 27, gy + 64, f"worker {k + 1}", 11.5, color="#2D3A6E")
s.arrow([(sx + sw_ / 2, sy + sh), (sx + sw_ / 2, gy)], "delegate", lx=sx + sw_ / 2 + 8, ly=sy + sh + 25,
        anchor="start", size=12.5)
# bottom row: ledger, Lean service, graph (graph nearest to column 5)
by, bh, bw = 318, 138, 100
boxes = [(458, "wallet", "Spend ledger", "one total, stops at the limit", "#fff", "#D5DBE3", "#64748B"),
         (566, "server-cog", "Shared Lean service", "measurement toolchain; each new best on all", "#FBE8D2", "#E2B57A", "#B7791F"),
         (674, "share-2", "Shared candidate graph", None, "#EEF1F5", "#C3CBD6", "#475569")]
for bx, ic, title, sub, fill, stroke, accent in boxes:
    s.rect(bx, by, bw, bh, fill, stroke, rx=10)
    s.icon(ic, bx + bw / 2, by + 20, 20, accent)
    yy = s.para(bx + bw / 2, by + 36, title, bw - 10, size=14, bold=True)
    if sub:
        s.para(bx + bw / 2, yy + 2, sub, bw - 10, size=12.5, color=MUTED)
# tools every agent has (roles "worker" and "sol"; patterns when strategy cards are on, the campaign default)
tools(452, 464, 318, "tools for every agent",
      [["compile", "goal", "search", "read", "scratch"], ["diagnose", "ideas", "card", "patterns"]], "layers")
s.arrow([(616, gy + gh), (616, by)], "compile / verdict", lx=622, ly=303, both=True, anchor="start", size=12.5)
s.arrow([(724, gy + gh), (724, by)], "nodes", lx=730, ly=303, anchor="start", size=12.5)

# 5. Submit
cx5 = 861
card(818, 100, 86, 70, "file-json", "result.json", MINT[2], size=14)
s.arrow([(cx5, 170), (cx5, 196)])
s.rect(818, 196, 86, 150, "#fff", "#D5DBE3", rx=9)
s.icon("shield-check", cx5, 218, 22, MINT[2])
yy = s.para(cx5, 236, "arena submit", 80, size=14.5, bold=True)
yy = s.para(cx5, yy + 4, "static gate", 80, size=12.5, color=MUTED)
s.para(cx5, yy + 4, "cold compile on every toolchain", 80, size=12.5, color=MUTED)
s.arrow([(cx5, 346), (cx5, 372)])
card(818, 372, 86, 70, "file-check", "proofs.jsonl", MINT[2], size=14, fill="#CDEBDB", stroke="#8CCBA9", bold=True)
# the only 4 -> 5 arrow: graph -> result.json
s.arrow([(674 + bw, by + bh / 2), (800, by + bh / 2), (800, 135), (818, 135)])

s.save(Path(__file__).resolve().parent / "out" / "fig1_pipeline")
print("ok")
