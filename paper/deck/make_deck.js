// CSE 595 presentation (Dec 7, 15 min): node make_deck.js  ->  DontTurnPlansIntoFacts_CSE595.pptx
// Run with NODE_PATH pointing at a node_modules that has pptxgenjs, react, react-dom, react-icons, sharp.
// Every number is taken from paper/acl/generated/*.tex (see comments); PARTNR decision-time numbers are dev-split.
const path = require("path");
const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const { FaComments, FaBrain, FaRoute, FaFlask, FaRedo, FaRobot } = require("react-icons/fa");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");

const THEME = {
  name: "Plans Not Facts", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: { dk1: "1B2A33", lt1: "FFFFFF", dk2: "1F3A4D", lt2: "EEF3F6", accent1: "E0A63A", accent2: "2F7D8C",
    accent3: "C2453D", accent4: "3E8E5E", accent5: "8A96A3", accent6: "5B6B7A", hlink: "2F7D8C", folHlink: "5B6B7A" },
};
const H = THEME.colors; // hex, for options that only take hex (charts, shadows, gridlines)
const OUT = path.join(__dirname, "DontTurnPlansIntoFacts_CSE595.pptx");

async function icon(Comp, color, size = 256) {
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(Comp, { color: "#" + color, size: String(size) }));
  const png = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + png.toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  pres.title = "Don't Turn Plans Into Facts";
  pres.author = "Team 39, CSE 595";
  const C = pres.SchemeColor;

  // ---------------------------------------------------------------- layouts
  pres.defineSlideMaster({
    title: "TITLE_DARK", background: { color: H.dk2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.0, w: 11.7, h: 1.6, fontFace: "Cambria",
        fontSize: 48, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.75, w: 11.7, h: 1.0, fontFace: "Calibri",
        fontSize: 22, color: C.background2, valign: "top", margin: 0 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "CONTENT", background: { color: H.lt1 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.9, fontFace: "Cambria",
        fontSize: 32, bold: true, color: C.text2, valign: "middle", align: "left", margin: 0 }, text: "" } },
      { text: { text: "CSE 595 · Team 39 · Don't Turn Plans Into Facts", options: { x: 0.6, y: 7.05, w: 8, h: 0.3,
        fontFace: "Calibri", fontSize: 10, color: C.accent5, margin: 0 } } },
    ],
    slideNumber: { x: 12.2, y: 7.05, w: 0.5, h: 0.3, fontFace: "Calibri", fontSize: 10, color: H.accent5, align: "right" },
  });

  // ---------------------------------------------------------------- helpers
  const txt = (s, t, o) => s.addText(t, { isTextBox: true, fontFace: "Calibri", fontSize: 16, color: C.text1,
    margin: 0, valign: "top", ...o });
  const chip = (s, x, y, w, t, o = {}) => s.addText(t, { isTextBox: true, shape: pres.ShapeType.roundRect,
    rectRadius: 0.12, x, y, w, h: o.h || 0.6, fill: { color: C.accent1 }, color: C.text1, fontFace: "Calibri",
    fontSize: o.fontSize || 18, italic: true, align: "left", valign: "middle", margin: [4, 12, 4, 12],
    objectName: o.name || "message chip" });
  const card = (s, x, y, w, h, fill, name) => s.addShape(pres.ShapeType.roundRect, { x, y, w, h, rectRadius: 0.1,
    fill: { color: fill }, line: { color: fill }, objectName: name });
  const stat = (s, x, y, w, big, label, color = C.accent2, size = 48) => {
    txt(s, big, { x, y, w, h: 0.95, fontFace: "Cambria", fontSize: size, bold: true, color, objectName: "stat " + big });
    txt(s, label, { x, y: y + 0.95, w, h: 0.75, fontSize: 14, color: C.accent6, objectName: "stat label" });
  };
  const axis = (o) => ({ catAxisLabelColor: H.dk1, valAxisLabelColor: H.accent6, catAxisLabelFontFace: "+mn-lt",
    valAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, dataLabelFontFace: "+mn-lt",
    dataLabelFontSize: 11, dataLabelColor: H.dk1, valGridLine: { color: "DDE3E8", size: 0.5 },
    catGridLine: { style: "none" }, titleFontFace: "+mn-lt", titleFontSize: 13, titleColor: H.dk2, ...o });
  const ic = {
    talk: await icon(FaComments, H.lt1), brain: await icon(FaBrain, H.lt1), route: await icon(FaRoute, H.lt1),
    flask: await icon(FaFlask, H.lt1), redo: await icon(FaRedo, H.lt1), robot: await icon(FaRobot, H.lt1),
  };
  const iconDot = (s, x, y, img, fill, name) => {
    s.addShape(pres.ShapeType.ellipse, { x, y, w: 0.75, h: 0.75, fill: { color: fill }, line: { color: fill }, objectName: name });
    s.addImage({ data: img, x: x + 0.17, y: y + 0.17, w: 0.41, h: 0.41, objectName: name + " icon" });
  };
  const content = (title, section) => { const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
    s.addText(title, { placeholder: "title" }); return s; };

  // ================================================================ 1. title
  pres.addSection({ title: "Problem" });
  let s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Problem" });
  s.addText("Don't Turn Plans Into Facts", { placeholder: "title" });
  s.addText("Speech-act-aware belief updates for embodied collaboration", { placeholder: "body" });
  chip(s, 0.8, 1.0, 5.2, "“I'll put the cup in the cabinet.”", { name: "title chip" });
  txt(s, "Rajdeep Mukherjee · Haebin Shin · Wonje Jeung · Lening (Nick) Cui", { x: 0.8, y: 5.6, w: 11.7, h: 0.45,
    fontSize: 18, color: C.background1 });
  txt(s, "CSE 595 · Team 39 · University of Michigan · December 7, 2026", { x: 0.8, y: 6.1, w: 11.7, h: 0.4,
    fontSize: 14, color: C.accent5 });
  s.addNotes("We study a simple-sounding question: when one agent tells another 'I'll put the cup in the cabinet', " +
    "does the listener record a plan, or does it start believing the cup is already there?");

  // ================================================================ 2. problem
  s = content("A plan is not a fact", "Problem");
  chip(s, 0.6, 1.55, 5.6, "Agent A: “I'll put the cup in the cabinet.”");
  card(s, 0.6, 2.5, 2.7, 1.75, H.lt2, "world A card");
  txt(s, "World A", { x: 0.85, y: 2.65, w: 2.3, h: 0.4, fontFace: "Cambria", bold: true, fontSize: 18, color: C.text2 });
  txt(s, "A did it.\nThe cup is in the cabinet.", { x: 0.85, y: 3.1, w: 2.3, h: 1.5, fontSize: 15 });
  card(s, 3.5, 2.5, 2.7, 1.75, H.lt2, "world B card");
  txt(s, "World B", { x: 3.75, y: 2.65, w: 2.3, h: 0.4, fontFace: "Cambria", bold: true, fontSize: 18, color: C.text2 });
  txt(s, "A got delayed, or failed.\nThe cup is still on the counter.", { x: 3.75, y: 3.1, w: 2.3, h: 1.5, fontSize: 15 });
  txt(s, "Agent B hears the same words in both worlds.", { x: 0.6, y: 4.5, w: 5.6, h: 0.5, fontSize: 16, italic: true,
    color: C.accent6 });
  txt(s, [
    { text: "B should record a commitment, not a relocated cup.", options: { bold: true, breakLine: true, color: C.text2, fontSize: 20 } },
    { text: " ", options: { breakLine: true, fontSize: 8 } },
    { text: "Misreading what a message does causes:", options: { breakLine: true } },
    { text: "premature “done” declarations", options: { bullet: true, breakLine: true } },
    { text: "abandoned subtasks (“they said they'd do it”)", options: { bullet: true, breakLine: true } },
    { text: "agents waiting on plans that never happen", options: { bullet: true, breakLine: true } },
    { text: "duplicated work", options: { bullet: true } },
  ], { x: 7.0, y: 1.6, w: 5.7, h: 4.2, fontSize: 18, paraSpaceAfter: 6 });
  s.addNotes("Speech-act theory distinguishes reports, intentions, requests and predictions. An intention changes what " +
    "the partner is committed to, not where the cup is. Multi-agent benchmarks report exactly these coordination " +
    "failures, but end-to-end success cannot tell us which step failed.");

  // ================================================================ 3. three steps
  s = content("Three steps that can fail separately", "Problem");
  const steps = [
    ["Recognize", "Does the model know the message is an intention, a request, a report?", ic.talk, H.accent2, "RQ1"],
    ["Update belief", "Does it keep the world unchanged after a plan, and mark a report as reported?", ic.brain, H.dk2, "RQ2 · RQ3"],
    ["Decide", "Does it act on the right belief: verify, wait, take over?", ic.route, H.accent1, "RQ4 (embodied)"],
  ];
  steps.forEach(([t, d, img, col, rq], i) => {
    const x = 0.6 + i * 4.15;
    card(s, x, 1.6, 3.85, 3.9, H.lt2, "step card " + t);
    iconDot(s, x + 0.3, 1.9, img, col, "step " + t);
    txt(s, t, { x: x + 0.3, y: 2.85, w: 3.3, h: 0.5, fontFace: "Cambria", bold: true, fontSize: 22, color: C.text2 });
    txt(s, d, { x: x + 0.3, y: 3.45, w: 3.3, h: 1.4, fontSize: 16 });
    txt(s, rq, { x: x + 0.3, y: 4.9, w: 3.3, h: 0.4, fontSize: 13, bold: true, color: C.accent6 });
    if (i < 2) s.addShape(pres.ShapeType.rightArrow, { x: x + 3.88, y: 3.3, w: 0.24, h: 0.4,
      fill: { color: C.accent5 }, line: { color: H.accent5 }, objectName: "arrow" });
  });
  txt(s, "We measure each step on its own, then test what the method really adds.",
    { x: 0.6, y: 5.85, w: 12.1, h: 0.5, fontSize: 18, italic: true, color: C.accent6 });
  s.addNotes("Our contribution is separating these steps. RQ1: is it a recognition failure? RQ2: does an explicit " +
    "typed belief layer fix belief updating? RQ3: which belief errors cause failures? RQ4: does it transfer to an " +
    "embodied benchmark with LLM partners?");

  // ================================================================ 4. benchmark
  pres.addSection({ title: "Approach" });
  s = content("A benchmark that varies one thing at a time", "Approach");
  const factors = [
    ["Speech act of A's message", ["report", "intention", "prediction", "request", "hedged inference", "correction"]],
    ["Did the action happen?", ["before the message", "failed", "delayed", "never", "redirected"]],
    ["What B sees afterwards", ["nothing", "confirming", "contradicting"]],
  ];
  factors.forEach(([t, vals], i) => {
    const x = 0.6 + i * 2.85;
    txt(s, t, { x, y: 1.55, w: 2.65, h: 0.7, fontFace: "Cambria", bold: true, fontSize: 16, color: C.text2 });
    vals.forEach((v, j) => s.addText(v, { isTextBox: true, shape: pres.ShapeType.roundRect, rectRadius: 0.08,
      x, y: 2.35 + j * 0.52, w: 2.5, h: 0.42, fill: { color: i === 0 ? C.accent1 : C.background2 },
      color: C.text1, fontFace: "Calibri", fontSize: 14, margin: [2, 8, 2, 8], valign: "middle",
      objectName: "factor value" }));
    if (i < 2) txt(s, "×", { x: x + 2.52, y: 3.0, w: 0.33, h: 0.6, fontSize: 28, color: C.accent5, align: "center" });
  });
  txt(s, "Symbolic household, deterministic; A is a scripted partner, B the LLM agent. Messages from 4 held-out " +
    "paraphrase families, an LLM-paraphrased set, and a high-load version that doubles the history.",
    { x: 0.6, y: 5.6, w: 8.2, h: 1.0, fontSize: 14, color: C.accent6 });
  stat(s, 9.4, 1.5, 3.3, "2,200", "variants from 100 base scenarios");          // NVariantsTest + dev
  stat(s, 9.4, 3.25, 3.3, "1,540", "held-out test variants (70 scenarios)");     // macros: NVariantsTest
  stat(s, 9.4, 5.0, 3.3, "κ = 0.98", "two annotators, speech acts (blind, 50 items)", C.accent4);
  s.addNotes("Because what happened and what B observes vary independently of the speech act, misreading a message " +
    "is never confounded with a false report. Gold beliefs come from a rubric and, independently, from a rubric-free " +
    "gold: a proposition is 'yes' only if it holds in every world B cannot distinguish.");

  // ================================================================ 5. method
  s = content("Our layer: parse, type, update by rule", "Approach");
  const pipe = [
    ["Parser", "LLM, schema-constrained", "act = intention · object = cup · location = cabinet · time = future"],
    ["Typed belief store", "world beliefs ≠ partner commitments", "cup: on the counter, OBSERVED.  A intends: cup → cabinet."],
    ["Deterministic rules", "plans never move objects", "intention ⇒ partner record only; own observation overrides reports"],
    ["Summary to planner", "next to the full history", "“Partner commitments not yet done (plans, not facts): …”"],
  ];
  chip(s, 0.6, 1.5, 5.0, "“I'll put the cup in the cabinet.”", { h: 0.55, fontSize: 16 });
  pipe.forEach(([t, sub, ex], i) => {
    const y = 2.3 + i * 1.12;
    card(s, 0.6, y, 12.1, 0.95, i % 2 ? H.lt2 : "F6F8FA", "pipeline step");
    txt(s, t, { x: 0.85, y: y + 0.12, w: 3.2, h: 0.4, fontFace: "Cambria", bold: true, fontSize: 18, color: C.text2 });
    txt(s, sub, { x: 0.85, y: y + 0.52, w: 3.2, h: 0.35, fontSize: 13, color: C.accent6 });
    txt(s, ex, { x: 4.3, y: y + 0.25, w: 8.2, h: 0.5, fontFace: "Courier New", fontSize: 14 });
  });
  s.addNotes("The parser is the planner's own model, constrained to the scene's real object names. The rules are a " +
    "handful of lines: intentions, predictions and requests update partner records only; reports create 'reported' " +
    "beliefs; the agent's own observation is decisive. Baselines: raw history, speech-act prompt, tagged memory, EVU, " +
    "cooperation rules, SimToM, and an ablation with the same memory but no act types.");

  // ================================================================ 6. recognition (test split; tab_dissociation)
  pres.addSection({ title: "Results" });
  s = content("Knowing it's a plan does not always prevent the mistake", "Results");
  s.addChart(pres.ChartType.bar, [{ name: "Treats plan as done (%)",
    labels: ["Gemma-4-26B", "Granite-4.2-8B", "Gemma-4-12B (QAT)", "Qwen3.5-4B", "Phi-4", "Gemma-4-12B", "Qwen2.5-72B",
      "Qwen3.5-9B", "Qwen3.6-27B", "Qwen3.6-35B", "Qwen2.5-7B", "Qwen3.5-122B", "Gemma-4-31B", "Qwen3.5-27B"],
    values: [0, 0, 0.5, 0.5, 1.0, 1.2, 1.2, 6.0, 7.5, 7.5, 7.8, 9.0, 10.5, 11.8] }], axis({
    x: 6.3, y: 1.4, w: 6.4, h: 5.5, barDir: "bar", chartColors: [H.accent3], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0.0", valAxisMinVal: 0, valAxisMaxVal: 14, showLegend: false, catAxisOrientation: "maxMin",
    catAxisLabelFontSize: 11, showTitle: true, title: "Plans treated as done (%), models that recognize every plan" }));
  stat(s, 0.6, 1.5, 5.3, "94%", "of plan messages are recognized as plans", C.accent2);
  stat(s, 0.6, 3.1, 5.3, "3.2% vs 8.3%", "mistake rate when the plan is recognized vs not recognized", C.accent3, 36);
  txt(s, "Recognizing the plan helps, but some models that recognize every plan still make the mistake.",
    { x: 0.6, y: 4.8, w: 5.3, h: 0.8 });
  txt(s, "No simple trend with size. The worst model, Qwen3.5-0.8B (43.5%), also misses many plans, so it is not in this chart.",
    { x: 0.6, y: 5.7, w: 5.3, h: 0.9, fontSize: 14, color: C.accent6 });
  s.addNotes("Test split only. The chart shows every model in our panel that recognizes 100% of the plans. Most mistakes " +
    "fall on recognized plans simply because almost all plans are recognized, so we compare rates instead. Thinking mode " +
    "cuts Qwen's mistakes on terse wording from 15.1% to 1.9%, but does not help Gemma (1.0% to 1.2%).");

  // ================================================================ 7. what drives the gain
  s = content("Our layer works, but advice alone nearly matches it", "Results");
  s.addChart(pres.ChartType.bar, [{ name: "Plans treated as done (%)",
    labels: ["Plain history", "Memory without labels", "EVU prompt", "Speech-act prompt", "Advice, no labels", "Our layer"],
    values: [15.1, 12.7, 9.1, 3.5, 0.4, 0.1] }], axis({ x: 0.6, y: 1.4, w: 7.4, h: 5.4, barDir: "bar",
    chartColors: [H.accent2], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", valAxisMinVal: 0,
    valAxisMaxVal: 18, showLegend: false, catAxisOrientation: "maxMin", showTitle: true,
    title: "Short, blunt plans under load, Qwen3.5-9B (%)" }));                         // tab_wording
  txt(s, [
    { text: "The layer drops the mistake from 15.1% to 0.1%.", options: { bold: true, breakLine: true, color: C.text2 } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "The same advice without message labels gets 0.4%, so we cannot credit the labels alone.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "Across 29 models, scoring matters: lowest error in 28 of 29 on one scoring method, but lower error than plain " +
      "history in only 13 of 29 on our original one.", options: {} },
  ], { x: 8.5, y: 1.6, w: 4.2, h: 4.8, fontSize: 16 });
  s.addNotes("The two scoring methods differ on unverified reports. The family gold says 'unknown' is right; the original " +
    "rubric says you may believe a partner's report. Our layer answers 'unknown' by design.");

  // ================================================================ labels (test probes, original rubric; notype_guided vs ours)
  s = content("Labeling messages makes beliefs more accurate", "Results");
  s.addChart(pres.ChartType.bar, [
    { name: "Advice, no labels", labels: ["Qwen, normal", "Qwen, busy", "Gemma, normal", "Gemma, busy"], values: [90.5, 90.4, 85.3, 84.1] },
    { name: "Our layer", labels: ["Qwen, normal", "Qwen, busy", "Gemma, normal", "Gemma, busy"], values: [94.8, 94.3, 93.8, 94.5] },
  ], axis({ x: 0.6, y: 1.4, w: 7.4, h: 5.4, barDir: "col", barGrouping: "clustered", chartColors: [H.accent1, H.accent2],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", valAxisMinVal: 0, valAxisMaxVal: 100,
    showLegend: true, legendPos: "b", legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: H.dk1, showTitle: true,
    title: "Belief questions answered correctly (%), original scoring" }));
  txt(s, [
    { text: "+3.9 to +10.5 points over the same advice without labels. Reliable in all four settings.", options: { bold: true, breakLine: true, color: C.text2 } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "Our layer believes something without evidence at most 0.1% of the time. Plain history: 0.5% to 4.7%.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "The cost: it says “unknown” more. On this scoring the EVU prompt is higher in all four settings (95.7% to 99.5%), " +
      "and plain history in three.", options: {} },
  ], { x: 8.5, y: 1.6, w: 4.2, h: 4.8, fontSize: 16 });
  s.addNotes("This is the clean test of the labels: same advice, with and without them. Differences with 95% ranges: Qwen +4.3 " +
    "(3.1 to 5.5) and +3.9 (2.7 to 4.9); Gemma +8.4 (7.5 to 9.4) and +10.5 (9.3 to 11.9). On the second scoring, the gain is " +
    "+11 to +19. EVU: 97.6, 95.7, 99.5, 97.3. Plain: 95.2, 93.4, 97.5, 97.7. Busy means a history about twice as long.");

  // ================================================================ 8. task success
  s = content("Thinking off: success rises over plain history", "Results");
  s.addChart(pres.ChartType.bar, [
    { name: "Plain history", labels: ["Qwen3.5-9B", "Gemma-4-12B"], values: [73.4, 88.4] },
    { name: "Advice, no labels", labels: ["Qwen3.5-9B", "Gemma-4-12B"], values: [83.6, 91.6] },
    { name: "EVU prompt", labels: ["Qwen3.5-9B", "Gemma-4-12B"], values: [86.9, 91.9] },
    { name: "Our layer", labels: ["Qwen3.5-9B", "Gemma-4-12B"], values: [82.5, 93.2] },
  ], axis({ x: 0.6, y: 1.4, w: 7.6, h: 5.4, barDir: "col", barGrouping: "clustered",
    chartColors: [H.accent5, H.accent1, H.accent6, H.accent2], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0.0", valAxisMinVal: 0, valAxisMaxVal: 100, showLegend: true, legendPos: "b",
    legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: H.dk1, showTitle: true,
    title: "Task success (%), 1,540 test episodes per condition" }));                   // tab_rollouts
  txt(s, [
    { text: "vs plain history: +9.1 (Qwen), +4.9 (Gemma)", options: { bold: true, breakLine: true, color: C.text2 } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "vs advice without labels: −1.2 (Qwen), +1.7 (Gemma). Neither is a reliable difference.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "vs EVU prompt: −4.4 on Qwen (EVU is better), +1.4 on Gemma (not reliable).", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "The layer uses about 2× the prompt tokens.", options: { color: C.accent6 } },
  ], { x: 8.7, y: 1.6, w: 4.0, h: 4.8, fontSize: 16 });
  s.addNotes("95% ranges. Against plain history: Qwen +6.6 to +11.4, Gemma +3.2 to +6.6. Against advice: Qwen -4.0 to +1.6, " +
    "Gemma -0.1 to +3.4. Against EVU: Qwen -6.8 to -2.0, Gemma -0.3 to +2.9. With thinking on, see the next slide." +
    "");

  // ================================================================ thinking on (results/thinking_full.md)
  s = content("Thinking on: our layer beats all seven other methods", "Results");
  const lt = ["Plain history", "EVU prompt", "Speech-act prompt", "Advice, no labels", "Our layer"];
  s.addChart(pres.ChartType.bar, [
    { name: "Qwen3.5-9B", labels: lt, values: [92.7, 93.2, 94.4, 98.7, 99.5] },
    { name: "Gemma-4-12B", labels: lt, values: [91.1, 91.7, 95.3, 99.1, 99.8] },
  ], axis({ x: 0.6, y: 1.4, w: 7.8, h: 5.5, barDir: "bar", barGrouping: "clustered", chartColors: [H.dk2, H.accent2],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", valAxisMinVal: 0, valAxisMaxVal: 110,
    showLegend: true, legendPos: "b", legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: H.dk1,
    catAxisOrientation: "maxMin", showTitle: true, title: "Task success (%), 1,540 test episodes, two runs each" }));
  txt(s, [
    { text: "99.5% on Qwen and 99.8% on Gemma.", options: { bold: true, breakLine: true, color: C.text2 } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "It beats plain history by 6.9 (Qwen) and 8.7 (Gemma) points.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "Labels beat the same advice without labels by 0.8 and 0.7. Small but reliable.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "Most of the gain comes from the advice.", options: { color: C.accent3 } },
  ], { x: 8.8, y: 1.6, w: 3.9, h: 4.6, fontSize: 16 });
  s.addNotes("We wrote the plan before seeing results. 95% ranges for our layer minus advice: Qwen +0.3 to +1.3, Gemma +0.3 to " +
    "+1.1. On the 1,240 episodes not used in November: +0.8 on both. Not on the chart, Qwen / Gemma: cooperation rules 93.7 / 91.4, memory only " +
    "92.4 / 91.1, tagged memory 91.4 / 91.9. Scores are near 100%, so differences are small.");

  // ================================================================ 10. PARTNR
  pres.addSection({ title: "Embodied" });
  s = content("A simplified version did not help on 3D robots", "Embodied");
  iconDot(s, 0.6, 1.55, ic.robot, H.dk2, "partnr");
  txt(s, "PARTNR-Dialog: two language-model robots talk, then do household tasks. 8 models × 150 test episodes.",
    { x: 1.55, y: 1.55, w: 11.1, h: 0.8 });
  const m10 = ["Qwen3.5-4B", "Qwen3.5-9B", "Qwen3.5-27B", "Qwen3.6-35B", "Gemma-4-E4B", "Gemma-4-12B", "Gemma-4-31B", "Mistral-24B"];
  s.addChart(pres.ChartType.bar, [
    { name: "Plain history", labels: m10, values: [57.3, 76.0, 80.7, 78.0, 72.7, 80.0, 84.0, 74.0] },
    { name: "Simplified layer", labels: m10, values: [52.7, 69.3, 81.3, 74.0, 64.7, 80.7, 84.7, 72.0] },
  ], axis({ x: 0.6, y: 2.4, w: 12.1, h: 3.7, barDir: "col", barGrouping: "clustered", chartColors: [H.accent5, H.accent2],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0", valAxisMinVal: 0, valAxisMaxVal: 100,
    showLegend: true, legendPos: "r", legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: H.dk1, showTitle: true,
    title: "Task success (%)" }));                                                      // tab_partnr_dialog_ladder
  txt(s, "Over all 8 models: −2.9 points (95% range −5.4 to −0.5). It did not update from what robots saw, and thinking was off.",
    { x: 0.6, y: 6.25, w: 12.1, h: 0.6, bold: true, color: C.text2 });
  s.addNotes("The public release was missing its message channel, so we rebuilt it. A keyword sort of failures suggests " +
    "partner-plan problems are common, but no person has checked it yet, so we do not show numbers.");

  // ================================================================ 11. fuller method (results/robot_full.md)
  s = content("The fuller method lowered success too", "Embodied");
  s.addChart(pres.ChartType.bar, [
    { name: "Qwen3.5-9B", labels: ["Plain history", "Fuller layer", "Advice, no labels", "EVU prompt*"], values: [49.5, 36.5, 40.0, 22.5] },
    { name: "Gemma-4-12B", labels: ["Plain history", "Fuller layer", "Advice, no labels", "EVU prompt*"], values: [63.0, 62.0, 59.0, 67.0] },
  ], axis({ x: 0.6, y: 1.4, w: 7.8, h: 5.2, barDir: "bar", barGrouping: "clustered", chartColors: [H.dk2, H.accent2],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", valAxisMinVal: 0, valAxisMaxVal: 80,
    showLegend: true, legendPos: "b", legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: H.dk1,
    catAxisOrientation: "maxMin", showTitle: true, title: "Task success (%), 100 new episodes, two runs each" }));
  txt(s, [
    { text: "7.0 points below plain history (95% range −12.5 to −1.5).", options: { bold: true, breakLine: true, color: C.text2 } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "The drop is on Qwen (−13.0). Gemma shows no clear change (−1.0).", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "Advice alone does about the same (−6.8), so we see no sign the labels caused it.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "Thinking was off.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "*On Qwen, many EVU answers had no usable action, so that bar is not a fair test.", options: { fontSize: 13, color: C.accent6 } },
  ], { x: 8.8, y: 1.6, w: 3.9, h: 4.9, fontSize: 16 });
  s.addNotes("We wrote the plan and the scoring script before seeing results. 95% ranges for the layer minus plain: Qwen -21.5 to -4.5, " +
    "Gemma -8.0 to +6.0. Layer minus advice: -0.3 (-5.5 to +4.8). Unusable answers per episode on Qwen: plain 5.3, layer 3.5, " +
    "advice 6.2, EVU 17.7. Earlier we also tried checks at decision time: all four ranges included zero.");

  // ================================================================ 12. what we learned
  pres.addSection({ title: "Conclusion" });
  s = content("What we learned", "Conclusion");
  [["Recognizing helps, but is not enough", "Some models recognize every plan and still treat plans as done up to 11.8% of the time.", ic.talk, H.accent2],
   ["Labels give more accurate beliefs than advice alone", "With thinking on, our layer beat all seven other methods, and labels beat advice by a little. With thinking off, EVU won on Qwen.", ic.flask, H.dk2],
   ["A simulator win may not carry over", "Robots are different: a simplified version lost 2.9 points and a fuller one lost 7.0.", ic.redo, H.accent1],
  ].forEach(([t, d, img, col], i) => {
    const y = 1.6 + i * 1.55;
    iconDot(s, 0.6, y + 0.1, img, col, "learned " + i);
    txt(s, t, { x: 1.6, y, w: 11, h: 0.5, fontFace: "Cambria", bold: true, fontSize: 22, color: C.text2 });
    txt(s, d, { x: 1.6, y: y + 0.5, w: 11.1, h: 0.9, fontSize: 17 });
  });
  txt(s, "Limits: scripted partner in the simulator; 50 hand-labeled items; open models only; rebuilt PARTNR message channel.",
    { x: 0.6, y: 6.4, w: 12.1, h: 0.4, fontSize: 14, color: C.accent6 });
  s.addNotes("Next: separate labels from advice inside the method, and let agents renegotiate or take over unfinished work.");

  // ================================================================ 13. closing
  s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Conclusion" });
  s.addText("Knowing it is a plan is not always enough", { placeholder: "title" });
  s.addText("Thank you. Questions?", { placeholder: "body" });
  txt(s, "Code and data: github.com/rajdeeepm/Dont-Turn-Plans-Into-Facts", { x: 0.8, y: 5.4, w: 11.7, h: 0.4,
    fontSize: 16, color: C.background1 });
  txt(s, "Rajdeep Mukherjee · Haebin Shin · Wonje Jeung · Lening (Nick) Cui · Team 39", { x: 0.8, y: 5.9, w: 11.7,
    h: 0.4, fontSize: 14, color: C.accent5 });
  s.addNotes("Team: say what each person actually did, and how AI tools were used.");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})().catch((e) => { console.error(e); process.exit(1); });
