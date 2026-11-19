"""LLM backends with structured (JSON-schema) output and a persistent response cache.

`OpenAICompatLLM` talks to any OpenAI-compatible server: a vLLM server on the DL machines now,
and the OpenAI API later. All calls use temperature 0 and a fixed seed; responses are cached in
SQLite keyed by (model, messages, schema, params), so reruns and crashed jobs are cheap.
`ScriptedLLM` is a deterministic stand-in for tests.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Callable, Protocol


class LLM(Protocol):
    name: str

    def chat_json(self, messages: list[dict], schema: dict, *, max_tokens: int = 300,
                  tag: str = "") -> dict: ...


class Cache:
    def __init__(self, path: str | Path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False, timeout=60)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("CREATE TABLE IF NOT EXISTS c (k TEXT PRIMARY KEY, v TEXT)")
        self._lock = threading.Lock()

    def get(self, k: str) -> str | None:
        with self._lock:
            row = self._db.execute("SELECT v FROM c WHERE k=?", (k,)).fetchone()
        return row[0] if row else None

    def put(self, k: str, v: str) -> None:
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO c VALUES (?,?)", (k, v))
            self._db.commit()


def _extract_json(text: str) -> dict:
    """Parse the model's JSON answer; tolerate a leading thought block, code fences and prose.

    Reasoning models may emit free text (possibly containing braces) before the answer, so we
    take the LAST parseable JSON object in the text.
    """
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = re.sub(r"<\|channel\|>thought.*?<channel\|>", "", text, flags=re.S).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    end = text.rfind("}")
    starts = [m.start() for m in re.finditer(r"\{", text[: end + 1])] if end >= 0 else []
    for i in reversed(starts):
        try:
            out = json.loads(text[i: end + 1])
            if isinstance(out, dict):
                return out
        except json.JSONDecodeError:
            continue
    return {"_parse_error": text[-500:]}


class OpenAICompatLLM:
    def __init__(self, model: str, base_url: str | None = None, api_key: str | None = None,
                 cache_path: str | Path = ".cache/llm.sqlite", seed: int = 0, timeout: float = 120,
                 guided: bool = True, name: str | None = None, thinking: bool | None = None):
        from openai import OpenAI

        self.model = model
        self.name = name or model.split("/")[-1]
        self.client = OpenAI(base_url=base_url, api_key=api_key or os.environ.get("OPENAI_API_KEY", "EMPTY"),
                             timeout=timeout, max_retries=0)
        self.cache = Cache(cache_path)
        self.seed = seed
        self.guided = guided
        # None: model has no thinking switch; False/True: passed to the chat template.
        self.thinking = thinking
        self.calls = 0
        self.cache_hits = 0

    def _key(self, messages: list[dict], schema: dict, max_tokens: int) -> str:
        blob = json.dumps([self.model, messages, schema, max_tokens, self.seed, self.thinking]
                          + ([] if self.guided else ["unguided"]), sort_keys=True)
        return hashlib.sha256(blob.encode()).hexdigest()

    def chat_json(self, messages: list[dict], schema: dict, *, max_tokens: int = 300, tag: str = "") -> dict:
        key = self._key(messages, schema, max_tokens)
        hit = self.cache.get(key)
        if hit is not None:
            self.cache_hits += 1
            return json.loads(hit)
        kwargs: dict[str, Any] = dict(model=self.model, messages=messages, temperature=0.0, max_tokens=max_tokens,
                                      seed=self.seed)
        if self.thinking is not None:
            kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": self.thinking}}
        if self.thinking:
            # Greedy decoding can loop in thinking mode; use the vendor's recommended sampling with a fixed seed.
            kwargs.update(temperature=0.6, top_p=0.95, max_tokens=max_tokens + 6000)
            kwargs["extra_body"]["top_k"] = 20
        if self.guided and not self.thinking:  # a JSON grammar from token 1 would suppress thinking
            kwargs["response_format"] = {"type": "json_schema",
                                         "json_schema": {"name": "out", "schema": schema, "strict": True}}
        last_err: Exception | None = None
        for attempt in range(6):
            try:
                resp = self.client.chat.completions.create(**kwargs)
                text = resp.choices[0].message.content or ""
                out = _extract_json(text)
                out["_usage"] = {"prompt": resp.usage.prompt_tokens if resp.usage else None,
                                 "completion": resp.usage.completion_tokens if resp.usage else None}
                self.calls += 1
                self.cache.put(key, json.dumps(out))
                return out
            except Exception as e:  # network hiccups, server restarts, rate limits
                last_err = e
                time.sleep(min(60, 2 ** attempt))
        raise RuntimeError(f"LLM call failed after retries: {last_err}")


class ScriptedLLM:
    """Test double: `policy(messages, schema, tag) -> dict`."""

    def __init__(self, policy: Callable[[list[dict], dict, str], dict], name: str = "scripted"):
        self.policy = policy
        self.name = name
        self.calls = 0
        self.cache_hits = 0

    def chat_json(self, messages: list[dict], schema: dict, *, max_tokens: int = 300, tag: str = "") -> dict:
        self.calls += 1
        return self.policy(messages, schema, tag)


# Short names -> (HF model id, has a thinking switch). Main models first, then the generality panel.
MODELS = {
    "qwen35_9b": ("Qwen/Qwen3.5-9B", True),
    "gemma4_12b": ("google/gemma-4-12B-it", True),
    # --- panel: Qwen generations, sizes, MoE, quantization
    "qwen25_7b": ("Qwen/Qwen2.5-7B-Instruct", False),
    "qwen3_8b": ("Qwen/Qwen3-8B", True),
    "qwen3_8b_fp8": ("Qwen/Qwen3-8B-FP8", True),
    "qwen3_8b_awq": ("Qwen/Qwen3-8B-AWQ", True),
    "qwen35_0p8b": ("Qwen/Qwen3.5-0.8B", True),
    "qwen35_2b": ("Qwen/Qwen3.5-2B", True),
    "qwen35_4b": ("Qwen/Qwen3.5-4B", True),
    "qwen35_27b": ("Qwen/Qwen3.5-27B", True),
    "qwen36_27b": ("Qwen/Qwen3.6-27B", True),
    "qwen36_35b_a3b": ("Qwen/Qwen3.6-35B-A3B", True),
    "qwen35_122b_a10b": ("Qwen/Qwen3.5-122B-A10B-FP8", True),   # largest: 122B MoE, FP8, TP=2
    "qwen25_72b": ("Qwen/Qwen2.5-72B-Instruct", False),          # dense 72B, TP=2
    # --- Gemma generations, sizes, MoE, quantization (gemma-3 is gated)
    "gemma4_e4b": ("google/gemma-4-E4B-it", True),
    "gemma4_31b": ("google/gemma-4-31B-it", True),
    "gemma4_26b_a4b": ("google/gemma-4-26B-A4B-it", True),
    "gemma4_12b_qat": ("google/gemma-4-12B-it-qat-w4a16-ct", True),
    "gemma3_4b": ("google/gemma-3-4b-it", False),
    "gemma3_12b": ("google/gemma-3-12b-it", False),
    # --- other families
    "mistral7b_v03": ("mistralai/Mistral-7B-Instruct-v0.3", False),
    "ministral8b": ("mistralai/Ministral-8B-Instruct-2410", False),
    "mistral_small32": ("mistralai/Mistral-Small-3.2-24B-Instruct-2506", False),
    "granite42_8b": ("ibm-granite/granite-4.2-8b", False),
    "olmo2_7b": ("allenai/OLMo-2-1124-7B-Instruct", False),
    "olmo2_13b": ("allenai/OLMo-2-1124-13B-Instruct", False),
    "phi4": ("microsoft/phi-4", False),
    "phi4_mini": ("microsoft/Phi-4-mini-instruct", False),
    "llama31_8b": ("meta-llama/Llama-3.1-8B-Instruct", False),
    "llama33_70b": ("meta-llama/Llama-3.3-70B-Instruct", False),
    # --- reasoning models (always reason; run with --thinking for budget and sampling)
    "r1_qwen7b": ("deepseek-ai/DeepSeek-R1-Distill-Qwen-7B", False),
    "gptoss_20b": ("openai/gpt-oss-20b", False),
    "gptoss_120b": ("openai/gpt-oss-120b", False),               # 117B MoE, MXFP4, one GPU
    # --- earlier choices kept for reference
    "llama8b": ("meta-llama/Llama-3.1-8B-Instruct", False),
    "qwen7b": ("Qwen/Qwen2.5-7B-Instruct", False),
}


def make_llm(short: str, base_url: str, cache_dir: str | Path = ".cache", thinking: bool = False,
             guided: bool = True, seed: int = 0, cache_name: str | None = None) -> OpenAICompatLLM:
    """`name` encodes everything that changes outputs, so results and caches never mix:
    <short>[-think][-free][-s<seed>]  (free = no JSON grammar)."""
    model, switch = MODELS.get(short, (short, False))
    think = thinking if switch else None
    name = short + ("-think" if thinking else "") + ("" if guided or thinking else "-free") + (f"-s{seed}" if seed else "")
    # One SQLite file per configuration: concurrent writers to one file over NFS can corrupt it.
    return OpenAICompatLLM(model, base_url=base_url, cache_path=Path(cache_dir) / f"{cache_name or name}.sqlite",
                           name=name, thinking=think, guided=guided, seed=seed,
                           # a thinking call can generate ~6k tokens; under 96-way concurrency that exceeds 120 s
                           timeout=float(os.environ.get("P2F_TIMEOUT", 900 if thinking else 120)))
