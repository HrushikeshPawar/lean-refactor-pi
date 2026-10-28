"""Batch-run recorded chat payloads through a local vLLM on Modal, save raw responses, then exit.

Owner commands (from the repo root):
  modal run experiments/open-track-modal/qwen_batch.py --preset tiny --smoke-only
  modal run experiments/open-track-modal/qwen_batch.py --preset qwen38 --download-only
  modal run experiments/open-track-modal/qwen_batch.py --preset qwen38 --payloads runs/qwen-replay/payloads.json
  modal run experiments/open-track-modal/qwen_batch.py --preset qwen38 --spec mtp --kv-fp8 --worker-effort low --label mtp-kv8-wlow
  modal run experiments/open-track-modal/qwen_batch.py --preset gemma31 --download-only
  modal run experiments/open-track-modal/qwen_batch.py --preset gemma31 --spec mtp --kv-fp8 --label mtp-kv8
  modal run experiments/open-track-modal/qwen_batch.py --preset leanstral --download-only
  modal run experiments/open-track-modal/qwen_batch.py --preset leanstral --label tp2
  modal run experiments/open-track-modal/qwen_batch.py --preset leanstral --spec ngram --label tp2-ngram
Each run prints a stamp; fetch it with: modal volume get qwen-replay <stamp> runs/qwen-replay/
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import modal

APP = modal.App("qwen-batch")
GEMMA_TEMPLATE = "/root/tool_chat_template_gemma4.jinja"
IMAGE = (
    modal.Image.from_registry("nvidia/cuda:12.9.0-devel-ubuntu22.04", add_python="3.12")
    .entrypoint([])
    .uv_pip_install("vllm==0.32.0", "huggingface_hub[hf_xet]", "requests")
    .run_commands(
        "python -c \"import urllib.request as u; u.urlretrieve("
        "'https://raw.githubusercontent.com/vllm-project/vllm/v0.32.0/examples/tool_chat_template_gemma4.jinja', "
        f"'{GEMMA_TEMPLATE}')\""
    )
    .env({"HF_XET_HIGH_PERFORMANCE": "1", "VLLM_LOG_STATS_INTERVAL": "5"})
)
HF_VOL = modal.Volume.from_name("huggingface-cache", create_if_missing=True)
VLLM_VOL = modal.Volume.from_name("vllm-cache", create_if_missing=True)
REPLAY_VOL = modal.Volume.from_name("qwen-replay", create_if_missing=True)
VOLUMES = {"/root/.cache/huggingface": HF_VOL, "/root/.cache/vllm": VLLM_VOL, "/data": REPLAY_VOL}

QWEN_SERVE = ["--language-model-only", "--reasoning-parser", "qwen3",
              "--enable-auto-tool-choice", "--tool-call-parser", "{parser}"]  # {parser} = --parser
QWEN_MTP = '{"method":"mtp","num_speculative_tokens":3}'
NGRAM = '{"method":"ngram_gpu","num_speculative_tokens":4,"prompt_lookup_max":5,"prompt_lookup_min":2}'  # any preset
PRESETS = {
    "qwen38": {
        "repo": "Qwen/Qwen3.8-27B-FP8", "revision": "017b9c7af6b5689d5dd426a76e0bc077eb5ca20a", "gpu": "A100-80GB",
        "serve_args": QWEN_SERVE, "spec": QWEN_MTP, "extra_repos": [],
        "template_kwargs": {"preserve_thinking": False}, "effort": True,
    },
    "gemma31": {
        "repo": "RedHatAI/gemma-4-31B-it-FP8-dynamic", "revision": "d4ab4f579dd3516f97d8a6a4c98d0653480bad15",
        "gpu": "A100-80GB",
        "serve_args": ["--language-model-only", "--reasoning-parser", "gemma4", "--enable-auto-tool-choice",
                       "--tool-call-parser", "gemma4", "--chat-template", GEMMA_TEMPLATE],
        "spec": '{"model":"google/gemma-4-31B-it-assistant","revision":"627c5ec1458b9086b841a91e0512fd31fd2fbbf1",'
                '"num_speculative_tokens":4}',
        "extra_repos": [("google/gemma-4-31B-it-assistant", "627c5ec1458b9086b841a91e0512fd31fd2fbbf1")],
        "template_kwargs": {"enable_thinking": True}, "effort": False, "top_k": 64,
    },
    "tiny": {
        "repo": "Qwen/Qwen3.5-0.8B", "revision": None, "gpu": "L4",
        "serve_args": QWEN_SERVE, "spec": QWEN_MTP, "extra_repos": [],
        "template_kwargs": {"preserve_thinking": False}, "effort": True,
    },
    # Mistral format: Mistral tool-call ids must be 9 alphanumerics, so history ids are remapped (mistral_ids).
    # Effort is "none" or "high" only, so it is fixed and ignores recorded/worker effort.
    "leanstral": {
        "repo": "mistralai/Leanstral-1.5-119B-A6B", "revision": "81592da95d94ab0439bfce16df1d55b402e598b6",
        "gpu": "A100-80GB:2",
        "serve_args": ["--tensor-parallel-size", "2", "--tokenizer-mode", "mistral", "--config-format", "mistral",
                       "--load-format", "mistral", "--attention-backend", "TRITON_MLA", "--enable-auto-tool-choice",
                       "--tool-call-parser", "mistral", "--reasoning-parser", "mistral",
                       "--limit-mm-per-prompt", '{"image":0}'],
        "spec": None, "extra_repos": [], "template_kwargs": {}, "effort": True, "fixed_effort": "high",
        "top_k": None, "top_p": None, "mistral_ids": True,
    },
}
BASE = "http://127.0.0.1:8000"
CU13_LIB = "/usr/local/lib/python3.12/site-packages/nvidia/cu13/lib"
MAX_LEN = 131072  # recorded turns run to ~100K tokens; the tiny dry run must accept them too
SPEC_LOG = re.compile(r"SpecDecoding|acceptance", re.I)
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
MISTRAL_KEYS = ("role", "content", "tool_calls", "tool_call_id", "name")  # mistral_common rejects anything else


def _mistral_id(call_id: str) -> str:
    return hashlib.sha1(call_id.encode()).hexdigest()[:9]  # same id -> same 9 chars in call and result


def _mistral_msg(m: dict) -> dict:
    m = {k: v for k, v in m.items() if k in MISTRAL_KEYS}
    if m.get("tool_calls"):
        m["content"] = m.get("content") or ""
        m["tool_calls"] = [{**c, "id": _mistral_id(c["id"])} for c in m["tool_calls"]]
    if m.get("tool_call_id"):
        m["tool_call_id"] = _mistral_id(m["tool_call_id"])
    return m


def _normalize(payload: dict, max_tokens: int, preset: str, effort_override: str = "") -> dict:
    cfg = PRESETS[preset]
    payload = dict(payload)
    completion_cap = payload.pop("max_completion_tokens", None)
    existing = payload.get("max_tokens") or completion_cap or max_tokens
    payload["max_tokens"] = min(existing, max_tokens)
    # Qwen accepts xhigh/medium/low only ("high" throws); carry over the recorded OpenRouter effort.
    recorded = payload.pop("reasoning_effort", None) or (payload.get("reasoning") or {}).get("effort")
    effort = effort_override or recorded
    if effort:
        effort = effort if effort in ("medium", "low") else "xhigh"
    effort = cfg.get("fixed_effort") or effort
    for key in DROP_KEYS:
        payload.pop(key, None)
    # Recorded history holds DeepSeek's OpenRouter `reasoning_details`; Qwen keeps no prior thinking anyway.
    payload["messages"] = [{k: v for k, v in m.items() if k != "reasoning_details"} for m in payload["messages"]]
    if cfg.get("mistral_ids"):
        payload["messages"] = [_mistral_msg(m) for m in payload["messages"]]
    payload.update(
        model="llm",
        stream=False,
        temperature=1.0,
        top_p=cfg.get("top_p", 0.95),
        top_k=cfg.get("top_k", 20),  # model-card sampling: Qwen 20, Gemma 64; None omits
        chat_template_kwargs=dict(cfg["template_kwargs"]),
    )
    for key in ("top_p", "top_k"):
        if payload[key] is None:
            del payload[key]
    if effort and cfg["effort"]:  # the Qwen template reads it as a template kwarg
        payload["reasoning_effort"] = effort
        payload["chat_template_kwargs"]["reasoning_effort"] = effort
    if cfg.get("mistral_ids"):  # mistral_common renders the prompt; vLLM rejects any chat_template kwargs
        del payload["chat_template_kwargs"]
    return payload


def _body(item: dict, max_tokens: int, preset: str, worker_effort: str) -> dict:
    # Only worker calls take the --worker-effort override; orchestrator calls keep their recorded effort.
    override = worker_effort if item.get("role") == "worker" else ""
    return _normalize(item["payload"], max_tokens, preset, override)


def _serve_cmd(preset: str, tool_parser: str, concurrency: int, spec: str, kv_fp8: bool) -> list:
    cfg = PRESETS[preset]
    cmd = ["vllm", "serve", cfg["repo"]]
    if cfg["revision"]:
        cmd += ["--revision", cfg["revision"]]
    cmd += [
        "--served-model-name", "llm", "--host", "127.0.0.1", "--port", "8000",
        "--max-model-len", str(MAX_LEN), "--gpu-memory-utilization", "0.92",
        "--enable-prefix-caching", "--async-scheduling", "--max-num-seqs", str(concurrency),
    ]
    cmd += [tool_parser if arg == "{parser}" else arg for arg in cfg["serve_args"]]
    if spec == "mtp":
        if cfg["spec"] is None:  # main() also rejects this; serve.py reaches here directly
            raise ValueError(f"preset {preset} has no MTP speculative config; use spec none or ngram")
        cmd += ["--speculative-config", cfg["spec"]]
    elif spec == "ngram":
        cmd += ["--speculative-config", NGRAM]
    if kv_fp8:
        cmd += ["--kv-cache-dtype", "fp8"]
    return cmd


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


def _launch(cmd, log, env):
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, env=env)
    tail: deque = deque(maxlen=80)
    pump = threading.Thread(target=_pump, args=(proc, log, tail), daemon=True)
    pump.start()
    return proc, pump, tail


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


def _run_batch(preset, payloads_json, tool_parser, max_tokens, concurrency, smoke_only,
               spec, kv_fp8, worker_effort, label) -> str:
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime()) + f"-{preset}" + (f"-{label}" if label else "")
    out = Path("/data") / stamp
    out.mkdir(parents=True)
    started = time.time()
    log = open(out / "vllm.log", "w")
    # Boot thrift: weights are already cached, skip the FlashInfer sampler JIT build (~2 min a boot),
    # and keep Triton's kernels on the cache volume so later boots on the same GPU reuse them.
    env = os.environ | {"HF_HUB_OFFLINE": "1", "VLLM_USE_FLASHINFER_SAMPLER": "0",
                        "TRITON_CACHE_DIR": "/root/.cache/vllm/triton",
                        # vLLM 0.32's torch is cu13; NVRTC JIT kernels (Humming, used for Gemma's FP8 on Ampere)
                        # need the cu13 builtins that pip installs here, which the CUDA 12.9 base image never adds.
                        "LD_LIBRARY_PATH": CU13_LIB + ":" + os.environ.get("LD_LIBRARY_PATH", "")}
    proc, pump, tail = _launch(_serve_cmd(preset, tool_parser, concurrency, spec, kv_fp8), log, env)
    fallback = {}
    try:
        try:
            boot_s = _wait_healthy(proc, pump, tail)
        except RuntimeError:
            if not kv_fp8 or proc.poll() is None:
                raise
            print("vllm exited during boot with --kv-cache-dtype fp8; relaunching once without it")
            pump.join(timeout=30)
            log.write("\n--- relaunch without --kv-cache-dtype fp8 ---\n")
            fallback = {"kv_fp8_fallback": True, "kv_fp8_error": list(tail)[-15:]}
            kv_fp8 = False
            proc, pump, tail = _launch(_serve_cmd(preset, tool_parser, concurrency, spec, False), log, env)
            boot_s = _wait_healthy(proc, pump, tail)
        smoke = _send("smoke", _normalize(
            {"messages": [{"role": "user", "content": SMOKE_MESSAGE}], "tools": [SMOKE_TOOL]}, 2048, preset))
        smoke_ok = _has_tool_calls(smoke)
        records, batch_s = [smoke], 0.0
        if smoke_ok and not smoke_only:
            items = json.loads(payloads_json)
            t0 = time.time()
            with ThreadPoolExecutor(max_workers=concurrency) as pool:
                records += list(pool.map(
                    lambda item: _send(item["id"], _body(item, max_tokens, preset, worker_effort)), items))
            batch_s = time.time() - t0
        done = records[1:]
        completion = sum((r["usage"] or {}).get("completion_tokens", 0) for r in done)
        lines = (out / "vllm.log").read_text().splitlines()
        summary = {
            "preset": preset, "parser": tool_parser, "spec": spec, "kv_fp8": kv_fp8,
            "worker_effort": worker_effort, "label": label, "stamp": stamp, "max_tokens": max_tokens,
            "concurrency": concurrency, "smoke_ok": smoke_ok, "boot_s": boot_s,
            "batch_s": round(batch_s, 1), "total_s": round(time.time() - started, 1),
            "n_items": len(done), "n_ok": sum(1 for r in done if r["status"] == 200),
            "n_tool_calls": sum(_has_tool_calls(r) for r in done), "completion_tokens": completion,
            "tokens_per_s": round(completion / batch_s, 2) if batch_s else 0.0,
            "spec_metrics": [line for line in lines if SPEC_LOG.search(line)][-3:],
            "kv_cache_line": next((line for line in lines if "GPU KV cache size" in line), None),
            **fallback,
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
def batch_a100(preset, payloads_json, tool_parser="qwen3_coder", max_tokens=16384, concurrency=8, smoke_only=False,
               spec="none", kv_fp8=False, worker_effort="", label="") -> str:
    return _run_batch(preset, payloads_json, tool_parser, max_tokens, concurrency, smoke_only,
                      spec, kv_fp8, worker_effort, label)


@APP.function(image=IMAGE, gpu="A100-80GB:2", timeout=90 * 60, volumes=VOLUMES)
def batch_a100x2(preset, payloads_json, tool_parser="qwen3_coder", max_tokens=16384, concurrency=8, smoke_only=False,
                 spec="none", kv_fp8=False, worker_effort="", label="") -> str:
    return _run_batch(preset, payloads_json, tool_parser, max_tokens, concurrency, smoke_only,
                      spec, kv_fp8, worker_effort, label)


@APP.function(image=IMAGE, gpu="L4", timeout=20 * 60, volumes=VOLUMES)
def batch_l4(preset, payloads_json, tool_parser="qwen3_coder", max_tokens=16384, concurrency=8, smoke_only=False,
             spec="none", kv_fp8=False, worker_effort="", label="") -> str:
    return _run_batch(preset, payloads_json, tool_parser, max_tokens, concurrency, smoke_only,
                      spec, kv_fp8, worker_effort, label)


@APP.function(image=IMAGE, timeout=60 * 60, volumes={"/root/.cache/huggingface": HF_VOL})
def download(preset: str) -> None:
    from huggingface_hub import snapshot_download

    cfg = PRESETS[preset]
    for repo, revision in [(cfg["repo"], cfg["revision"]), *cfg["extra_repos"]]:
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
    spec: str = "none",
    kv_fp8: bool = False,
    worker_effort: str = "",
    label: str = "",
):
    if preset not in PRESETS:
        raise SystemExit(f"unknown preset {preset}; choose from {sorted(PRESETS)}")
    if spec not in ("none", "mtp", "ngram"):
        raise SystemExit(f"unknown spec {spec}; choose none, mtp or ngram")
    if spec == "mtp" and PRESETS[preset]["spec"] is None:
        raise SystemExit(f"preset {preset} has no MTP speculative config; run it with --spec none")
    if worker_effort not in ("", "low", "medium", "xhigh"):
        raise SystemExit(f"unknown worker effort {worker_effort}; choose low, medium or xhigh")
    if download_only:
        download.remote(preset)
        print(f"downloaded {preset}")
        return
    run = {"A100-80GB": batch_a100, "A100-80GB:2": batch_a100x2, "L4": batch_l4}[PRESETS[preset]["gpu"]]
    stamp = run.remote(preset, Path(payloads).read_text(), parser, max_tokens, concurrency, smoke_only,
                       spec, kv_fp8, worker_effort, label)
    print(f"stamp: {stamp}")
    print(f"fetch: modal volume get qwen-replay {stamp} runs/qwen-replay/")
