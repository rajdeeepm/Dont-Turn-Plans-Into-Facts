"""Throughput benchmark for a vLLM server using real probe prompts from the benchmark.

    python scripts/bench_server.py --base-url http://127.0.0.1:8010/v1 --model Qwen/Qwen3.5-9B --n 384 --conc 128

Builds N real belief-probe requests (raw-history condition, fixed variants), sends them with C in
flight, and reports wall time, requests/s, generated tokens/s and the server's engine iterations/s.
Responses are not cached, so runs are comparable across server configurations.
"""

from __future__ import annotations

import argparse
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from openai import OpenAI

from p2f.agents import prompts as P
from p2f.eval.episode import replay_prefix
from p2f.llm.backend import ScriptedLLM, _extract_json
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import BaseScenario, Variant


def metric(base_url: str, name: str) -> float:
    url = base_url.replace("/v1", "") + "/metrics"
    text = urllib.request.urlopen(url, timeout=10).read().decode()
    m = re.search(rf"^{re.escape(name)}\{{[^}}]*\}} ([0-9.e+]+)$", text, re.M)
    return float(m.group(1)) if m else float("nan")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--n", type=int, default=384)
    ap.add_argument("--conc", type=int, default=128)
    ap.add_argument("--no-guided", action="store_true")
    ap.add_argument("--max-tokens", type=int, default=200)
    ap.add_argument("--thinking", action="store_true", help="thinking on, sampling as recommended, no grammar")
    args = ap.parse_args()

    bases = {b.id: b for b in load_jsonl("data/scenarios/bases.jsonl", BaseScenario)}
    variants = load_jsonl("data/scenarios/variants_high.jsonl", Variant)[: args.n]
    reqs = []
    for i, v in enumerate(variants):
        cp = replay_prefix(bases[v.base_id], v, "raw_history", ScriptedLLM(lambda *a: {}))
        q = v.gold.probes["q_loc"].question + f" (bench {i})"  # unique suffix defeats response reuse
        reqs.append(cp.agent.messages(P.PROBE_INSTR.format(question=q)))
    client = OpenAI(base_url=args.base_url, api_key="EMPTY", timeout=600)
    schema = P.probe_schema(False)

    def call(msgs):
        kw = dict(model=args.model, messages=msgs, temperature=0, max_tokens=args.max_tokens, seed=0,
                  extra_body={"chat_template_kwargs": {"enable_thinking": args.thinking}})
        if args.thinking:
            kw.update(temperature=0.6, top_p=0.95, max_tokens=args.max_tokens + 6000)
            kw["extra_body"]["top_k"] = 20
        elif not args.no_guided:
            kw["response_format"] = {"type": "json_schema", "json_schema": {"name": "o", "schema": schema,
                                                                            "strict": True}}
        r = client.chat.completions.create(**kw)
        out = _extract_json(r.choices[0].message.content or "")
        ok = str(out.get("answer", "")).strip().lower() in ("yes", "no", "unknown")
        return r.usage.prompt_tokens, r.usage.completion_tokens, ok

    it0 = metric(args.base_url, "vllm:iteration_tokens_total_count")
    t0 = time.time()
    with ThreadPoolExecutor(args.conc) as ex:
        res = list(ex.map(call, reqs))
    dt = time.time() - t0
    it1 = metric(args.base_url, "vllm:iteration_tokens_total_count")
    ptoks, ctoks = sum(r[0] for r in res), sum(r[1] for r in res)
    print(f"n={len(res)} conc={args.conc} guided={not args.no_guided}: wall {dt:.1f}s | {len(res) / dt:.2f} req/s | "
          f"gen {ctoks / dt:.0f} tok/s | prompt {ptoks / dt:.0f} tok/s | engine {(it1 - it0) / dt:.2f} it/s | "
          f"avg prompt {ptoks / len(res):.0f} tok, avg gen {ctoks / len(res):.0f} tok | "
          f"valid answers {sum(r[2] for r in res)}/{len(res)}")


if __name__ == "__main__":
    main()
