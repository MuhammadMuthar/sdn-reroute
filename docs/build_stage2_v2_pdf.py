#!/usr/bin/env python3
"""Builds the expanded Stage 2 milestone report (v2, A4, about 4 pages).

  python3 analysis/stage2_v2_figures.py          # figures/s2v2_*.png, docs/stage2_v2_numbers.md
  python3 docs/build_stage2_v2_pdf.py docs/EE353_Stage2_Milestone_v2_Mutahar_Uswa.pdf

Every number in the text is in docs/stage2_v2_numbers.md, docs/stage2_numbers.md
or the result summary named for it in docs/stage2_report.md. Needs reportlab
and the Liberation fonts (apt: fonts-liberation).
"""

import os
import sys

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.fonts import addMapping
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (HRFlowable, Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

OUT = sys.argv[1]
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FD = "/usr/share/fonts/truetype/liberation/"
for name, f in [("Serif", "LiberationSerif-Regular.ttf"), ("Serif-B", "LiberationSerif-Bold.ttf"),
                ("Serif-I", "LiberationSerif-Italic.ttf"), ("Serif-BI", "LiberationSerif-BoldItalic.ttf"),
                ("Sans", "LiberationSans-Regular.ttf"), ("Sans-B", "LiberationSans-Bold.ttf"),
                ("Sans-I", "LiberationSans-Italic.ttf"), ("Sans-BI", "LiberationSans-BoldItalic.ttf")]:
    pdfmetrics.registerFont(TTFont(name, FD + f))
for fam in ("Serif", "Sans"):
    addMapping(fam, 0, 0, fam); addMapping(fam, 1, 0, fam + "-B")
    addMapping(fam, 0, 1, fam + "-I"); addMapping(fam, 1, 1, fam + "-BI")

INK = colors.HexColor("#111111")        # headings, title, rules
CHAR = colors.HexColor("#333333")       # charcoal accents
SOFT = colors.HexColor("#f3f3f1")       # light grey box fill
HEAD = colors.HexColor("#e4e4e2")       # table header fill
RULE = colors.HexColor("#9a9a9a")       # thin grey rules
GREEN, AMBER, GREY = colors.HexColor("#1e6b3a"), colors.HexColor("#9a5b00"), colors.HexColor("#6f6f6a")

W = A4[0] - 30 * mm                      # text width
FW = A4[0] - 36 * mm                     # reference width for figure sizes
SZ = 9.0
P = ParagraphStyle("p", fontName="Serif", fontSize=SZ, leading=SZ * 1.25, alignment=TA_JUSTIFY,
                   spaceAfter=4)
BUL = ParagraphStyle("b", parent=P, leftIndent=11, bulletIndent=2, spaceAfter=2.2, alignment=TA_LEFT)
H1 = ParagraphStyle("h1", fontName="Serif-B", fontSize=12.6, leading=15, textColor=INK,
                    spaceBefore=7, spaceAfter=1, keepWithNext=1)
H2 = ParagraphStyle("h2", fontName="Serif-B", fontSize=10.6, leading=13, textColor=INK,
                    spaceBefore=5, spaceAfter=2.5)
TITLE = ParagraphStyle("t", fontName="Serif-B", fontSize=18, leading=22, alignment=TA_CENTER,
                       textColor=INK, spaceAfter=4)
SUB = ParagraphStyle("s", fontName="Serif", fontSize=10.8, leading=13.5, alignment=TA_CENTER,
                     textColor=colors.HexColor("#333333"), spaceAfter=2)
CAP = ParagraphStyle("cap", fontName="Serif", fontSize=8.5, leading=10.4, alignment=TA_JUSTIFY,
                     textColor=colors.HexColor("#333333"), spaceBefore=2, spaceAfter=8)
CELL = ParagraphStyle("cell", fontName="Sans", fontSize=7.9, leading=9.6, alignment=TA_LEFT)
CELLB = ParagraphStyle("cellb", parent=CELL, fontName="Sans-B", textColor=INK)
BOXP = ParagraphStyle("boxp", parent=P, fontName="Serif", fontSize=9.4, leading=12, spaceAfter=0)
BOXB = ParagraphStyle("boxb", parent=BOXP, leftIndent=11, bulletIndent=1, spaceAfter=2.6,
                      alignment=TA_LEFT)

REPO_URL = "https://github.com/MuhammadMuthar/sdn-reroute"
S = []
FIGN = [0]
TABN = [0]


def p(text, st=P):
    if st is H1:
        S.append(Paragraph(text, st))
        hr = HRFlowable(width="100%", thickness=0.7, color=INK, spaceBefore=0, spaceAfter=3)
        hr.keepWithNext = 1
        S.append(hr)
        return
    S.append(Paragraph(text, st))


def bullets(items, st=BUL):
    for it in items:
        S.append(Paragraph(it, st, bulletText="•"))


def fig(name, caption, width=None):
    width = width * FW / W if width else FW
    path = os.path.join(REPO, "figures", name)
    w, h = PILImage.open(path).size
    FIGN[0] += 1
    img = Image(path, width=width, height=width * h / w)
    S.append(KeepTogether([img, Paragraph("<b>Figure %d.</b> %s" % (FIGN[0], caption), CAP)]))
    return FIGN[0]


def table(rows, widths, caption=None, bold_rows=(), status_col=None):
    data = [[Paragraph(str(c), CELLB if i == 0 else CELL) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1)
    st = [("BACKGROUND", (0, 0), (-1, 0), HEAD),
          ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("LINEABOVE", (0, 0), (-1, 0), 1.0, INK),
          ("LINEBELOW", (0, 0), (-1, 0), 0.6, INK),
          ("LINEBELOW", (0, 1), (-1, -2), 0.3, colors.HexColor("#cfcfcf")),
          ("LINEBELOW", (0, -1), (-1, -1), 1.0, INK),
          ("TOPPADDING", (0, 0), (-1, -1), 2.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    for i in range(1, len(rows)):
        if i % 2 == 0:
            st.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f7f7f6")))
    for i in bold_rows:
        st.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#eaf4ee")))
    if status_col is not None:
        for i in range(1, len(rows)):
            v = rows[i][status_col].lower()
            c = GREEN if v.startswith("done") else AMBER if v.startswith(("partly", "stage 3")) else GREY
            st.append(("TEXTCOLOR", (status_col, i), (status_col, i), c))
            data[i][status_col] = Paragraph("<b>%s</b>" % rows[i][status_col],
                                            ParagraphStyle("sc", parent=CELL, textColor=c))
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle(st))
    if caption:
        TABN[0] += 1
        cap = Paragraph("<b>Table %d.</b> %s" % (TABN[0], caption),
                        ParagraphStyle("tc", parent=CAP, spaceBefore=4, spaceAfter=3))
        S.append(KeepTogether([cap, t]))
        S.append(Spacer(1, 6))
    else:
        S.append(t)


def box(title, items, intro=None):
    inner = [Paragraph("<font name='Serif-B' color='#111111' size='11'>%s</font>" % title, BOXP),
             Spacer(1, 3)]
    if intro:
        inner += [Paragraph(intro, BOXP), Spacer(1, 3)]
    inner += [Paragraph(it, BOXB, bulletText="•") for it in items]
    t = Table([[inner]], colWidths=[W])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SOFT),
                           ("LINEBEFORE", (0, 0), (0, -1), 2.5, CHAR),
                           ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                           ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    S.append(t)
    S.append(Spacer(1, 4))


def on_page(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(RULE); canvas.setLineWidth(0.5)
    if doc.page > 1:
        canvas.setFont("Sans", 8); canvas.setFillColor(colors.HexColor("#555555"))
        canvas.drawString(15 * mm, A4[1] - 11 * mm, "Learning the Cost of Rerouting")
        canvas.drawRightString(A4[0] - 15 * mm, A4[1] - 11 * mm, "EE-353 Stage 2 Milestone Report")
        canvas.line(15 * mm, A4[1] - 12.5 * mm, A4[0] - 15 * mm, A4[1] - 12.5 * mm)
    canvas.line(15 * mm, 13 * mm, A4[0] - 15 * mm, 13 * mm)
    canvas.setFont("Sans", 8); canvas.setFillColor(colors.HexColor("#555555"))
    canvas.drawString(15 * mm, 9 * mm, "Mutahar (540395) and Uswa Fatima (575207), BESE-16 A")
    canvas.drawRightString(A4[0] - 15 * mm, 9 * mm, "Page %d" % doc.page)
    canvas.restoreState()


# ======================================================================= title
p("Learning the Cost of Rerouting: Disruption-Aware Elephant-Flow Load Balancing in SDN", TITLE)
p("EE-353 Computer Networks &nbsp;|&nbsp; Stage 2: Milestone Report &nbsp;|&nbsp; 29 November 2026", SUB)
info = Table([[Paragraph("<b>Mutahar</b> &nbsp;CMS 540395", CELL),
               Paragraph("<b>Uswa Fatima</b> &nbsp;CMS 575207", CELL),
               Paragraph("<b>Section</b> BESE-16 A", CELL),
               Paragraph("<b>Instructor</b> Ali Hassan", CELL)]],
             colWidths=[W * 0.27, W * 0.29, W * 0.2, W * 0.24])
info.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.6, RULE), ("LINEBELOW", (0, 0), (-1, 0), 0.6, RULE),
                          ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                          ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
S.append(Spacer(1, 3)); S.append(info)
p("Code and all raw results: <link href='%s'><font color='#111111'><u>%s</u></font></link>" % (REPO_URL, REPO_URL),
  ParagraphStyle("u", parent=SUB, fontSize=9.5, spaceBefore=3, spaceAfter=8))

box("Where the project stands (summary)", [
    "<b>Built and working:</b> a Mininet test network, five controllers (two existing methods, one safety "
    "variant, two versions of ours), and 60 deliberate flow moves, each with a matching no-move run.",
    "<b>Baseline result:</b> moving big flows off busy links (Hedera-style) beats ECMP by "
    "<b>+2.59 Mbit/s per big flow</b> (5.94 to 8.54 Mbit/s, about 44 % more). The slowest big flow "
    "goes from 4.60 to 8.33 Mbit/s.",
    "<b>Surprise:</b> on our first network one move costs almost nothing (0.01 Mbit/s, not measurable). "
    "So our cost-aware controller matches Hedera-style but does not beat it yet.",
    "<b>Pilot study (done 14 Nov):</b> we found the move that does hurt. A flow moved onto an empty "
    "path that is much longer (1 ms to 50 ms) loses <b>26 % to 77 % of the link</b> for 10 seconds. "
    "A load-only controller picks exactly such paths.",
    "<b>Next (Stage 3, 18 Dec):</b> test all controllers where moves really hurt, add path length to "
    "our cost model, run a fat-tree network, then write the paper and record the demo.",
])

# ================================================================ 1 problem
p("1. The problem, in plain words", H1)
p("In a data center there are several equal paths between two racks. The usual method, <b>ECMP</b>, "
  "picks a path for each flow by hashing its addresses and never looks at load, so two large "
  "(\"elephant\") flows can share a link while another sits empty. A smarter <b>SDN controller</b> "
  "(Hedera-style) checks load every second and moves a big flow to a less busy path.")
p("But moving a running TCP flow is not free. On the new path the packets may arrive out of order, "
  "TCP may think packets were lost and slow down, and an eager controller may move the same flow back "
  "and forth. Existing controllers ignore this cost. <b>Our idea:</b> before moving a flow, predict "
  "how much the move will cost, and move it only if the expected gain is larger.")
p("<b>Refined question (after our first measurements).</b> Measuring damage on the moved flow alone was "
  "misleading: when a flow joins a busy path, it gains and the flow already there loses about the same. "
  "So we now measure damage on the <b>whole destination path</b>: throughput lost by all its flows, "
  "compared with a matched run of the same traffic (same seed) without the move, 2, 5 and 10 s after "
  "the move, in bytes.")

# ================================================================ 2 built
p("2. What we built", H1)
n_net = fig("s2v2_network.png",
            "Test network (leaf-spine). Two leaf switches, four spine switches and eight hosts. The four "
            "paths have equal capacity but different delays (1, 1, 5 and 10 ms one way), so moving a flow "
            "between them really changes its round-trip time and reorders packets. Only Leaf 1 chooses the "
            "path, so a move is one rule change and drops no packet by itself.", width=W * 0.5)
table([["Controller", "What it does", "Role"],
       ["ECMP", "Hashes each flow onto one of the four paths. Never moves a flow.",
        "Existing method (baseline 1)"],
       ["Hedera-style", "Every 1 s, moves a big flow (above 10 % of link capacity) to the least loaded path.",
        "Existing method (baseline 2)"],
       ["Margin + cooldown", "Hedera-style, but only if the gain beats a fixed 1 Mbit/s margin and the flow was "
        "not moved in the last 5 s (Hermes idea).", "Safety variant (ablation)"],
       ["Ours: formula", "Moves a flow only if the expected gain beats the damage predicted by a hand-written "
        "formula (plus 5 s cooldown).", "Our method, simple version"],
       ["Ours: ML model", "Same rule; damage predicted by a gradient-boosted tree (scikit-learn) trained on "
        "measured moves.", "Our method, learned version"]],
      [W * 0.17, W * 0.6, W * 0.23],
      "The five controllers. All are written in Python on os-ken 4.2.2 (the maintained fork of Ryu, which no "
      "longer runs on current Python) and share one code base, so they differ only in the decision rule.")
p("<b>Traffic.</b> Each 30-second run has 4 big iperf3 flows and about 1050 short flows with realistic, "
  "heavy-tailed sizes, generated from a seed, so a seed gives exactly the same traffic for every "
  "controller. <b>Measurements.</b> Throughput of every flow, short-flow completion times, link load, the "
  "kernel's TCP counters (retransmissions, reordering, timeouts), socket statistics every 50 ms, and packet "
  "captures that prove which path each flow used. 34 unit tests cover the analysis and the decision rule. "
  "Results are 10 runs per controller, shown as mean ± 95 % confidence interval.")

# ================================================================ 3 baseline
p("3. Baseline implemented and tested: ECMP", H1)
p("We ran ECMP 10 times (seeds 1 to 10); switch counters and captures confirm that flows spread over "
  "all four paths. Its weakness is clear in "
  "Figure 2: with only four big flows the hash often puts two or three on one link. A big flow alone on "
  "its link gets 8.70 Mbit/s; sharing with one other it gets 4.42 Mbit/s, and with two others only 3.09 "
  "Mbit/s, even though another link is idle.")
fig("s2v2_ecmp.png",
    "ECMP baseline, 10 runs, 40 big flows. (a) Throughput of each big flow by how many big flows share "
    "its uplink (dots are flows, bars are means). (b) In 9 of the 10 runs at least two big flows collided.",
    width=W * 0.68)

# ================================================================ 4 results
p("4. Initial results and comparison", H1)
table([["Controller", "Big-flow throughput, mean (Mbit/s)", "Slowest big flow (Mbit/s)",
        "Short-flow time, median (ms)", "Short-flow time, 99th pct. (ms)", "Moves per minute"],
       ["ECMP (baseline)", "5.94 ± 1.04", "4.60 ± 1.09", "50.5 ± 6.7", "1157 ± 63", "0"],
       ["Hedera-style (baseline)", "8.54 ± 0.11", "8.33 ± 0.16", "63.3 ± 1.8", "1131 ± 32", "3.8 ± 1.6"],
       ["Margin + cooldown", "8.49 ± 0.11", "8.31 ± 0.16", "63.4 ± 2.4", "1113 ± 16", "4.8 ± 2.4"],
       ["Ours: formula", "8.48 ± 0.19", "8.30 ± 0.22", "63.3 ± 1.7", "1119 ± 27", "5.2 ± 2.5"],
       ["Ours: ML model", "8.35 ± 0.22", "8.16 ± 0.27", "63.0 ± 2.2", "1130 ± 17", "7.6 ± 3.3"]],
      [W * 0.22, W * 0.16, W * 0.15, W * 0.16, W * 0.16, W * 0.15],
      "All five controllers on identical traffic (seeds 1 to 10, same machine, same boot). Mean ± 95 % "
      "confidence interval over 10 runs.")
p("Because every controller saw the same traffic, we compare them <b>run by run</b> (paired by seed). "
  "Figure 3 shows each difference with its 95 % confidence interval; a filled dot means the interval "
  "does not include zero, so the difference is real.")
fig("s2v2_paired.png",
    "Paired differences (10 seeds). Left: change in big-flow throughput. Right: change in moves per "
    "minute. Filled dot: the difference is statistically clear; hollow dot: not distinguishable from zero.",
    width=W * 0.74)
bullets([
    "<b>Rerouting beats ECMP clearly:</b> +2.59 Mbit/s per big flow (95 % CI 1.62 to 3.56). Over a 30 s run "
    "this is 38.9 ± 14.5 MB more data delivered.",
    "<b>It has a price for short flows:</b> their median completion time rises by 12.8 ms (CI 5.6 to 20.0). "
    "Once the big flows are spread out, every path carries one, so no path is left empty for short flows. "
    "The 99th percentile does not change clearly.",
    "<b>Side effect of monitoring itself:</b> the per-flow counting rules send the first packets of each "
    "short flow through the switch's slow path, which raises reordering events from about 3 to about 1000 "
    "per run (confirmed with Open vSwitch's own counters). It did not slow short flows measurably.",
    "<b>Our two controllers keep the gain over ECMP</b> (+2.54 and +2.41 Mbit/s) <b>but do not beat "
    "Hedera-style</b>: the formula version is equal to it (-0.05 Mbit/s, CI -0.23 to 0.13), and the ML "
    "version moves flows more often, not less (+3.8 moves per minute, CI 1.2 to 6.4). Section 5 explains why.",
])

# ================================================================ 5 damage
p("5. How much does one move really cost?", H1)
p("<b>On the first network: almost nothing.</b> We moved flows on purpose 60 times, covering every pair "
  "of paths, empty and busy destinations, capped and uncapped flows, and flows moved twice. Each move was "
  "compared with a matched run without the move. The moves do disturb TCP: the moved flow saw reordering "
  "in 24 of 60 moves and in none of the 60 matched runs. But the throughput lost on the destination path "
  "over 10 s was -0.010 ± 0.012 Mbit/s, which is zero within measurement error, and 58 of 60 moves were "
  "within ±0.1 Mbit/s (Figure 4a). Modern Linux TCP detects reordering and quickly undoes its own "
  "unnecessary slow-down. In bytes: the Hedera-style controller's moves cost 0.03 ± 0.04 MB per run, "
  "against a benefit of 38.9 MB.")
p("This explains our first result. When there is almost no damage to predict, a model cannot beat simply "
  "guessing the average (Figure 4b). Our predictors use only what the controller already sees: flow rate, "
  "load and number of big flows on both paths, delay difference, flow age, bytes sent and earlier moves. "
  "They were trained on 90 moves (the 60 deliberate ones plus 30 made by the controllers) and tested on "
  "moves they had not seen. A decision takes 0.19 ms with the ML model and 0.002 ms with the formula.")
fig("s2v2_damage10.png",
    "(a) Throughput lost on the destination path in the 10 s after each of the 60 deliberate moves "
    "(10 Mbit/s links, paths of 1 to 10 ms). (b) Prediction error on moves the models were not trained on "
    "(10 held-out groups, mean ± 95 % CI). No model beats always guessing the average.", width=W * 0.7)
p("<b>Pilot study: where moves do hurt.</b> The proposal planned a pilot as a go/no-go check. We repeated "
  "the matched move test in 16 settings: Cubic and BBR congestion control, Linux's reordering detection "
  "(RACK) on and off, 10 and 100 Mbit/s links, and a slowest path of 10 or 50 ms. That is 64 kinds of "
  "move, 5 matched pairs each, 640 runs in total. Figures 5 and 6 show the result.")
bullets([
    "<b>Reordering alone cost nothing</b> in any of the 16 settings, at 10 or 100 Mbit/s, with Cubic or BBR.",
    "<b>One kind of move is costly:</b> onto an <b>empty path that is much longer</b> (1 ms to 50 ms). The "
    "flow's sending window was sized for the short path and is far too small for the long one, so the "
    "path carries much less than it could while TCP grows the window again. The loss over 10 s is 55 ± 9 % "
    "of the link at 100 Mbit/s with Cubic, 77 ± 10 % with BBR, and 26 ± 11 % at 10 Mbit/s with Cubic.",
    "<b>Why this matters:</b> a load-only controller like Hedera picks exactly such paths, because an empty "
    "path looks best. This is the damage our cost model should learn to predict. (Moving a flow back and "
    "forth every 0.5 s or 2 s cost less than 1 % of the link.)",
])

fig("s2v2_pilot_trace.png",
    "Pilot: what a costly move looks like. Throughput of one flow, averaged over 5 trials (shaded: lowest to "
    "highest trial). Red: the flow shares a 1 ms path with another big flow, then at t = 0 it is moved to an "
    "empty 50 ms path. Grey: the same flow placed on the 50 ms path from the start. After the move the red "
    "flow needs about 7 s (10 Mbit/s) and more than 12 s (100 Mbit/s) to reach the speed it should have.",
    width=W * 0.76)
fig("s2v2_pilot_cells.png",
    "Pilot: which moves hurt. Throughput lost on the destination path in the 10 s after a move, as % of link "
    "capacity, with Linux defaults (RACK on); mean ± 95 % CI. Only moves onto an empty, much slower path "
    "lose throughput.", width=W * 0.74)

# ================================================================ 6 improvement
p("6. Our improvement and where it stands", H1)
rule = Table([[Paragraph(
    "<font name='Serif-B' color='#111111'>Decision rule.</font> Move flow <i>f</i> from path <i>p</i> to "
    "path <i>q</i> only if<br/><br/>"
    "<font name='Serif' size='10.3'>&nbsp;&nbsp;&nbsp;&nbsp;expected gain of <i>f</i> in the next 10 s "
    "(bytes) &nbsp;&gt;&nbsp; predicted damage <i>C</i>(<i>f</i>, <i>p</i>, <i>q</i>) (bytes),<br/>"
    "&nbsp;&nbsp;&nbsp;&nbsp;and <i>f</i> was not moved in the last 5 s.</font><br/><br/>"
    "The gain comes from the load difference between the two paths and the flow's rate. <i>C</i> is "
    "predicted either by a hand-written formula with fitted coefficients or by the ML model.", BOXP)]],
    colWidths=[W])
rule.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, INK), ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                          ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                          ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
S.append(rule); S.append(Spacer(1, 6))
p("<b>Status.</b> The rule, both predictors and both controllers are implemented and tested (Section 4). "
  "On the first network they are as good as Hedera-style but not better, because that network has almost "
  "no damage to avoid. We state this plainly: <b>at 10 Mbit/s with paths of 1 to 10 ms, our improvement "
  "does not yet improve on Hedera.</b>")
p("<b>What changes for Stage 3.</b> The pilot showed where the gain can come from. (1) We run all five "
  "controllers on the network with a 1 ms and a 50 ms path, where a load-only move can lose half the link "
  "for 10 seconds. (2) We add the <b>path-length ratio</b> (new round-trip time divided by old) and the "
  "flow's current sending window as inputs to the cost model, because these explain the pilot's damage. "
  "(3) We test on a k = 4 fat-tree, training on one network and testing on another. We will report the "
  "result whichever way it comes out.")

# ================================================================ 7 status
p("7. Status against the proposal and the instructor's revisions", H1)
table([["Item from the proposal / revision", "Status", "Where, or plan"],
       ["Pilot with unequal path delays, Cubic / BBR / RACK, as a go/no-go check", "Done (14 Nov)",
        "Section 5, Figures 5-6. Result: go, but only for moves onto much longer empty paths."],
       ["Damage measured with matched runs of the same seed", "Done",
        "60 deliberate moves + 320 pilot pairs, each with a no-move twin."],
       ["Benefit and damage reported in bytes", "Done", "0.03 MB damage vs 38.9 MB benefit per run (Section 5)."],
       ["Baselines: ECMP and Hedera-style", "Done", "Sections 3 and 4, Table 2."],
       ["Hermes-style margin + cooldown baseline", "Done", "\"Margin + cooldown\" controller, Table 2."],
       ["Ablations: margin-only; formula vs learned model", "Partly",
        "Formula vs ML done (Figure 4b). Margin-only: Stage 3, 1 to 6 Dec."],
       ["Train on one topology, test on another", "Stage 3", "Needs the k = 4 fat-tree; 4 to 11 Dec."],
       ["LetFlow-style flowlet check (approximate in OVS)", "Stretch", "If the core is finished; 9 to 14 Dec."],
       ["Comparison with DQN and ACO / PSO / GA / ABC / GWO", "Stretch", "Same window; core results come first."],
       ["Raspberry Pi + Open vSwitch hardware test", "Stretch",
        "Compatibility checked on paper: Pi 4/5 with USB Ethernet can run our switch setup. Run if time allows."]],
      [W * 0.4, W * 0.13, W * 0.47],
      "Progress against every item the proposal and the instructor's revisions asked for. Core items will "
      "be completed; stretch items are attempted only after the core is done, as agreed in the proposal.",
      status_col=1)

# ================================================================ 8 plan
p("8. Plan to the final submission (18 December)", H1)
fig("s2v2_plan.png", "Timeline. The Stage 2 deadline was extended by two weeks, to 29 November. Green: done. Dark grey: core work that will be completed. Hatched: stretch goals.",
    width=W * 0.74)
p("<b>Main risk.</b> Even where moves hurt, a simple rule (for example, \"never move a flow onto a path more "
  "than twice as long\") might do as well as our model. We will add that rule as an extra baseline, so the "
  "final report shows honestly whether learning adds anything.")

# ================================================================ 9 code
p("9. Source code and how to reproduce", H1)
p("All code, raw results and figures: <link href='%s'><font color='#111111'><u>%s</u></font></link> (install and run "
  "steps in the README). Every number and figure here is produced by a script from the raw results stored there; "
  "nothing is typed in, simulated or estimated. Experiments ran on a native Ubuntu laptop. "
  "<font name='Courier' size='8.4'>python3 analysis/stage2_v2_figures.py</font> redraws every figure in this "
  "report." % (REPO_URL, REPO_URL))

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=17 * mm,
                        bottomMargin=18 * mm, title="Stage 2 Milestone Report: Learning the Cost of Rerouting",
                        author="Mutahar, Uswa Fatima")
doc.build(S, onFirstPage=on_page, onLaterPages=on_page)
print(OUT)
