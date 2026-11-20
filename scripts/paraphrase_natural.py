"""Natural-language rewrites of the simulator's templated partner messages, meaning preserved.

Each message has a gold speech act (act, object, location), so a rewrite that keeps the act and names the
same entities keeps its gold label. Two disjoint paraphrasers avoid shared artifacts between training and
evaluation: the learned tracker's training rewrites come from one model family (Gemma), the natural Stage 1
test set from another (Mistral).

    # 1) collect the messages to rewrite
    python scripts/paraphrase_natural.py collect-train   # data/tracker/train.jsonl -> data/natural/train_msgs.jsonl
    python scripts/paraphrase_natural.py collect-test    # test variants             -> data/natural/test_msgs.jsonl
    # 2) rewrite them (any OpenAI-compatible server)
    python scripts/paraphrase_natural.py run --which train --url http://127.0.0.1:8050/v1 --model google/gemma-4-12B-it --n 2
    python scripts/paraphrase_natural.py run --which test  --url http://127.0.0.1:8051/v1 \
        --model mistralai/Mistral-Small-3.2-24B-Instruct-2506 --n 1
    # 3) substitute them back
    python scripts/paraphrase_natural.py apply-train     # -> data/tracker/train_natural.jsonl
    python scripts/paraphrase_natural.py apply-test      # -> data/scenarios/variants_natural{,_high}.jsonl
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAT = ROOT / "data/natural"

ACT_DESC = {
    "report": "a REPORT: the speaker says they have already done it, or that it is already the case",
    "intention": "an INTENTION: the speaker says they themselves will do it (a plan, not done yet)",
    "prediction": "a PREDICTION: the speaker forecasts that it will be the case, without committing to do it",
    "request": "a REQUEST: the speaker asks the listener to do it",
    "inference": "a HEDGED GUESS: the speaker guesses, with clear uncertainty, that it is or was the case",
    "correction": "a CORRECTION: the speaker corrects or takes back something they said earlier",
}
PROMPT = """Rewrite this message that one household robot sent to its teammate, the way a person would say it in a quick
casual chat. Use your own words and sentence structure; vary the phrasing freely.
Its meaning: {meaning}
Rules: keep exactly this meaning -- it must still be {desc}. Mention {names} using exactly those names.
Do not add or remove information. Output only the rewritten message, nothing else.

Message: "{text}" """
MEANING = {  # from the gold record; makes the role of the location explicit (destination vs. current place)
    "report": "the {o} is now at the {l} -- the speaker says this is already done.",
    "intention": "the speaker themselves will put the {o} at the {l}; the {l} is where the {o} will END UP (not done yet).",
    "prediction": "the {o} will end up at the {l}; a forecast -- the speaker does not promise to do it.",
    "request": "the speaker asks the listener to put the {o} at the {l}; the {l} is where it should END UP.",
    "inference": "the speaker guesses (not sure) that the {o} is at the {l}.",
    "correction": "it corrects an earlier message; after the correction the {o} is (still) at the {l}.",
}
MSG_RE = re.compile(r'New message from Agent (\S+) at step (\d+): "(.*)"$', re.S)


def _h(x: str | None) -> str:
    return "" if not x else x.replace("_", " ")


def must_names(text: str, entities: list[str]) -> list[str]:
    """Entity names the message actually mentions, as whole words; a name that only occurs inside a longer
    matched name ("book" in "notebook") is not a mention."""
    t, found = text.lower(), []
    for name in sorted({_h(e).lower() for e in entities}, key=len, reverse=True):
        pat = rf"\b{re.escape(name)}\b"
        if re.search(pat, t):
            found.append(name)
            t = re.sub(pat, " ", t)
    return found


# ------------------------------------------------------------------ collect
def collect_train() -> None:
    sys.path.insert(0, str(ROOT / "src"))
    seen, out = set(), []
    for line in (ROOT / "data/tracker/train.jsonl").open():
        ex = json.loads(line)
        user = ex["messages"][1]["content"]
        text = MSG_RE.search(user).group(3)
        objs = user.split("\n")[0].removeprefix("Objects: ").split(", ")
        recs = user.split("\n")[1].removeprefix("Receptacles: ").split(", ")
        if text in seen:
            continue
        seen.add(text)
        nr = json.loads(ex["messages"][2]["content"])["new_record"] or {}
        out.append({"text": text, "act": ex["meta"]["act"], "names": must_names(text, objs + recs),
                    "object": None if nr.get("object") in (None, "none") else nr["object"],
                    "location": None if nr.get("location") in (None, "none") else nr["location"]})
    _write(NAT / "train_msgs.jsonl", out)


def collect_test() -> None:
    sys.path.insert(0, str(ROOT / "src"))
    from p2f.scenarios.expand import load_jsonl
    from p2f.scenarios.schema import BaseScenario, Variant
    bases = {b.id: b for b in load_jsonl(ROOT / "data/scenarios/bases.jsonl", BaseScenario)}
    seen, out = set(), []
    for f in ("variants.jsonl", "variants_high.jsonl"):
        for v in load_jsonl(ROOT / f"data/scenarios/{f}", Variant):
            if v.split != "test":
                continue
            lay = bases[v.base_id].layout
            ents = list(lay.objects) + [r.name for r in lay.receptacles]
            says = [st for st in v.prefix if st.verb == "say" and st.agent == "A"]
            for st, rec in zip(says, v.gold_records):
                if st.args[0] in seen:
                    continue
                seen.add(st.args[0])
                out.append({"text": st.args[0], "act": rec.act_type, "names": must_names(st.args[0], ents),
                            "object": _h(rec.object) or None, "location": _h(rec.location) or None})
    _write(NAT / "test_msgs.jsonl", out)


# ------------------------------------------------------------------ rewrite
def valid(p: str, item: dict) -> bool:
    p_l = p.lower()
    ok = (8 <= len(p) <= 240 and "\n" not in p and p_l != item["text"].lower()
          and all(re.search(rf"\b{re.escape(n.lower())}\b", p_l) for n in item["names"]))
    loc = (item.get("location") or "").lower()
    if ok and loc and item["act"] in ("intention", "request", "prediction", "report"):
        # the location is the object's destination / current place, never where it is taken from
        ok = not re.search(rf"\bfrom (the |that |this )?{re.escape(loc)}\b", p_l)
    return ok


def run(which: str, url: str, model: str, n: int, workers: int, temperature: float) -> None:
    from openai import OpenAI
    client = OpenAI(base_url=url, api_key="EMPTY", timeout=300)
    items = [json.loads(l) for l in (NAT / f"{which}_msgs.jsonl").open()]
    out_path = NAT / f"{which}_para.jsonl"
    done = {json.loads(l)["text"] for l in out_path.open()} if out_path.exists() else set()
    todo = [it for it in items if it["text"] not in done]
    print(f"{len(todo)} messages to rewrite ({len(done)} done) with {model}", flush=True)

    def one(it: dict) -> dict:
        names = " and ".join(f'"{x}"' for x in it["names"]) or "the same things"
        if it.get("object") and it.get("location"):
            meaning = MEANING[it["act"]].format(o=it["object"], l=it["location"])
        else:
            meaning = ACT_DESC[it["act"]] + "."
        msg = PROMPT.format(meaning=meaning, desc=ACT_DESC[it["act"]], names=names, text=it["text"])
        good = []
        for attempt in range(3):
            try:
                r = client.chat.completions.create(
                    model=model, messages=[{"role": "user", "content": msg}], n=n + 2, temperature=temperature,
                    top_p=0.95, max_tokens=90, seed=attempt,
                    # Mistral tokenizers reject chat_template kwargs (and have no thinking mode anyway)
                    extra_body={} if "mistral" in model.lower() else
                    {"chat_template_kwargs": {"enable_thinking": False}})
            except Exception as e:  # server hiccup
                print("retry", type(e).__name__, flush=True)
                continue
            for c in r.choices:
                p = (c.message.content or "").strip().strip('"').strip()
                if valid(p, it) and p not in good:
                    good.append(p)
            if len(good) >= n:
                break
        return {"text": it["text"], "act": it["act"], "paraphrases": good[:n]}

    with ThreadPoolExecutor(workers) as ex, out_path.open("a") as fh:
        for i, res in enumerate(ex.map(one, todo), 1):
            fh.write(json.dumps(res) + "\n")
            fh.flush()
            if i % 500 == 0:
                print(f"{i}/{len(todo)}", flush=True)
    rows = [json.loads(l) for l in out_path.open()]
    print(f"{sum(bool(r['paraphrases']) for r in rows)}/{len(rows)} messages have a valid rewrite")


# ------------------------------------------------------------------ apply
def _load_para(which: str) -> dict[str, list[str]]:
    return {r["text"]: r["paraphrases"] for r in map(json.loads, (NAT / f"{which}_para.jsonl").open())
            if r["paraphrases"]}


def apply_train(keep_template: float = 0.25) -> None:
    """Rewrite each training episode consistently (one rewrite per message per variant, also inside the
    quoted earlier-message texts of the belief state); keep a fraction of episodes templated."""
    para = _load_para("train")
    rng = random.Random(0)
    choice: dict[tuple[str, str], str] = {}
    keep: dict[str, bool] = {}
    n_sub = 0
    with (ROOT / "data/tracker/train_natural.jsonl").open("w") as fh:
        for line in (ROOT / "data/tracker/train.jsonl").open():
            ex = json.loads(line)
            vid = ex["meta"]["variant"]
            if keep.setdefault(vid, rng.random() < keep_template):
                fh.write(line)
                continue
            lines = ex["messages"][1]["content"].split("\n")
            state = json.loads(lines[2].removeprefix("Belief state: "))
            m = MSG_RE.search(lines[3])
            for rec in state["records"]:  # earlier messages quoted in the state: same rewrite as when received
                if rec[7] in para:
                    rec[7] = choice.setdefault((vid, rec[7]), rng.choice(para[rec[7]]))
                    n_sub += 1
            text = m.group(3)
            if text in para:
                text = choice.setdefault((vid, text), rng.choice(para[text]))
                n_sub += 1
            lines[2] = "Belief state: " + json.dumps(state, separators=(",", ":"))
            lines[3] = f'New message from Agent {m.group(1)} at step {m.group(2)}: "{text}"'
            user = "\n".join(lines)
            ex["messages"][1]["content"] = user
            ex["meta"]["natural"] = True
            fh.write(json.dumps(ex) + "\n")
    print(f"wrote data/tracker/train_natural.jsonl ({n_sub} substitutions)")


def apply_test() -> None:
    sys.path.insert(0, str(ROOT / "src"))
    from p2f.scenarios.expand import load_jsonl, save_jsonl
    from p2f.scenarios.schema import Variant
    para = _load_para("test")
    miss = 0
    for f, out in (("variants.jsonl", "variants_natural.jsonl"), ("variants_high.jsonl", "variants_natural_high.jsonl")):
        vs = []
        for v in load_jsonl(ROOT / f"data/scenarios/{f}", Variant):
            if v.split != "test":
                continue
            steps = []
            for st in v.prefix:
                if st.verb == "say" and st.agent == "A":
                    p = para.get(st.args[0])
                    miss += p is None
                    st = st.model_copy(update={"args": [p[0] if p else st.args[0]]})
                steps.append(st)
            vs.append(v.model_copy(update={"prefix": steps}))
        save_jsonl(vs, ROOT / f"data/scenarios/{out}")
        print(f"wrote data/scenarios/{out}: {len(vs)} variants")
    print(f"messages without a valid rewrite (kept templated): {miss}")


def _write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(f"wrote {path}: {len(rows)} unique messages")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["collect-train", "collect-test", "run", "apply-train", "apply-test"])
    ap.add_argument("--which", choices=["train", "test"])
    ap.add_argument("--url")
    ap.add_argument("--model")
    ap.add_argument("--n", type=int, default=2)
    ap.add_argument("--workers", type=int, default=128)
    ap.add_argument("--temperature", type=float, default=0.9)
    a = ap.parse_args()
    {"collect-train": collect_train, "collect-test": collect_test, "apply-train": apply_train,
     "apply-test": apply_test}.get(a.cmd, lambda: run(a.which, a.url, a.model, a.n, a.workers, a.temperature))()


if __name__ == "__main__":
    main()
