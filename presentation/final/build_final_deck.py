"""Build the 7-slide CSE 595 final deck on the team's 'Final Presentation.pptx' template.
All numbers: results/verified_numbers.md, results/thinking_full.md, docs/handoff/02_RESULTS.md (checked Dec 5)."""
import copy, sys
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION

SRC, OUT = sys.argv[1], sys.argv[2]
NAVY, MAIZE, BLUE = RGBColor(0x00, 0x27, 0x4C), RGBColor(0xFF, 0xCB, 0x05), RGBColor(0x2F, 0x65, 0xA7)
INK, MUTED, LINE = RGBColor(0x1F, 0x29, 0x33), RGBColor(0x5B, 0x67, 0x70), RGBColor(0xC9, 0xD1, 0xD9)
TINT, MAIZE_T = RGBColor(0xEE, 0xF3, 0xF8), RGBColor(0xFF, 0xF5, 0xCC)
RED, RED_T, GREEN, GREEN_T = RGBColor(0xB3, 0x26, 0x1E), RGBColor(0xFB, 0xE9, 0xE7), RGBColor(0x1E, 0x7B, 0x4A), RGBColor(0xE6, 0xF4, 0xEC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

prs = Presentation(SRC)

# drop the old cover (slide 1), as asked
sld = prs.slides._sldIdLst
first = list(sld)[0]
prs.part.drop_rel(first.rId)
sld.remove(first)
S = list(prs.slides)  # 0 title, 1 intro, 2 related, 3 methods, 4 results, 5 plan, 6 thanks


def box(slide, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE, radius=None, name=None):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid(); s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line; s.line.width = Pt(0.75)
    s.shadow.inherit = False
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if name:
        s.name = name
    s.text_frame.text = ""
    return s


def text(shape_or_slide, paras, x=None, y=None, w=None, h=None, size=11, color=INK, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, margin=0.05, font="Arial", spacing=None):
    """paras: list of paragraphs; a paragraph is a str or a list of (text, {opts}) runs."""
    if x is not None:
        shp = shape_or_slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    else:
        shp = shape_or_slide
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", Inches(margin))
    first = True
    for p in paras:
        para = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        para.alignment = align
        if spacing:
            para.space_after = Pt(spacing)
        runs = p if isinstance(p, list) else [(p, {})]
        for t, o in runs:
            r = para.add_run()
            r.text = t
            f = r.font
            f.name = o.get("font", font)
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", False)
            f.color.rgb = o.get("color", color)
    return shp


def arrow(slide, x, y, w=0.28, h=0.22, color=MUTED):
    a = box(slide, x, y, w, h, fill=color, shape=MSO_SHAPE.RIGHT_ARROW)
    return a


def set_title(slide, t):
    for sh in list(slide.shapes):
        if sh.is_placeholder and sh.placeholder_format.type is not None:
            pt = str(sh.placeholder_format.type)
            if "TITLE" in pt and "SUB" not in pt:
                sh.left, sh.top, sh.width, sh.height = Inches(0.45), Inches(0.98), Inches(8.75), Inches(0.58)
                sh.text_frame.margin_left = Inches(0.02)
                sh.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
                r = sh.text_frame.paragraphs[0].runs[0]
                r.text = t; r.font.size = Pt(24)
            elif "SUBTITLE" in pt or "BODY" in pt:
                sh._element.getparent().remove(sh._element)  # empty body placeholder: not used


def notes(slide, t):
    slide.notes_slide.notes_text_frame.text = t


# ---------------------------------------------------------------- 1. title
title = S[0]
for sh in list(title.shapes):
    if sh.name == "Google Shape;88;p16":
        sh._element.getparent().remove(sh._element)
if True:
        text(title, [[("Group 10", {"bold": True, "size": 13, "color": NAVY})],
                  [("Rajdeep Mukherjee · Haebin Shin · Wonje Jeung · Nick Cui", {"size": 12, "color": INK})]],
             x=0.4, y=3.55, w=5.4, h=0.7, spacing=2)
notes(title, "Wonje (10 s). Title, team, Group 10.")

# ---------------------------------------------------------------- 2. introduction
s = S[1]; set_title(s, "Introduction: plans are not facts")
# story strip
steps = [("Partner says", "“I’ll put the cup\nin the cabinet.”", TINT, NAVY),
         ("Agent believes", "cup is in the cabinet\n(it was only a plan)", MAIZE_T, INK),
         ("Agent acts", "declares “Done”; cup is\nstill on the counter", MAIZE_T, INK),
         ("Result", "task fails\n(or the agent waits forever)", RED_T, RED)]
x0, wS, gap = 0.45, 1.94, 0.32
for i, (hd, body, fill, col) in enumerate(steps):
    b = box(s, x0 + i * (wS + gap), 1.62, wS, 0.92, fill=fill, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12)
    text(b, [[(hd, {"bold": True, "size": 10.5, "color": MUTED})], [(body, {"size": 11.5, "color": col, "bold": i == 0})]],
         margin=0.08, anchor=MSO_ANCHOR.MIDDLE)
    if i < 3:
        arrow(s, x0 + i * (wS + gap) + wS + 0.02, 1.97)
# message types
text(s, [[("A message can do six different things; only some are evidence", {"bold": True, "size": 11, "color": NAVY})]],
     x=0.45, y=2.66, w=5.4, h=0.3)
kinds = [("Report", "“I moved it”", "a claim: check it", GREEN_T, GREEN),
         ("Intention", "“I’ll move it”", "a plan, not a fact", RED_T, RED),
         ("Prediction", "“it will be there”", "a forecast", RED_T, RED),
         ("Request", "“can you move it?”", "your job now", MAIZE_T, INK),
         ("Guess", "“probably there”", "uncertain", MAIZE_T, INK),
         ("Correction", "“no, the shelf”", "replaces the old claim", TINT, NAVY)]
for i, (k, ex, eff, fill, col) in enumerate(kinds):
    cx, cy = 0.45 + (i % 3) * 1.83, 3.0 + (i // 3) * 0.92
    b = box(s, cx, cy, 1.73, 0.82, fill=fill, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.1)
    text(b, [[(k, {"bold": True, "size": 11, "color": col})], [(ex, {"size": 9.5, "color": INK, "italic": True})],
             [(eff, {"size": 9.5, "color": MUTED})]], margin=0.07, anchor=MSO_ANCHOR.MIDDLE)
# problem definition + numbers
d = box(s, 6.08, 2.72, 3.08, 1.06, fill=NAVY, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08)
text(d, [[("Problem definition", {"bold": True, "size": 10.5, "color": MAIZE})],
         [("Given a partner’s message, change beliefs about the world only on evidence, and act on that.",
           {"size": 10.5, "color": WHITE})]], margin=0.1, anchor=MSO_ANCHOR.MIDDLE)
for j, (num, lab) in enumerate([("up to 11.8%", "plan-as-fact errors even in models that label every plan correctly (29-model panel)"),
                                ("0.5–5.7%", "beliefs with no evidence behind them, plain chat history")]):
    yy = 3.88 + j * 0.66
    text(s, [[(num, {"bold": True, "size": 16, "color": RED})]], x=6.08, y=yy, w=1.5, h=0.56, anchor=MSO_ANCHOR.MIDDLE)
    text(s, [[(lab, {"size": 9, "color": INK})]], x=7.58, y=yy, w=1.6, h=0.6, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "Wonje (~45 s). Teams of AI agents coordinate by talking: robots, coding agents, assistants. A message can be a "
         "report, a plan, a prediction, a request, a guess or a correction, and only some of these are evidence that the "
         "world changed. The failure: the agent hears 'I'll put the cup in the cabinet', believes the cup is there, says "
         "Done, and the task fails. Problem definition: update beliefs about the world only on evidence, and act on it. "
         "Key point: even models that label every plan correctly still act on plans as if done, up to 11.8% of the time.")

# ---------------------------------------------------------------- 3. related work
s = S[2]; set_title(s, "Relation to previous work")
rows = [("Embodied teamwork", "PARTNR, LLawCo (PARTNR-Dialog), CoELA, CoBel-World, EVU",
         "Improve coordination end to end", "None isolates how the TYPE of a message should change the world model"),
        ("Theory of mind", "FANToM, SimToM, SOTOPIA",
         "Beliefs about other MINDS", "We test beliefs about the PHYSICAL WORLD, and whether they drive actions"),
        ("Speech-act theory", "Austin; Searle; Cohen & Perrault; Eva",
         "Meaning of informs, requests, commitments", "Not new semantics: a controlled test of whether LLM agents NEED them")]
hdr_y = 1.62
for j, (h, xx, ww) in enumerate([("Area", 0.45, 1.6), ("Prior work", 2.1, 2.45), ("What it studies", 4.6, 1.9),
                                  ("Our difference", 6.55, 2.62)]):
    text(s, [[(h, {"bold": True, "size": 10, "color": MUTED})]], x=xx, y=hdr_y, w=ww, h=0.28)
for i, (area, refs, what, ours) in enumerate(rows):
    yy = 1.95 + i * 0.86
    box(s, 0.45, yy, 8.72, 0.78, fill=TINT if i % 2 == 0 else WHITE, line=None)
    text(s, [[(area, {"bold": True, "size": 12, "color": NAVY})]], x=0.5, y=yy, w=1.55, h=0.78, anchor=MSO_ANCHOR.MIDDLE)
    text(s, [[(refs, {"size": 10, "color": INK})]], x=2.1, y=yy, w=2.45, h=0.78, anchor=MSO_ANCHOR.MIDDLE)
    text(s, [[(what, {"size": 10, "color": INK})]], x=4.6, y=yy, w=1.9, h=0.78, anchor=MSO_ANCHOR.MIDDLE)
    b = box(s, 6.55, yy + 0.07, 2.56, 0.64, fill=MAIZE_T, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12)
    text(b, [[(ours, {"size": 10, "color": INK, "bold": True})]], margin=0.07, anchor=MSO_ANCHOR.MIDDLE)
k = box(s, 0.45, 4.62, 8.72, 0.5, fill=NAVY, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.15)
text(k, [[("Key difference: ", {"bold": True, "color": MAIZE, "size": 11.5}),
          ("message type, whether the action happened, and what the agent sees later are varied independently, "
           "and we measure both beliefs and actions", {"color": WHITE, "size": 11})]], margin=0.1, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "Wonje (~35 s, under a minute). Embodied teamwork work like PARTNR and LLawCo improves coordination end to end, "
         "but nobody isolates how the type of a message should change what the agent believes. Theory-of-mind work tests "
         "beliefs about other minds; we test beliefs about the physical world and whether they drive actions. Speech-act "
         "semantics are old; our contribution is a controlled test of whether current LLM agents need them, and what "
         "actually fixes the behaviour.")

# ---------------------------------------------------------------- 4. methods
s = S[3]; set_title(s, "Methods: a belief layer in front of the planner")
pipe = [("Partner message", "“I’ll put the cup\nin the cabinet.”", TINT, NAVY),
        ("① Label (LLM)", "type: intention\nobject: cup · place: cabinet", MAIZE_T, INK),
        ("② Fixed rules (code)", "plan goes to a partner list;\nthe cup does NOT move", MAIZE_T, INK),
        ("③ Summary+advice", "shown at every step,\nnext to the full history", MAIZE_T, INK),
        ("Planner (same LLM)", "acts: goto, open, pick,\nplace, say, done", TINT, NAVY)]
wP, gP = 1.62, 0.155
for i, (hd, body, fill, col) in enumerate(pipe):
    b = box(s, 0.45 + i * (wP + gP), 1.62, wP, 0.86, fill=fill, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12)
    text(b, [[(hd, {"bold": True, "size": 9.5, "color": col})], [(body, {"size": 9, "color": INK})]], margin=0.06,
         anchor=MSO_ANCHOR.MIDDLE)
    if i < 4:
        arrow(s, 0.45 + i * (wP + gP) + wP + 0.01, 1.95, w=0.135, h=0.2)
# rules table
text(s, [[("② Update rules", {"bold": True, "size": 10.5, "color": NAVY})]], x=0.45, y=2.6, w=3.6, h=0.26)
rules = [("Report", "“reported, not seen by you”"), ("Intention / prediction", "partner plan list; world unchanged"),
         ("Request", "“asked of you” list"), ("Guess", "uncertain, only if nothing better"),
         ("Correction", "cancels the speaker’s earlier claim"), ("Own observation", "overrides all; closes plans")]
tb = s.shapes.add_table(len(rules), 2, Inches(0.45), Inches(2.88), Inches(3.75), Inches(1.68)).table
tb.columns[0].width, tb.columns[1].width = Inches(1.45), Inches(2.3)
for r, (a, b_) in enumerate(rules):
    for c, val in enumerate((a, b_)):
        cell = tb.cell(r, c)
        cell.fill.solid(); cell.fill.fore_color.rgb = TINT if r % 2 == 0 else WHITE
        cell.margin_left = cell.margin_right = Inches(0.05); cell.margin_top = cell.margin_bottom = Inches(0.02)
        tf = cell.text_frame; tf.text = ""
        run = tf.paragraphs[0].add_run(); run.text = val
        run.font.size = Pt(9); run.font.name = "Arial"; run.font.bold = c == 0 or r == 5
        run.font.color.rgb = (GREEN if r == 5 else NAVY) if c == 0 else INK
tbl = s.shapes[-1]._element.graphic.graphicData.tbl
tbl.tblPr.set("firstRow", "0"); tbl.tblPr.set("bandRow", "0")
# what the planner sees
text(s, [[("③ What the planner sees", {"bold": True, "size": 10.5, "color": NAVY})]], x=4.42, y=2.6, w=4.7, h=0.26)
pv = box(s, 4.42, 2.88, 4.75, 1.36, fill=RGBColor(0xF7, 0xF8, 0xFA), line=LINE)
mono = {"font": "Courier New", "size": 8.5, "color": INK}
text(pv, [[("Object locations:", dict(mono, bold=True))],
          [("- cup: on the counter, OBSERVED by you (step 3)", mono)],
          [("Partner plans (these are plans, NOT facts):", dict(mono, bold=True))],
          [("- Agent A intends the cup -> cabinet (step 4)", mono)],
          [("Advice: do not wait idly for a plan; if it is still pending when your work is done, "
            "ask or do it yourself. Check what you have not seen before Done.", dict(mono, color=RED))]],
     margin=0.07, anchor=MSO_ANCHOR.MIDDLE)
# test bed numbers
stats = [("1,540", "test episodes\n(2,200 variants)"), ("10", "comparison\nmethods"), ("29", "model setups,\n8 families"),
         ("2", "robot benchmarks\n(PARTNR-Dialog, EnactToM)")]
for i, (n, l) in enumerate(stats):
    xx = 4.42 + i * 1.19
    text(s, [[(n, {"bold": True, "size": 15, "color": NAVY})], [(l, {"size": 7.5, "color": MUTED})]],
         x=xx, y=4.3, w=1.15, h=0.82, margin=0.03)
text(s, [[("Test bed: household simulator; message type × did it happen × what the agent sees later, varied "
           "independently; belief questions + 12-step task runs; key control: same advice, no labels",
           {"size": 8.5, "color": MUTED, "italic": True})]], x=0.45, y=4.62, w=3.85, h=0.55)
notes(s, "Rajdeep (~75 s). Our method is a layer between the conversation and the planner. Step 1: a language model labels "
         "each partner message: its type, object and place. Step 2: fixed rules, plain code, update a memory: a report is "
         "stored as reported but not seen, a plan goes on a partner list and never moves the object, the agent's own "
         "observation overrides everything. Step 3: every step the planner sees a short summary plus advice: plans are "
         "not facts, do not wait idly, check what you have not seen before Done. Test bed: a household simulator where "
         "message type, whether the action happened, and what the agent sees later vary independently: 1,540 test "
         "episodes, 10 comparison methods including the same advice without labels, 29 model setups, and two robot "
         "benchmarks.")

# ---------------------------------------------------------------- 5. results
s = S[4]; set_title(s, "Results: advice drives success, labels fix beliefs")
cats = ["Speech-act prompt", "EVU prompt", "Memory only", "Memory + advice", "Full method (ours)"]
# success minus plain history, points (verified_numbers.md rollouts; thinking_full.md)
off = {"Qwen3.5-9B": (4.7, 13.5, 1.0, 10.2, 9.1), "Gemma-4-12B": (3.7, 3.5, -2.0, 3.2, 4.8)}
on = {"Qwen3.5-9B": (1.7, 0.5, -0.3, 6.0, 6.8), "Gemma-4-12B": (4.2, 0.6, 0.0, 8.0, 8.7)}


def gain_chart(slide, x, y, w, h, data, ttl):
    cd = CategoryChartData()
    cd.categories = list(reversed(cats))
    for name, vals in data.items():
        cd.add_series(name, list(reversed(vals)))
    gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    ch = gf.chart
    ch.has_title = False
    t1, t2 = ttl.split("\n")
    text(slide, [[(t1, {"bold": True, "size": 10, "color": NAVY})], [(t2, {"size": 8.5, "color": MUTED})]],
         x=x + 0.05, y=y - 0.02, w=w - 0.1, h=0.45)
    gf.top = Inches(y + 0.42); gf.height = Inches(h - 0.42)
    ch.has_legend = False
    plot = ch.plots[0]
    plot.gap_width = 55; plot.overlap = -5
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = '+0.0;-0.0;0.0'; dl.number_format_is_linked = False
    dl.font.size = Pt(8); dl.font.color.rgb = INK; dl.font.name = "Arial"
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    for ser, col in zip(plot.series, (NAVY, MAIZE)):
        ser.format.fill.solid(); ser.format.fill.fore_color.rgb = col
        ser.invert_if_negative = False
    ca, va = ch.category_axis, ch.value_axis
    ca.tick_labels.font.size = Pt(8.5); ca.tick_labels.font.color.rgb = INK; ca.tick_labels.font.name = "Arial"
    ca.format.line.color.rgb = LINE; ca.has_major_gridlines = False
    from pptx.enum.chart import XL_TICK_LABEL_POSITION
    ca.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    va.minimum_scale, va.maximum_scale, va.major_unit = -6, 18, 6
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = RGBColor(0xE5, 0xE9, 0xED)
    va.tick_labels.font.size = Pt(7.5); va.tick_labels.font.color.rgb = MUTED
    va.format.line.fill.background()
    return gf


gain_chart(s, 0.4, 1.58, 3.1, 2.62, off, "Thinking OFF: gain over plain history (pts)\nplain = 73.4 Qwen, 88.4 Gemma")
gain_chart(s, 3.45, 1.58, 3.1, 2.62, on, "Thinking ON: gain over plain history (pts)\nplain = 92.7 Qwen, 91.1 Gemma")
# shared legend
for i, (nm, col) in enumerate((("Qwen3.5-9B", NAVY), ("Gemma-4-12B", MAIZE))):
    box(s, 1.55 + i * 1.6, 4.27, 0.16, 0.16, fill=col)
    text(s, [[(nm, {"size": 9, "color": INK})]], x=1.75 + i * 1.6, y=4.2, w=1.3, h=0.3)
text(s, [[("Thinking ON: full method = 99.5% (Qwen), 99.8% (Gemma), best of all 8 methods; labels add +0.8 / +0.7 over "
           "the same advice. 1,540 test episodes × 2 runs; 95% bootstrap CIs.", {"size": 8.5, "color": MUTED, "italic": True})]],
     x=0.45, y=4.5, w=6.05, h=0.62)
# stat tiles
tiles = [("≤0.1%", "beliefs without evidence (plain history: 0.5–5.7%)", GREEN, GREEN_T),
         ("15.1→0.1%", "plan-as-fact on blunt plans, Qwen", GREEN, GREEN_T),
         ("+4 to +10.5", "belief accuracy: labels vs. same advice without labels", GREEN, GREEN_T),
         ("86.9 vs 82.5", "EVU prompt beats us on Qwen, thinking off", RED, RED_T),
         ("−7.0 pts", "robots (PARTNR-Dialog), fuller method vs plain [−12.5, −1.5]", RED, RED_T)]
for i, (n, l, col, fill) in enumerate(tiles):
    yy = 1.62 + i * 0.7
    b = box(s, 6.68, yy, 2.5, 0.63, fill=fill, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.1)
    text(s, [[(n, {"bold": True, "size": 13, "color": col})]], x=6.72, y=yy, w=1.12, h=0.63, anchor=MSO_ANCHOR.MIDDLE,
         margin=0.04)
    text(s, [[(l, {"size": 8, "color": INK})]], x=7.82, y=yy, w=1.34, h=0.63, anchor=MSO_ANCHOR.MIDDLE, margin=0.03)
notes(s, "Nick (~80 s). Bars are task success minus plain history, so zero means no help. Thinking off, left: memory alone "
         "barely helps; adding our advice gives the big jump, about +10 on Qwen; the full method with labels ties that on "
         "Qwen and is best on Gemma. The EVU prompt is strongest on Qwen without thinking: a loss we report. Thinking on, "
         "right: our full method is best of all eight methods on both models, 99.5 and 99.8 percent. Where the labels "
         "clearly help is beliefs: almost no belief without evidence, at most 0.1 percent, and 4 to 10 points better "
         "belief accuracy than the same advice without labels. On the robots, the fuller method lost 7 points against "
         "plain history: our main open problem. Take-away: knowing a plan is a plan is not enough; the agent needs to be "
         "told what to do about it.")

# ---------------------------------------------------------------- 6. plan
s = S[5]; set_title(s, "Plan to finish the project")
q = box(s, 0.45, 1.6, 8.72, 0.55, fill=NAVY, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.15)
text(q, [[("Open question: ", {"bold": True, "color": MAIZE, "size": 12}),
          ("on robots, is the problem what the agent believes, or how it acts on it?", {"color": WHITE, "size": 12})]],
     margin=0.1, anchor=MSO_ANCHOR.MIDDLE)
plan = [("1", "Robot pilots (running now)", "Oracle ladder: plain → our method → our method with TRUE state → "
         "true state only. Qwen + Gemma, 30 dev episodes × 2 runs; thinking on vs off"),
        ("2", "Clean advice test", "Plain history + our advice only; then split the advice into “what it means” "
         "vs “what to do”"),
        ("3", "Human check", "Two people label 296 real robot messages, blind to model labels; blind check of 100 "
         "failure labels"),
        ("4", "Final checks", "A teammate re-checks every reported number; answer reviewers’ questions in the report")]
wC, gC = 2.06, 0.15
for i, (n, hd, body) in enumerate(plan):
    xx = 0.45 + i * (wC + gC)
    c = box(s, xx + 0.02, 2.36, 0.46, 0.46, fill=MAIZE, shape=MSO_SHAPE.OVAL)
    text(c, [[(n, {"bold": True, "size": 14, "color": NAVY})]], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margin=0)
    if i < 3:
        ln = s.shapes.add_connector(1, Inches(xx + 0.52), Inches(2.59), Inches(xx + wC + gC), Inches(2.59))
        ln.line.color.rgb = LINE; ln.line.width = Pt(1.5)
    card = box(s, xx, 2.95, wC, 1.85, fill=TINT, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06)
    text(card, [[(hd, {"bold": True, "size": 11, "color": NAVY})], [(body, {"size": 9.5, "color": INK})]], margin=0.1,
         spacing=4)
notes(s, "Haebin (~40 s). Our open question is why the layer helps in the simulator but not yet on robots: is the problem "
         "what the robot believes, or how it acts? Robot pilots are running now: we give the robots the true object "
         "locations and compare. Second, a clean test of the advice alone. Third, two people label 296 real robot "
         "messages blind, plus 100 failure labels. Last, a teammate re-checks every number before the report.")

# ---------------------------------------------------------------- 7. thank you
s = S[6]
text(s, [[("Questions: please use the review form; we answer them in our report.", {"size": 11, "color": MUTED})],
         [("AI use: an AI assistant (Claude Code), directed by us, wrote most code and drafts; GPT reviewed research steps. "
           "All numbers re-checked against our verified results.", {"size": 9, "color": MUTED})]],
     x=1.2, y=3.3, w=6.75, h=0.9, align=PP_ALIGN.CENTER)
notes(s, "Haebin (5 s). Thank you.")

prs.save(OUT)
print("saved", OUT)
