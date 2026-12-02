// CSE 595 presentation (Dec 7, 15 min): node make_deck.js  ->  DontTurnPlansIntoFacts_CSE595.pptx
// Run with NODE_PATH pointing at a node_modules that has pptxgenjs, react, react-dom, react-icons, sharp.
// Every number is taken from paper/generated/*.tex (see comments); PARTNR decision-time numbers are dev-split.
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
  txt(s, "We measure each step on its own, then ask which errors actually cause task failures.",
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

  // ================================================================ 6. dissociation
  pres.addSection({ title: "Results" });
  s = content("Models recognize the plan, then treat it as done anyway", "Results");
  stat(s, 0.6, 1.6, 5.4, "87.5%", "of plan-as-fact errors happen on messages the same model classified correctly " +
    "(95% CI 83–93%; 757 errors, 37 model runs)", C.accent3);                    // dissociation_macros DisRawShare
  txt(s, "With a prompt that explains the act types, 69% of the remaining errors are still of this kind.",
    { x: 0.6, y: 3.6, w: 5.4, h: 0.9, fontSize: 16 });                           // DisPromptShare
  txt(s, "The error grows with coordination load: Qwen3.5-9B goes from 0.2% to 7.3% with perfect recognition in both.",
    { x: 0.6, y: 4.55, w: 5.4, h: 0.9, fontSize: 16 });
  s.addChart(pres.ChartType.bar, [{ name: "Plan-as-fact rate (%)",
    labels: ["Qwen3.5-4B", "Gemma-4-12B", "Qwen3.5-9B", "Qwen3.5-122B", "Gemma-4-31B", "Qwen3.5-27B"],
    values: [0.5, 1.2, 6.0, 9.0, 10.5, 11.8] }], axis({                          // tab_dissociation (panel, raw)
    x: 6.5, y: 1.45, w: 6.2, h: 5.2, barDir: "bar", chartColors: [H.accent3], showValue: true,
    dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", valAxisMinVal: 0, valAxisMaxVal: 14,
    showTitle: true, title: "Plan-as-fact rate, raw history (all six recognize 100% of plans)", showLegend: false,
    catAxisOrientation: "maxMin" }));
  s.addNotes("For each model we join its own parse of the message with its belief answers on the same item. Most " +
    "errors are not comprehension failures. And larger models are not safer: the 27B and 31B models make more of " +
    "these errors than the 4B model. Reasoning mode removes them for both models we tested.");

  // ================================================================ 7. panel
  s = content("Typed beliefs fix belief updating, across 29 models", "Results");
  s.addChart(pres.ChartType.bar, [
    { name: "Raw history", labels: ["Belief error (family gold)", "Plan-as-fact errors"], values: [24.5, 5.2] },
    { name: "Typed layer", labels: ["Belief error (family gold)", "Plan-as-fact errors"], values: [13.8, 1.7] },
  ], axis({ x: 0.6, y: 1.45, w: 6.6, h: 5.2, barDir: "col", barGrouping: "clustered", chartColors: [H.accent5, H.accent2],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", valAxisMinVal: 0, valAxisMaxVal: 30,
    showLegend: true, legendPos: "b", legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: H.dk1,
    showTitle: true, title: "Mean over 29 configurations, 8 families, 0.8B–122B (%)" }));   // panel_macros
  stat(s, 7.8, 1.6, 4.9, "28 / 29", "configurations where the typed layer has the lowest belief error");
  stat(s, 7.8, 3.35, 4.9, "29 / 29", "configurations where removing act types makes beliefs worse", C.accent3);
  txt(s, "Same memory structure and extra parser call without act labels does not help: the gain comes from " +
    "speech-act typing.", { x: 7.8, y: 5.15, w: 4.9, h: 1.2, fontSize: 15, color: C.accent6 });
  s.addNotes("Panel of 29 model configurations including quantized and reasoning models. Family gold is the " +
    "rubric-free gold. The gain also holds on LLM-paraphrased messages: family-gold accuracy 75.7 to 89.1 for Qwen.");

  // ================================================================ 8. rollouts
  s = content("…and change what the agent does", "Results");
  s.addChart(pres.ChartType.bar, [
    { name: "Raw history", labels: ["Qwen3.5-9B", "Gemma-4-12B", "Qwen3.5-9B, thinking on"], values: [73.4, 88.4, 90.0] },
    { name: "Typed layer", labels: ["Qwen3.5-9B", "Gemma-4-12B", "Qwen3.5-9B, thinking on"], values: [82.5, 93.2, 99.7] },
  ], axis({ x: 0.6, y: 1.45, w: 7.4, h: 5.2, barDir: "col", barGrouping: "clustered", chartColors: [H.accent5, H.accent2],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", valAxisMinVal: 50, valAxisMaxVal: 105,
    showLegend: true, legendPos: "b", legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: H.dk1,
    showTitle: true, title: "Closed-loop task success, 1,540 test episodes per condition (%)" }));  // macros, thinking_macros
  stat(s, 8.6, 1.6, 4.1, "23.8% → 12.2%", "premature “done” declarations (Qwen3.5-9B)", C.accent2, 34);
  txt(s, [
    { text: "Reasoning and explicit beliefs are complementary.", options: { bold: true, breakLine: true, color: C.text2 } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "Not everything favors us: the EVU prompt is the strongest Qwen baseline (86.9%), and the layer " +
      "costs about 2× the prompt tokens.", options: {} },
  ], { x: 8.6, y: 3.55, w: 4.1, h: 2.8, fontSize: 15 });
  s.addNotes("Separate, unprobed rollouts: B acts for up to 12 steps while the scripted partner follows its schedule. " +
    "Paired gains: plus 9.1 points for Qwen, plus 4.9 for Gemma. We report the counterevidence too.");

  // ================================================================ 9. counterfactual rescue
  s = content("Which belief errors matter? Replay the same episode", "Results");
  s.addChart(pres.ChartType.bar, [
    { name: "Qwen3.5-9B", labels: ["Re-run (noise)", "Force a look first", "Show true state", "Correct the belief"],
      values: [6.3, 22.7, 48.0, 56.8] },
    { name: "Gemma-4-12B", labels: ["Re-run (noise)", "Force a look first", "Show true state", "Correct the belief"],
      values: [5.6, 40.8, 84.9, 78.8] },
  ], axis({ x: 0.6, y: 1.45, w: 7.6, h: 5.2, barDir: "bar", barGrouping: "clustered", chartColors: [H.dk2, H.accent2],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", valAxisMinVal: 0, valAxisMaxVal: 100,
    showLegend: true, legendPos: "b", legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: H.dk1,
    catAxisOrientation: "maxMin", showTitle: true,
    title: "Share of failed episodes that succeed when only one thing changes (%)" }));   // rescue_macros
  txt(s, [
    { text: "Same prefix, same partner script: only B's belief, state access or first action changes.",
      options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "Correcting the belief is causal, far above the 6% noise floor.", options: { bold: true, breakLine: true, color: C.text2 } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "70% of Gemma's belief errors never changed the outcome.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "Failures with correct probed beliefs are still rescued: the belief a model reports is not the one it acts on.", options: {} },
  ], { x: 8.7, y: 1.6, w: 4.0, h: 4.9, fontSize: 15 });
  s.addNotes("The simulator is deterministic and the partner is scripted, so we can replay a failed episode exactly " +
    "and change one thing. vLLM decoding is not batch-invariant, so we measure the noise floor by re-running raw " +
    "history with a fresh cache: about 6%. Our deployable parser rescues as much as gold labels.");

  // ================================================================ 10. PARTNR taxonomy
  pres.addSection({ title: "Embodied" });
  s = content("In embodied collaboration, these failures are common", "Embodied");
  iconDot(s, 0.6, 1.6, ic.robot, H.dk2, "partnr");
  txt(s, "PARTNR-Dialog (Habitat household tasks, two LLM planners that negotiate who does what). We restored its " +
    "missing message channel and ran 8 open planners × 150 test episodes.", { x: 1.55, y: 1.6, w: 4.6, h: 1.6, fontSize: 15 });
  stat(s, 0.6, 3.5, 5.5, "42%", "of raw-history failures are speech-act failures (124 of 295)", C.accent1);  // taxonomy_macros
  txt(s, "Agents talk only to divide the work at the start; the error surfaces thousands of steps later, when " +
    "an agent decides to stop or keep waiting.", { x: 0.6, y: 5.3, w: 5.5, h: 1.2, fontSize: 15, color: C.accent6 });
  s.addChart(pres.ChartType.bar, [{ name: "Raw-history failures",
    labels: ["Done because partner said they would", "Waited on partner's plan until budget ran out",
      "Own false “done”", "Budget out while searching", "Repeated failing action"],
    values: [86, 38, 88, 65, 10] }], axis({ x: 6.6, y: 1.45, w: 6.1, h: 5.2, barDir: "bar",
    chartColors: [H.accent1, H.accent1, H.accent5, H.accent5, H.accent5], showValue: true, dataLabelPosition: "outEnd",
    valAxisMinVal: 0, valAxisMaxVal: 100, showLegend: false, catAxisOrientation: "maxMin", catAxisLabelFontSize: 11,
    showTitle: true, title: "Failure modes over 8 planners (rule-based taxonomy of both agents' traces)" }));
  s.addNotes("Amber bars are the two speech-act failure modes: plan as fact, and plan as guarantee. Labels come from " +
    "rules over the traces; a stratified sample of 100 is being checked by hand.");

  // ================================================================ 11. transfer result
  s = content("But better beliefs do not transfer to better outcomes", "Embodied");
  s.addChart(pres.ChartType.bar, [{ name: "Change in success vs. raw history (pp)",
    labels: ["Typing at message time (test, 8 planners)", "Check using the TRUE state (test, 4 planners)",
      "Re-running raw history (test, reference)", "Grounded check at decision time (dev)",
      "Check without message annotation (dev)", "Generic reminder (dev)"],
    values: [-2.9, -0.7, -0.5, -2.0, -3.7, -13] }], axis({ x: 0.6, y: 1.45, w: 7.6, h: 5.2, barDir: "bar",
    chartColors: [H.accent3], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0",
    valAxisMinVal: -16, valAxisMaxVal: 4, catAxisLabelPos: "low", showLegend: false, catAxisOrientation: "maxMin", catAxisLabelFontSize: 11,
    showTitle: true, title: "Pooled paired effect on task success (percentage points)" }));  // pd_ladder_macros + dev rounds
  txt(s, [
    { text: "Even with the true state at the moment of decision, success does not improve: −0.7 pp " +
      "[−4.3, +3.0] on 600 paired test episodes.", options: { bold: true, breakLine: true, color: C.text2 } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "Told that a partner's part is unfinished, agents rarely manage to finish it themselves: early stops " +
      "turn into running out of budget.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "Re-running the same condition moves a planner by up to 8 points, so we compare pooled, paired effects.",
      options: { color: C.accent6 } },
  ], { x: 8.7, y: 1.6, w: 4.0, h: 4.9, fontSize: 15 });
  s.addNotes("Message-time typing: pooled minus 2.9 points over 8 planners on the test split, CI minus 5.4 to minus 0.5. " +
    "Decision-time variants were developed on separate dev episodes. The oracle check uses the simulator's true state; " +
    "on 600 paired test episodes over four planners it changes success by -0.7 points, CI -4.3 to +3.0, so any real " +
    "benefit is below about three points. Re-running raw history: -0.5 points pooled, but up to 8 points for a single planner.");

  // ================================================================ 12. what we learned
  pres.addSection({ title: "Conclusion" });
  s = content("What we learned", "Conclusion");
  const learned = [
    ["Recognize", "Models know what a plan is. Failures are not comprehension: 87.5% happen on correctly typed messages.", ic.talk, H.accent2],
    ["Update", "Explicit typed beliefs fix belief updating across 29 models, and the correction is causal in controlled episodes.", ic.brain, H.dk2],
    ["Recover", "In embodied tasks, the right belief is not enough: agents also need to renegotiate or take over unfinished work.", ic.redo, H.accent1],
  ];
  learned.forEach(([t, d, img, col], i) => {
    const y = 1.6 + i * 1.6;
    iconDot(s, 0.6, y + 0.1, img, col, "learned " + t);
    txt(s, t, { x: 1.6, y, w: 3, h: 0.5, fontFace: "Cambria", bold: true, fontSize: 22, color: C.text2 });
    txt(s, d, { x: 1.6, y: y + 0.5, w: 11.1, h: 0.9, fontSize: 17 });
  });
  txt(s, "Limitations: symbolic environment with a scripted partner; PARTNR-Dialog channel restored by us; open-weight " +
    "models only; embodied comparisons carry large run-to-run variation.", { x: 0.6, y: 6.35, w: 12.1, h: 0.6,
    fontSize: 13, color: C.accent6 });
  s.addNotes("Language understanding, belief formation and recovery are separate capabilities; current agents need all " +
    "three. Next: couple belief tracking with recovery, and test on human-written dialogue (296 real negotiation " +
    "messages from PARTNR are being double-annotated).");

  // ================================================================ 13. closing
  s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Conclusion" });
  s.addText("Plans are not facts, and knowing that is not enough", { placeholder: "title" });
  s.addText("Thank you. Questions?", { placeholder: "body" });
  txt(s, "Code and data: github.com/rajdeeepm/Dont-Turn-Plans-Into-Facts", { x: 0.8, y: 5.4, w: 11.7, h: 0.4,
    fontSize: 16, color: C.background1 });
  txt(s, "Rajdeep Mukherjee · Haebin Shin · Wonje Jeung · Lening (Nick) Cui · Team 39", { x: 0.8, y: 5.9, w: 11.7,
    h: 0.4, fontSize: 14, color: C.accent5 });
  s.addNotes("Division of work (drafted from proposal roles; team to confirm): Rajdeep: design, planner integration, " +
    "model runs, PARTNR reconstruction and Stage 2; Haebin: rubric, variants, parser and prompting baselines, " +
    "annotation; Wonje: belief tracker, rules, EVU, ablations, annotation; Nick: simulator, metrics, PARTNR setup, " +
    "independent second Stage 1 environment.");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})().catch((e) => { console.error(e); process.exit(1); });
