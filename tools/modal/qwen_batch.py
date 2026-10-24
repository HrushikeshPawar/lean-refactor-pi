"""Batch-run recorded chat payloads through Qwen on Modal, save raw responses, then exit.

Owner commands, in order (from the repo root):
  modal run tools/modal/qwen_batch.py --preset tiny --download-only
  modal run tools/modal/qwen_batch.py --preset tiny --payloads runs/qwen-replay/payloads.json
  modal run tools/modal/qwen_batch.py --preset qwen38 --download-only
  modal run tools/modal/qwen_batch.py --preset qwen38 --payloads runs/qwen-replay/payloads.json
Each run prints a stamp; fetch it with: modal volume get qwen-replay <stamp> runs/qwen-replay/
"""

import json
import os
import subprocess
import sys
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import modal

APP = modal.App("qwen-batch")
IMAGE = (
    modal.Image.from_registry("nvidia/cuda:12.9.0-devel-ubuntu22.04", add_python="3.12")
    .entrypoint([])
    .uv_pip_install("vllm==0.32.0", "huggingface_hub[hf_xet]", "requests")
    .env({"HF_XET_HIGH_PERFORMANCE": "1", "VLLM_LOG_STATS_INTERVAL": "5"})
)
HF_VOL = modal.Volume.from_name("huggingface-cache", create_if_missing=True)
VLLM_VOL = modal.Volume.from_name("vllm-cache", create_if_missing=True)
REPLAY_VOL = modal.Volume.from_name("qwen-replay", create_if_missing=True)
VOLUMES = {"/root/.cache/huggingface": HF_VOL, "/root/.cache/vllm": VLLM_VOL, "/data": REPLAY_VOL}

# name -> (repo, revision or None for main, GPU)
PRESETS = {
    "qwen38": ("Qwen/Qwen3.8-27B-FP8", "017b9c7af6b5689d5dd426a76e0bc077eb5ca20a", "A100-80GB"),
    "tiny": ("Qwen/Qwen3.5-0.8B", None, "L4"),
}
BASE = "http://127.0.0.1:8000"
SMOKE_TOOL = {
    "type": "function",
    "function": {
        "name": "compile",
        "description": "Compile a Lean proof",
        "parameters": {"type": "object", "properties": {"proof": {"type": "string"}}, "required": ["proof"]},
    },
}
SMOKE_MESSAGE = "Call the compile tool with proof `by simp`."
# OpenAI/OpenRouter-only fields that vLLM would reject or ignore; `thinking` is DeepSeek-specific.
DROP_KEYS = ("provider", "reasoning", "store", "prompt_cache_key", "stream_options", "thinking")


def _normalize(payload: dict, max_tokens: int) -> dict:
    payload = dict(payload)
    completion_cap = payload.pop("max_completion_tokens", None)
    existing = payload.get("max_tokens") or completion_cap or max_tokens
    payload["max_tokens"] = min(existing, max_tokens)
    # Qwen accepts xhigh/medium/low only ("high" throws); carry over the recorded OpenRouter effort.
    effort = payload.pop("reasoning_effort", None) or (payload.get("reasoning") or {}).get("effort")
    if effort:
        payload["reasoning_effort"] = effort if effort in ("medium", "low") else "xhigh"
    for key in DROP_KEYS:
        payload.pop(key, None)
    # Recorded history holds DeepSeek's OpenRouter `reasoning_details`; Qwen keeps no prior thinking anyway.
    payload["messages"] = [{k: v for k, v in m.items() if k != "reasoning_details"} for m in payload["messages"]]
    payload.update(
        model="llm",
        stream=False,
        temperature=1.0,
        top_p=0.95,
        top_k=20,
        chat_template_kwargs={"preserve_thinking": False},
    )
    if effort:  # the Qwen template reads it as a template kwarg
        payload["chat_template_kwargs"]["reasoning_effort"] = payload["reasoning_effort"]
    return payload


def _send(item_id: str, payload: dict) -> dict:
    import requests  # container-only: the local modal CLI env has no requests

    start = time.time()
    try:
        resp = requests.post(f"{BASE}/v1/chat/completions", json=payload, timeout=30 * 60)
    except requests.RequestException as exc:
        return {"id": item_id, "status": None, "seconds": round(time.time() - start, 2),
                "response": None, "error": str(exc), "usage": None}
    seconds = round(time.time() - start, 2)
    try:
        body = resp.json()
    except ValueError:
        body = None
    if resp.status_code == 200 and isinstance(body, dict):
        return {"id": item_id, "status": 200, "seconds": seconds, "response": body,
                "error": None, "usage": body.get("usage")}
    return {"id": item_id, "status": resp.status_code, "seconds": seconds, "response": None,
            "error": resp.text[:4000], "usage": None}


def _has_tool_calls(record: dict) -> bool:
    choices = (record.get("response") or {}).get("choices") or [{}]
    return bool((choices[0].get("message") or {}).get("tool_calls"))


def _pump(proc, log, tail) -> None:
    for line in proc.stdout:
        sys.stdout.write(line)
        log.write(line)
        log.flush()
        tail.append(line.rstrip("\n"))


def _wait_healthy(proc, pump, tail) -> float:
    import requests

    start = time.time()
    while time.time() - start < 20 * 60:
        if proc.poll() is not None:
            pump.join(timeout=5)
            raise RuntimeError(f"vllm exited with {proc.returncode} during boot:\n" + "\n".join(tail))
        try:
            if requests.get(f"{BASE}/health", timeout=5).status_code == 200:
                return round(time.time() - start, 1)
        except requests.RequestException:
            pass
        time.sleep(2)
    raise RuntimeError("vllm not healthy after 20 min:\n" + "\n".join(tail))


def _stop(proc) -> None:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()


def _run_batch(preset, payloads_json, tool_parser, max_tokens, concurrency, smoke_only) -> str:
    repo, revision, _ = PRESETS[preset]
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime()) + f"-{preset}"
    out = Path("/data") / stamp
    out.mkdir(parents=True)
    max_len = 131072  # recorded turns run to ~100K tokens; the tiny dry run must accept them too
    cmd = ["vllm", "serve", repo]
    if revision:
        cmd += ["--revision", revision]
    cmd += [
        "--served-model-name", "llm", "--host", "127.0.0.1", "--port", "8000",
        "--max-model-len", str(max_len), "--gpu-memory-utilization", "0.92",
        "--language-model-only", "--reasoning-parser", "qwen3",
        "--enable-auto-tool-choice", "--tool-call-parser", tool_parser,
        "--enable-prefix-caching", "--async-scheduling", "--max-num-seqs", str(concurrency),
    ]
    started = time.time()
    log = open(out / "vllm.log", "w")
    # Boot thrift: weights are already cached, skip the FlashInfer sampler JIT build (~2 min a boot),
    # and keep Triton's kernels on the cache volume so later boots on the same GPU reuse them.
    env = os.environ | {"HF_HUB_OFFLINE": "1", "VLLM_USE_FLASHINFER_SAMPLER": "0",
                        "TRITON_CACHE_DIR": "/root/.cache/vllm/triton"}
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, env=env)
    tail: deque = deque(maxlen=80)
    pump = threading.Thread(target=_pump, args=(proc, log, tail), daemon=True)
    pump.start()
    try:
        boot_s = _wait_healthy(proc, pump, tail)
        smoke = _send("smoke", _normalize(
            {"messages": [{"role": "user", "content": SMOKE_MESSAGE}], "tools": [SMOKE_TOOL]}, 2048))
        smoke_ok = _has_tool_calls(smoke)
        records, batch_s = [smoke], 0.0
        if smoke_ok and not smoke_only:
            items = json.loads(payloads_json)
            t0 = time.time()
            with ThreadPoolExecutor(max_workers=concurrency) as pool:
                records += list(pool.map(
                    lambda item: _send(item["id"], _normalize(item["payload"], max_tokens)), items))
            batch_s = time.time() - t0
        done = records[1:]
        completion = sum((r["usage"] or {}).get("completion_tokens", 0) for r in done)
        summary = {
            "preset": preset, "parser": tool_parser, "stamp": stamp, "max_tokens": max_tokens,
            "concurrency": concurrency, "smoke_ok": smoke_ok, "boot_s": boot_s,
            "batch_s": round(batch_s, 1), "total_s": round(time.time() - started, 1),
            "n_items": len(done), "n_ok": sum(1 for r in done if r["status"] == 200),
            "n_tool_calls": sum(_has_tool_calls(r) for r in done), "completion_tokens": completion,
            "tokens_per_s": round(completion / batch_s, 2) if batch_s else 0.0,
        }
        (out / "results.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
        (out / "summary.json").write_text(json.dumps(summary, indent=2))
        print(json.dumps(summary, indent=2))
    finally:
        _stop(proc)
        pump.join(timeout=30)
        log.close()
        REPLAY_VOL.commit()
        VLLM_VOL.commit()
    return stamp


@APP.function(image=IMAGE, gpu="A100-80GB", timeout=90 * 60, volumes=VOLUMES)
def batch_a100(preset, payloads_json, tool_parser="qwen3_coder", max_tokens=16384, concurrency=8, smoke_only=False) -> str:
    return _run_batch(preset, payloads_json, tool_parser, max_tokens, concurrency, smoke_only)


@APP.function(image=IMAGE, gpu="L4", timeout=20 * 60, volumes=VOLUMES)
def batch_l4(preset, payloads_json, tool_parser="qwen3_coder", max_tokens=16384, concurrency=8, smoke_only=False) -> str:
    return _run_batch(preset, payloads_json, tool_parser, max_tokens, concurrency, smoke_only)


@APP.function(image=IMAGE, timeout=40 * 60, volumes={"/root/.cache/huggingface": HF_VOL})
def download(preset: str) -> None:
    from huggingface_hub import snapshot_download

    repo, revision, _ = PRESETS[preset]
    snapshot_download(repo, revision=revision)
    HF_VOL.commit()


@APP.local_entrypoint()
def main(
    preset: str = "tiny",
    payloads: str = "runs/qwen-replay/payloads.json",
    parser: str = "qwen3_coder",
    smoke_only: bool = False,
    download_only: bool = False,
    max_tokens: int = 16384,
    concurrency: int = 8,
):
    if preset not in PRESETS:
        raise SystemExit(f"unknown preset {preset}; choose from {sorted(PRESETS)}")
    if download_only:
        download.remote(preset)
        print(f"downloaded {preset}")
        return
    run = batch_a100 if PRESETS[preset][2] == "A100-80GB" else batch_l4
    stamp = run.remote(preset, Path(payloads).read_text(), parser, max_tokens, concurrency, smoke_only)
    print(f"stamp: {stamp}")
    print(f"fetch: modal volume get qwen-replay {stamp} runs/qwen-replay/")
