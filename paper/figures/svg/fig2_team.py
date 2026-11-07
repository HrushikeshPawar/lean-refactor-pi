"""Figure 2: the team inside one run. Facts checked against agent-text/tools/delegate.yaml and agent-text/numbers.yaml."""
from pathlib import Path
from svgkit import Svg, MUTED

W, H = 920, 500
s = Svg(W, H)

# Sol (left)
SX, SY, SW, SH = 12, 100, 182, 130
s.rect(SX, SY, SW, SH, "#5B6CB8", "#4A5AA0", rx=12)
s.icon("compass", SX + SW / 2, SY + 22, 24, "#fff")
s.text(SX + SW / 2, SY + 54, "Sol", 19, True, "#fff")
s.text(SX + SW / 2, SY + 72, "GPT-6.1 Sol, orchestrator", 13, False, "#fff")
s.para(SX + SW / 2, SY + 80, "plans, delegates, guides workers and compiles its own drafts", SW - 18, size=13, color="#fff")

# workers panel (centre)
PX, PY, PW, PH = 248, 36, 330, 284
s.rect(PX, PY, PW, PH, "#E9EDFA", "#A9B4E0", rx=14, sw=1.3)
s.icon("cpu", PX + 26, PY + 22, 18, "#4A5AA0")
s.text(PX + 40, PY + 28, "DeepSeek V4.1 Flash workers", 16, True, "#2D3A6E", anchor="start")
for k in range(4):
    bx, by = PX + 16 + (k % 2) * 92, PY + 46 + (k // 2) * 68
    s.rect(bx, by, 84, 60, "#fff", "#8E9BD0", rx=9)
    s.icon("cpu", bx + 42, by + 22, 18, "#4A5AA0")
    s.text(bx + 42, by + 48, f"worker {k + 1}", 13.5, color="#2D3A6E")
mx, my = PX + 208, PY + 46
s.rect(mx, my, 106, 128, "#fff", "#8E9BD0", rx=9)
s.icon("git-merge", mx + 53, my + 48, 22, "#4A5AA0")
s.text(mx + 53, my + 80, "worker 5", 13.5, color="#2D3A6E")
s.text(mx + 53, my + 98, "merges", 12, color=MUTED)
x = PX + 16
s.text(PX + 16, PY + 194, "jobs", 13, True, "#2D3A6E", anchor="start")
x = PX + 50
for label in ["trim", "token", "heartbeat", "family", "merge"]:
    x += s.pill(x, PY + 180, label, "#fff", "#A9B4E0", size=12) + 4
s.para(PX + PW / 2, PY + 222, "trim lasts the whole run; a token, heartbeat or family island ends after 4 turns without a new best", PW - 30,
       size=13, color=MUTED)

# harness (right)
HX, HY, HW, HH = 650, 22, 258, 324
s.rect(HX, HY, HW, HH, "#FDF7DA", "#E8D88D", rx=14, sw=1.3)
s.icon("shield-check", HX + 24, HY + 22, 18, "#9C7F0A")
s.text(HX + 38, HY + 28, "Harness", 16, True, anchor="start")
cards = [("clipboard-list", "Idea board", ["I1 · measured score", "I2 · measured score", "I3 · measured score"], 102),
         ("compass", "Portfolio and gaps", [], 36),
         ("lightbulb", "Rules", ["starts a merge when jobs have new record nodes",
                                 "starts a job when Sol leaves a gap open for 5 requests"], 116)]
y = HY + 44
for ic, title, lines, h in cards:
    s.rect(HX + 10, y, HW - 20, h, "#fff", "#E2D59A", rx=9)
    s.icon(ic, HX + 28, y + 18, 15, "#9C7F0A")
    s.text(HX + 42, y + 23, title, 14, True, anchor="start")
    yy = y + 32
    for line in lines:
        yy = s.para(HX + 24, yy, line, HW - 40, size=13, color=MUTED, anchor="start") + 4
    y += h + 8

# bottom row: candidate graph and Lean service
GX, GY, GW, GH = 278, 372, 260, 64
s.rect(GX, GY, GW, GH, "#EEF1F5", "#C3CBD6", rx=12)
s.icon("share-2", GX + 34, GY + GH / 2, 22, "#475569")
s.text(GX + GW / 2 + 16, GY + 38, "Shared candidate graph", 15, True)
LX, LY, LW, LH = 650, 404, 258, 70
s.rect(LX, LY, LW, LH, "#FBE8D2", "#E2B57A", rx=12)
s.icon("server-cog", LX + 34, LY + LH / 2, 22, "#B7791F")
s.text(LX + LW / 2 + 16, LY + 41, "Shared Lean service", 15, True)

# arrows
s.arrow([(SX + SW, 160), (PX, 160)], "delegate", lx=(SX + SW + PX) / 2, ly=150, sw=2.2, size=13)
s.arrow([(HX, 250), (PX + PW, 250)], "starts jobs", lx=(HX + PX + PW) / 2, ly=240, dash="5 4", size=13)
s.arrow([(HX + HW / 2, HY), (HX + HW / 2, 10), (SX + SW / 2, 10), (SX + SW / 2, SY)], "gaps and updates",
        lx=430, ly=14, size=13, bg="#fff")
s.arrow([(410, PY + PH), (410, GY)], "write nodes", lx=418, ly=342, anchor="start", size=13)
s.arrow([(GX, GY + GH / 2), (140, GY + GH / 2), (140, SY + SH)], "read", lx=206, ly=GY + GH / 2 - 6, size=13)
s.arrow([(60, SY + SH), (60, 462), (LX, 462)], "compile / verdict", lx=360, ly=480, both=True, size=13)
s.arrow([(560, PY + PH), (560, 354), (690, 354), (690, LY)], "compile / verdict", lx=622, ly=374, both=True, size=13)
s.arrow([(884, LY), (884, HY + HH)])
s.text(876, 368, "measured: compiles?,", 13, color=MUTED, anchor="end")
s.text(876, 385, "tokens, heartbeats", 13, color=MUTED, anchor="end")

s.save(Path(__file__).resolve().parent / "out" / "fig2_team")
print("ok")
