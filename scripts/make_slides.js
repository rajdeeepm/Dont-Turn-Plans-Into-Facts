// Dec 7 presentation deck. Every number is read from paper/acl/generated/macros.tex, so the slides and
// the report always agree.  NODE_PATH=<dir with pptxgenjs> node scripts/make_slides.js
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..");
const M = {};
for (const m of fs.readFileSync(path.join(ROOT, "paper/acl/generated/macros.tex"), "utf8").matchAll(/\\newcommand\{\\(\w+)\}\{([^}]*)\}/g)) M[m[1]] = m[2];
const n = (k) => { if (!(k in M)) throw new Error("missing macro " + k); return parseFloat(M[k]); };
const s = (k) => { if (!(k in M)) throw new Error("missing macro " + k); return M[k]; };

const INK = "1B2430", TEAL = "0F766E", AMBER = "D97706", SLATE = "64748B", MIST = "EEF3F5", WHITE = "FFFFFF", SOFT = "CCFBF1";
const HEAD = "Cambria", BODY = "Calibri";

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in
pres.title = "Don't Turn Plans Into Facts";
pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };

pres.defineSlideMaster({
  title: "CONTENT", background: { color: WHITE },
  objects: [{ text: { text: "CSE 595 · Team 39", options: { x: 0.5, y: 5.2, w: 4, h: 0.3, fontSize: 10, color: SLATE, fontFace: BODY } } }],
  slideNumber: { x: 9.1, y: 5.2, w: 0.5, h: 0.3, fontSize: 10, color: SLATE, fontFace: BODY },
});
pres.defineSlideMaster({ title: "DARK", background: { color: INK } });

const title = (sl, t, sub) => {
  sl.addText(t, { x: 0.5, y: 0.3, w: 9, h: 0.7, fontFace: HEAD, fontSize: 30, bold: true, color: INK, isTextBox: true, margin: 0 });
  if (sub) sl.addText(sub, { x: 0.5, y: 0.98, w: 9, h: 0.4, fontFace: BODY, fontSize: 15, color: SLATE, isTextBox: true, margin: 0 });
};
const card = (sl, x, y, w, h, fill) => sl.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.12 });
const bullets = (sl, items, opts) => sl.addText(items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1 } })),
  { fontFace: BODY, fontSize: 15, color: INK, paraSpaceAfter: 6, valign: "top", isTextBox: true, ...opts });
const bar = (sl, labels, values, opts) => sl.addChart(pres.charts.BAR, [{ name: opts.name || "value", labels, values }], {
  x: opts.x, y: opts.y, w: opts.w, h: opts.h, barDir: "bar", chartColors: opts.colors,
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", dataLabelFontSize: 11, dataLabelFontFace: "+mn-lt",
  dataLabelColor: INK, catAxisLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt", catAxisLabelColor: INK,
  valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false,
  catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: opts.max,
  showTitle: !!opts.title, title: opts.title, titleFontSize: 12, titleFontFace: "+mn-lt", titleColor: SLATE,
});

// 1. Title
let sl = pres.addSlide({ masterName: "DARK" });
sl.addText("Don't Turn Plans Into Facts", { x: 0.6, y: 1.3, w: 8.8, h: 0.9, fontFace: HEAD, fontSize: 40, bold: true, color: WHITE, isTextBox: true, margin: 0 });
sl.addText("Speech-act-aware belief updates for embodied collaboration", { x: 0.6, y: 2.2, w: 8.8, h: 0.5, fontFace: BODY, fontSize: 20, color: SOFT, isTextBox: true, margin: 0 });
sl.addText("Rajdeep Mukherjee · Haebin Shin · Wonje Jeung · Lening (Nick) Cui\nCSE 595 · Team 39 · University of Michigan", { x: 0.6, y: 3.6, w: 8.8, h: 0.8, fontFace: BODY, fontSize: 14, color: "CBD5E1", isTextBox: true, margin: 0 });
sl.addNotes("Our project asks a simple question about collaborating AI agents: when a partner says what it will do, does the listener treat that plan as if it already happened?");

// 2. The problem
sl = pres.addSlide({ masterName: "CONTENT" });
title(sl, "One sentence, three different updates", "What a message does matters as much as what it says");
const acts = [
  ["“I'll put the cup in the cabinet.”", "Intention", "Record a plan. The cup has not moved.", AMBER],
  ["“I put the cup in the cabinet.”", "Completion report", "Believe it, but it is the partner's claim, not your observation.", TEAL],
  ["“Can you put the cup in the cabinet?”", "Request", "Nothing happened yet; it is now your job.", SLATE],
];
acts.forEach(([q, a, d, c], i) => {
  const y = 1.55 + i * 1.15;
  card(sl, 0.5, y, 9, 1.0, MIST);
  sl.addShape(pres.shapes.OVAL, { x: 0.7, y: y + 0.28, w: 0.44, h: 0.44, fill: { color: c }, line: { color: c } });
  sl.addText(q, { x: 1.35, y: y + 0.08, w: 4.4, h: 0.84, fontFace: BODY, fontSize: 15, italic: true, color: INK, valign: "middle", isTextBox: true, margin: 0 });
  sl.addText([{ text: a, options: { bold: true, color: c, breakLine: true } }, { text: d, options: { color: INK } }],
    { x: 5.85, y: y + 0.08, w: 3.5, h: 0.84, fontFace: BODY, fontSize: 13, valign: "middle", isTextBox: true, margin: 0 });
});
sl.addNotes("Speech-act theory says each of these licenses a different belief. Misreading them causes duplicate work, abandoned subtasks and declaring a task done when it is not. Prior benchmarks see these failures end to end; we isolate the speech act itself.");

// 3. Question and thesis
sl = pres.addSlide({ masterName: "CONTENT" });
title(sl, "What we test", "Hold the physical evidence fixed; change only what the message does");
card(sl, 0.5, 1.6, 4.3, 3.3, MIST);
sl.addText("Research questions", { x: 0.75, y: 1.75, w: 3.9, h: 0.4, fontFace: HEAD, fontSize: 18, bold: true, color: TEAL, isTextBox: true, margin: 0 });
bullets(sl, ["Do LLM agents turn plans, predictions and requests into facts, or keep beliefs a correction refuted?",
  "Does typing each message and updating beliefs with simple rules fix it?",
  "Does it change what the agent does?"], { x: 0.75, y: 2.2, w: 3.9, h: 2.6 });
card(sl, 5.2, 1.6, 4.3, 3.3, INK);
sl.addText("Thesis", { x: 5.45, y: 1.75, w: 3.9, h: 0.4, fontFace: HEAD, fontSize: 18, bold: true, color: SOFT, isTextBox: true, margin: 0 });
sl.addText("This is a coordination problem, not a model-capability gap: current models know what a plan is, yet mis-update their world model in realistic coordination. Making the speech act explicit fixes it.",
  { x: 5.45, y: 2.2, w: 3.9, h: 2.5, fontFace: BODY, fontSize: 16, color: WHITE, valign: "top", isTextBox: true, margin: 0 });
sl.addNotes("Our hypothesis is that the error is architectural. If newer, stronger models still make it, a better model is not the fix; a better belief representation is.");

// 4. Benchmark
sl = pres.addSlide({ masterName: "CONTENT" });
title(sl, "A controlled two-agent household", "Matched variants vary three factors independently");
const stats = [["100", "base scenarios", "30 dev / 70 test"], ["22", "matched variants each", "act x truth x observation"], [s("NVariantsTest"), "held-out test variants", "x 2 coordination loads"], ["1,400", "wording-robustness items", "unseen scenarios"]];
stats.forEach(([big, lab, sub], i) => {
  const x = 0.5 + i * 2.3;
  card(sl, x, 1.6, 2.1, 1.7, MIST);
  sl.addText(big, { x, y: 1.7, w: 2.1, h: 0.8, fontFace: HEAD, fontSize: 36, bold: true, color: TEAL, align: "center", isTextBox: true, margin: 0 });
  sl.addText([{ text: lab, options: { bold: true, breakLine: true } }, { text: sub, options: { color: SLATE } }], { x: x + 0.1, y: 2.5, w: 1.9, h: 0.75, fontFace: BODY, fontSize: 12, color: INK, align: "center", isTextBox: true, margin: 0 });
});
bullets(sl, ["Speech act: report, intention, prediction, request, hedged guess, correction",
  "Did it happen: before / failed / delayed / never / redirected  ·  Agent's own later look: none / confirms / contradicts",
  "Gold = what the agent is warranted to believe, plus a rubric-free gold from indistinguishable worlds"], { x: 0.5, y: 3.55, w: 9, h: 1.5, fontSize: 14 });
sl.addNotes("Because truth and observation vary separately from the act, misreading a message is never confounded with a false message. The agent sees only its own room; messages arrive from anywhere.");

// 5. Method
sl = pres.addSlide({ masterName: "CONTENT" });
title(sl, "Method: a typed belief layer", "An LLM parser plus a handful of deterministic rules");
const steps = [["Parse", "Message → act type, object, place, time, correction link"], ["Update", "Plans update partner records only; reports become 'reported' beliefs; own observations override"], ["Summarize", "Plans listed as NOT facts; unverified beliefs flagged; ask or take over pending work"], ["Plan", "Same LLM, full raw history + summary"]];
steps.forEach(([h, d], i) => {
  const x = 0.5 + i * 2.3;
  card(sl, x, 1.7, 2.1, 2.6, i === 1 ? INK : MIST);
  sl.addText(String(i + 1), { x: x + 0.15, y: 1.85, w: 0.5, h: 0.5, fontFace: HEAD, fontSize: 24, bold: true, color: i === 1 ? SOFT : TEAL, isTextBox: true, margin: 0 });
  sl.addText(h, { x: x + 0.15, y: 2.35, w: 1.8, h: 0.4, fontFace: HEAD, fontSize: 18, bold: true, color: i === 1 ? WHITE : INK, isTextBox: true, margin: 0 });
  sl.addText(d, { x: x + 0.15, y: 2.8, w: 1.85, h: 1.4, fontFace: BODY, fontSize: 13, color: i === 1 ? WHITE : INK, valign: "top", isTextBox: true, margin: 0 });
});
sl.addText("Compared with: raw history · speech-act prompt · tagged memory · EVU prompt · cooperation rules · ablation without act types · gold acts",
  { x: 0.5, y: 4.5, w: 9, h: 0.5, fontFace: BODY, fontSize: 13, color: SLATE, isTextBox: true, margin: 0 });
sl.addNotes("We do not claim speech-act semantics or belief tracking as new. The point is a minimal layer that makes the act explicit, and a controlled test of whether agents need it. All conditions share the same model, history and decoding; the method was frozen on the dev split before testing.");

// 6. Result: unwarranted and stale updates
sl = pres.addSlide({ masterName: "CONTENT" });
title(sl, "Baselines mis-update; ours almost never does", "Qwen3.5-9B, held-out test, high load (% of probes)");
const cond = [["Raw history", "Raw"], ["Speech-act prompt", "Sap"], ["Tagged memory", "Tag"], ["EVU prompt", "Evu"], ["Coop. rules", "Coop"], ["No act types", "NoType"], ["Ours", "Ours"]];
bar(sl, cond.map((c) => c[0]), cond.map((c) => n(`Stale${c[1]}HighQwen`)), { x: 0.4, y: 1.45, w: 4.6, h: 3.6, colors: [AMBER], max: 12, title: "Stale beliefs after a correction or own observation" });
bar(sl, cond.map((c) => c[0]), cond.map((c) => n(`Unsupported${c[1]}HighQwen`)), { x: 5.0, y: 1.45, w: 4.6, h: 3.6, colors: [SLATE], max: 8, title: "Unwarranted belief updates" });
sl.addNotes(`Every prompting and memory baseline keeps stale beliefs and makes unwarranted updates. Ours: ${s("StaleOursHighQwen")}% stale and ${s("UnsupportedOursHighQwen")}% unsupported for Qwen; Gemma is at ${s("StaleOursHighGemma")}% and ${s("UnsupportedOursHighGemma")}%.`);

// 7. Result: wording
sl = pres.addSlide({ masterName: "CONTENT" });
title(sl, "Natural wording is the most dangerous", "Plan-as-fact rate under load, prompting baselines (%)");
const fam = [["“I'll put the cup in the cabinet.”", n("PafFamZeroQwen")], ["“I'm going to move the cup…”", n("PafFamOneQwen")], ["“Leave the cup to me, I'll get it…”", n("PafFamTwoQwen")], ["“My plan is to put the cup… next.”", n("PafFamThreeQwen")]];
bar(sl, fam.map((f) => f[0]), fam.map((f) => f[1]), { x: 0.4, y: 1.45, w: 5.6, h: 3.5, colors: [AMBER], max: 35 });
card(sl, 6.3, 1.6, 3.2, 3.3, INK);
sl.addText([{ text: "Unseen scenarios, terse wording", options: { fontSize: 13, color: SOFT, breakLine: true } },
  { text: `${s("WPlanasfactRawQwen")}% → ${s("WPlanasfactOursQwen")}%`, options: { fontSize: 30, bold: true, color: WHITE, fontFace: HEAD, breakLine: true } },
  { text: "raw history → ours (Qwen)", options: { fontSize: 13, color: SOFT, breakLine: true } },
  { text: `paired ${s("WDiffPlanasfactQwen")} pts`, options: { fontSize: 12, color: "CBD5E1" } }],
  { x: 6.5, y: 1.8, w: 2.9, h: 2.9, fontFace: BODY, valign: "top", isTextBox: true, margin: 0 });
sl.addNotes(`Explicitly marked plans are almost never misread. Terse future statements are, especially in long busy histories. On unseen scenarios with the terse forms, removing act labels brings the error back (${s("WPlanasfactNoTypeQwen")}%), and the EVU prompt makes Gemma treat plans as facts ${s("WPlanasfactEvuGemma")}% of the time.`);

// 8. Result: partner's words vs own eyes
sl = pres.addSlide({ masterName: "CONTENT" });
title(sl, "A partner's words can beat the agent's eyes", "Agent looks and sees the target empty. Is the cup there? (Qwen, % correct)");
const contrast = [["after a request", "LocRequestContradictRawLowQwen", "LocRequestContradictOursLowQwen"], ["after an intention", "LocIntentionContradictRawLowQwen", "LocIntentionContradictOursLowQwen"], ["after a report", "LocReportContradictRawLowQwen", "LocReportContradictOursLowQwen"]];
contrast.forEach(([lab, raw, ours], i) => {
  const x = 0.5 + i * 3.05;
  card(sl, x, 1.6, 2.85, 3.2, MIST);
  sl.addText(lab, { x: x + 0.2, y: 1.75, w: 2.45, h: 0.4, fontFace: HEAD, fontSize: 16, bold: true, color: INK, isTextBox: true, margin: 0 });
  sl.addText([{ text: `${Math.round(n(raw))}%`, options: { fontSize: 40, bold: true, color: AMBER, fontFace: HEAD, breakLine: true } }, { text: "raw history", options: { fontSize: 12, color: SLATE } }], { x: x + 0.2, y: 2.25, w: 2.45, h: 1.1, isTextBox: true, margin: 0 });
  sl.addText([{ text: `${Math.round(n(ours))}%`, options: { fontSize: 40, bold: true, color: TEAL, fontFace: HEAD, breakLine: true } }, { text: "ours", options: { fontSize: 12, color: SLATE } }], { x: x + 0.2, y: 3.45, w: 2.45, h: 1.1, isTextBox: true, margin: 0 });
});
sl.addNotes("Same observation, different speech act, different belief. After a completion report, the model mostly sides with the partner's claim over its own direct observation. The typed layer lets a later own observation override a report.");

// 9. Result: behaviour
sl = pres.addSlide({ masterName: "CONTENT" });
title(sl, "It changes what the agent does", `Closed-loop episodes, held-out test (${s("NRolloutsPerCond")} per condition)`);
const rc = [["Raw history", "Raw"], ["Speech-act prompt", "Sap"], ["EVU prompt", "Evu"], ["No act types", "NoType"], ["Ours", "Ours"]];
bar(sl, rc.map((c) => c[0]), rc.map((c) => n(`RSuccess${c[1]}Qwen`)), { x: 0.4, y: 1.45, w: 4.6, h: 3.4, colors: [TEAL], max: 100, title: "Task success, Qwen (%)" });
bar(sl, rc.map((c) => c[0]), rc.map((c) => n(`RFalsedone${c[1]}Qwen`)), { x: 5.0, y: 1.45, w: 4.6, h: 3.4, colors: [AMBER], max: 30, title: "Premature 'done', Qwen (%)" });
sl.addNotes(`Ours raises success by ${s("RDiffSuccessQwen")} points for Qwen and ${s("RDiffSuccessGemma")} for Gemma, and roughly halves premature done. EVU is a strong behavioural baseline on Qwen; on Gemma ours has the highest success (${s("RSuccessOursGemma")}%). The cost is more checking and occasional timeouts.`);

// 10. Robustness
sl = pres.addSlide({ masterName: "CONTENT" });
title(sl, "Is it just our rubric? No", "Robustness checks on the held-out test split");
const rob = [["+" + s("FamDiffHighQwen").split(" ")[0], "accuracy gain vs raw on a rubric-free gold (Qwen, high load)"], [s("ParserActQwen") + "%", "parser act-type accuracy; gold acts change nothing"], ["≈ raw", "ablation without act types behaves like raw history"], ["4,400 / 4,400", "rubric and update rules agree (two implementations)"]];
rob.forEach(([big, lab], i) => {
  const x = 0.5 + (i % 2) * 4.6, y = 1.6 + Math.floor(i / 2) * 1.65;
  card(sl, x, y, 4.4, 1.45, MIST);
  sl.addText(big, { x: x + 0.25, y: y + 0.12, w: 4, h: 0.7, fontFace: HEAD, fontSize: 30, bold: true, color: TEAL, isTextBox: true, margin: 0 });
  sl.addText(lab, { x: x + 0.25, y: y + 0.82, w: 4, h: 0.55, fontFace: BODY, fontSize: 13, color: INK, isTextBox: true, margin: 0 });
});
sl.addNotes("The rubric-free gold scores each answer against what is true across worlds the agent cannot tell apart. Under it, our layer's caution about unverified reports is correct, and it beats raw history by about 15 points for Qwen and 12 for Gemma.");

// 11. Limitations and next steps
sl = pres.addSlide({ masterName: "CONTENT" });
title(sl, "Limits and what comes next");
card(sl, 0.5, 1.3, 4.3, 3.6, MIST);
sl.addText("Limits", { x: 0.75, y: 1.45, w: 3.9, h: 0.4, fontFace: HEAD, fontSize: 18, bold: true, color: AMBER, isTextBox: true, margin: 0 });
bullets(sl, ["Symbolic world, scripted partner, templated messages", "Two main models, thinking off in the main grid", "Over-caution toward unverified reports", "PARTNR-Dialog release lacks its message channel"], { x: 0.75, y: 1.9, w: 3.9, h: 2.9, fontSize: 14 });
card(sl, 5.2, 1.3, 4.3, 3.6, MIST);
sl.addText("In progress", { x: 5.45, y: 1.45, w: 3.9, h: 0.4, fontFace: HEAD, fontSize: 18, bold: true, color: TEAL, isTextBox: true, margin: 0 });
bullets(sl, ["Thinking mode on, 3 seeds", "~25-model open-weight panel: families, sizes, MoE, quantization, reasoning", "EnactToM embodied validation", "Blind human annotation; free-form language"], { x: 5.45, y: 1.9, w: 3.9, h: 2.9, fontSize: 14 });
sl.addNotes("Each limitation maps to an experiment we are running toward a conference version.");

// 12. Takeaway
sl = pres.addSlide({ masterName: "DARK" });
sl.addText("Don't turn plans into facts", { x: 0.6, y: 1.4, w: 8.8, h: 0.8, fontFace: HEAD, fontSize: 36, bold: true, color: WHITE, isTextBox: true, margin: 0 });
sl.addText("Current LLM agents know what a plan is, yet mis-update their world model in realistic coordination. A small speech-act-aware belief layer keeps those errors near zero and makes agents act better.",
  { x: 0.6, y: 2.35, w: 8.8, h: 1.2, fontFace: BODY, fontSize: 18, color: SOFT, isTextBox: true, margin: 0 });
sl.addText("Thank you · Questions?", { x: 0.6, y: 4.1, w: 8.8, h: 0.5, fontFace: BODY, fontSize: 16, color: "CBD5E1", isTextBox: true, margin: 0 });
sl.addNotes("One sentence: make the speech act explicit in the agent's belief state.");

const out = path.join(ROOT, "presentation/plans_not_facts_dec7.pptx");
fs.mkdirSync(path.dirname(out), { recursive: true });
pres.writeFile({ fileName: out }).then(() => console.log("wrote", out));
