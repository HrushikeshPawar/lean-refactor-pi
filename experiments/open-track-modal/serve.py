"""Self-hosted OpenAI-compatible vLLM endpoints on Modal for live harness tests (models.yaml `modal-*` providers).

Owner commands (from the repo root; the secret holds the bearer key the harness sends as MODAL_LLM_KEY):
  modal secret create lean-llm-key LLM_API_KEY=<key>
  modal deploy experiments/open-track-modal/serve.py
  LEANSTRAL_SPEC=ngram modal deploy experiments/open-track-modal/serve.py::APP   # spec is read locally at deploy, then baked in
  modal app stop lean-llm-serve          # when the tests are done; containers also scale down after 5 idle minutes
Deployed URLs follow https://<workspace>--<app>-<function>.modal.run (Modal web-endpoint rule; confirm in the deploy output):
  https://<modal-workspace>--lean-llm-serve-leanstral.us-east.modal.run   (2xA100-80GB, Leanstral 1.5, via llm_proxy)
  https://<modal-workspace>--lean-llm-serve-qwen38.us-east.modal.run      (1xA100-80GB, Qwen3.8-27B-FP8, MTP, via llm_proxy)
Smoke: curl -H "Authorization: Bearer $KEY" <url>/v1/models. A cold start loads weights from the volumes (minutes).
"""

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # `modal deploy experiments/open-track-modal/serve.py` runs from the repo root

import modal
from qwen_batch import CU13_LIB, HF_VOL, IMAGE, VLLM_VOL, _serve_cmd

APP = modal.App("lean-llm-serve")
# Deploy-time spec choice. modal deploy imports this file locally (sees the shell env) and again in the container
# (no shell env there), so the values are baked into the image with .env(); the container then reads the same values.
LEANSTRAL_SPEC = os.environ.get("LEANSTRAL_SPEC", "none")  # Leanstral has no MTP head: none or ngram
QWEN_SPEC = os.environ.get("QWEN_SPEC", "mtp")
if LEANSTRAL_SPEC not in ("none", "ngram") or QWEN_SPEC not in ("none", "mtp", "ngram"):
    raise SystemExit(f"bad spec: LEANSTRAL_SPEC={LEANSTRAL_SPEC} QWEN_SPEC={QWEN_SPEC}")
SERVE_IMAGE = (IMAGE.env({"LEANSTRAL_SPEC": LEANSTRAL_SPEC, "QWEN_SPEC": QWEN_SPEC})
               .add_local_python_source("qwen_batch", "llm_proxy"))  # .env before the local-source mount
VOLUMES = {"/root/.cache/huggingface": HF_VOL, "/root/.cache/vllm": VLLM_VOL}
SECRETS = [modal.Secret.from_name("lean-llm-key")]  # LLM_API_KEY
PORT = 8000
UPSTREAM = 8001  # vLLM here, llm_proxy (request clean-up) on PORT


def _start(preset: str, spec: str, mode: str) -> None:
    cmd = _serve_cmd(preset, "qwen3_coder", 8, spec, False)
    cmd[cmd.index("--port") + 1] = str(UPSTREAM)  # host stays 127.0.0.1: only the proxy is public
    cmd += ["--api-key", os.environ["LLM_API_KEY"]]
    # Same boot thrift as qwen_batch: cached weights offline, no FlashInfer sampler JIT, Triton cache on the volume.
    env = os.environ | {"HF_HUB_OFFLINE": "1", "VLLM_USE_FLASHINFER_SAMPLER": "0",
                        "TRITON_CACHE_DIR": "/root/.cache/vllm/triton",
                        "LD_LIBRARY_PATH": CU13_LIB + ":" + os.environ.get("LD_LIBRARY_PATH", "")}
    subprocess.Popen(cmd, env=env)
    subprocess.Popen([sys.executable, "-m", "llm_proxy", mode, str(PORT), str(UPSTREAM)])


COMMON = dict(image=SERVE_IMAGE, volumes=VOLUMES, secrets=SECRETS, min_containers=0, max_containers=1,
              scaledown_window=5 * 60, timeout=60 * 60)


@APP.function(gpu="A100-80GB:2", **COMMON)
@modal.concurrent(max_inputs=32)
@modal.web_server(port=PORT, startup_timeout=20 * 60)
def leanstral() -> None:
    _start("leanstral", LEANSTRAL_SPEC, mode="mistral")


@APP.function(gpu="A100-80GB", **COMMON)
@modal.concurrent(max_inputs=32)
@modal.web_server(port=PORT, startup_timeout=20 * 60)
def qwen38() -> None:
    _start("qwen38", QWEN_SPEC, mode="qwen")
