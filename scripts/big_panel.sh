#!/usr/bin/env bash
# Large-model panel runs, each waiting for its GPUs to be released by the jobs queued before it.
cd /mnt/brain5/scratch/rajdeepm/cse595_project/repo
wait_for() { while tmux has-session -t "$1" 2>/dev/null; do sleep 60; done; }
case "$1" in
  gpu5)   # gpt-oss-120b, one GPU, after the Gemma EnactToM run
    wait_for prefetch_big; wait_for enact_gemma; tmux kill-session -t vllm_enact_gemma 2>/dev/null; sleep 30
    GPU=5 PORT=8020 bash scripts/run_panel.sh gptoss_120b ;;
  gpu67)  # 122B MoE (FP8) and dense 72B, tensor-parallel over GPUs 6+7, after the thinking arm
    wait_for prefetch_big; for s in q_think_qwen35_9b q_think_gemma4_12b fill_think_qwen35_9b fill_think_gemma4_12b; do wait_for $s; done
    tmux kill-session -t vllm_qwen_think 2>/dev/null; tmux kill-session -t vllm_gemma_think 2>/dev/null; sleep 30
    TP=2 GPU=6,7 PORT=8021 bash scripts/run_panel.sh qwen35_122b_a10b qwen25_72b ;;
esac
