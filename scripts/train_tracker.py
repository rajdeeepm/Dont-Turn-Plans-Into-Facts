"""Fine-tune the learned belief tracker (LoRA, completion-only loss) and merge it for vLLM serving.

Runs in the separate training venv on the DL box (transformers + peft + trl):
    CUDA_VISIBLE_DEVICES=6 .venv-train/bin/python repo/scripts/train_tracker.py \
        --base Qwen/Qwen3.5-2B --data repo/data/tracker --out ckpt/tracker-q35-2b

Prompts are rendered with the model's own chat template and thinking OFF, exactly as the vLLM server
will render them at inference (chat_template_kwargs enable_thinking=False). Model selection uses the
DEV-base validation file only.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch
from datasets import Dataset
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoModelForImageTextToText, AutoTokenizer
from trl import SFTConfig, SFTTrainer


def load(path: Path, tok, limit: int = 0) -> Dataset:
    rows = []
    for line in path.open():
        ex = json.loads(line)
        msgs = ex["messages"]
        prompt = tok.apply_chat_template(msgs[:2], tokenize=False, add_generation_prompt=True,
                                         enable_thinking=False)
        rows.append({"prompt": prompt, "completion": msgs[2]["content"] + tok.eos_token})
        if limit and len(rows) >= limit:
            break
    return Dataset.from_list(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="Qwen/Qwen3.5-2B")
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--rank", type=int, default=32)
    ap.add_argument("--bs", type=int, default=16)
    ap.add_argument("--val-limit", type=int, default=800)
    args = ap.parse_args()
    tok = AutoTokenizer.from_pretrained(args.base)
    train = load(Path(args.data) / "train.jsonl", tok)
    val = load(Path(args.data) / "val.jsonl", tok, args.val_limit)
    print(f"train {len(train)}  val {len(val)}")
    # Qwen3.5 checkpoints are vision-language models: load the full class so the merged checkpoint keeps
    # the original architecture (which vLLM serves); LoRA goes on the language layers only.
    try:
        model = AutoModelForImageTextToText.from_pretrained(args.base, dtype=torch.bfloat16)
    except (ValueError, KeyError):
        model = AutoModelForCausalLM.from_pretrained(args.base, dtype=torch.bfloat16)
    cfg = SFTConfig(output_dir=args.out, num_train_epochs=args.epochs, learning_rate=args.lr,
                    per_device_train_batch_size=args.bs, per_device_eval_batch_size=args.bs,
                    gradient_accumulation_steps=1, lr_scheduler_type="cosine", warmup_steps=max(1, int(0.03 * args.epochs * len(train) / args.bs)),
                    logging_steps=25, eval_strategy="steps", eval_steps=250, save_strategy="no",
                    bf16=True, max_length=2048, completion_only_loss=True, report_to=[], seed=0)
    lora = LoraConfig(r=args.rank, lora_alpha=2 * args.rank, lora_dropout=0.05, task_type="CAUSAL_LM",
                      target_modules="all-linear", exclude_modules=r".*(visual|vision|lm_head).*")
    trainer = SFTTrainer(model=model, args=cfg, train_dataset=train, eval_dataset=val,
                         processing_class=tok, peft_config=lora)
    trainer.train()
    print("final eval:", trainer.evaluate())
    merged = trainer.model.merge_and_unload()
    out = Path(args.out) / "merged"
    merged.save_pretrained(out, safe_serialization=True)
    tok.save_pretrained(out)
    # vLLM needs the base checkpoint's processor/template files to serve a Qwen3.5 (VL) model
    import shutil
    from huggingface_hub import snapshot_download
    src = Path(snapshot_download(args.base, local_files_only=True))
    for f in src.glob("*.json"):
        if f.name.endswith(".index.json"):  # the base's shard index would point at shards the merge did not write
            continue
        if not (out / f.name).exists():
            shutil.copy(f, out / f.name)
    print("merged model ->", out)


if __name__ == "__main__":
    main()
