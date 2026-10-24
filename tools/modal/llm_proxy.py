"""Tiny pass-through in front of vLLM (runs inside the Modal container, see serve.py); streamed replies pass untouched.

mistral: mistral_common rejects extra fields Pi echoes on history messages (reasoning, reasoning_content,
reasoning_details, content arrays), so chat requests are cut down to the fields it accepts, as qwen_batch.py does.
qwen: the Qwen3.8 template reads the effort as a template kwarg, so the request's reasoning_effort is mirrored into
chat_template_kwargs (what qwen_batch.py sends).
Usage: python -m llm_proxy <mistral|qwen> <listen_port> <upstream_port>
"""

import hashlib
import json
import sys
import time

KEEP = ("role", "content", "tool_calls", "tool_call_id", "name")  # mistral_common's message fields


def _text(content):
    if isinstance(content, list):
        return "".join(part.get("text", "") for part in content if isinstance(part, dict))
    return content


def _mid(call_id: str) -> str:
    # Mistral tool-call ids are 9 alphanumerics; the same id maps to the same 9 chars in the call and its result.
    return call_id if len(call_id) == 9 and call_id.isalnum() else hashlib.sha1(call_id.encode()).hexdigest()[:9]


def clean_message(message: dict) -> dict:
    message = {k: v for k, v in message.items() if k in KEEP}
    if "content" in message:
        message["content"] = _text(message["content"])
    if message.get("tool_calls"):
        message["content"] = message.get("content") or ""
        message["tool_calls"] = [{**c, "id": _mid(c["id"])} for c in message["tool_calls"]]
    if message.get("tool_call_id"):
        message["tool_call_id"] = _mid(message["tool_call_id"])
    return message


def clean_request(body: bytes, mode: str) -> bytes:
    try:
        data = json.loads(body)
        if mode == "mistral":
            data["messages"] = [clean_message(m) for m in data["messages"]]
            data.pop("chat_template_kwargs", None)  # vLLM 400s on template kwargs in Mistral tokenizer mode
        elif data.get("reasoning_effort"):
            data["chat_template_kwargs"] = {"preserve_thinking": False, "reasoning_effort": data["reasoning_effort"]}
        return json.dumps(data).encode()
    except (ValueError, KeyError, TypeError):
        return body


def serve(mode: str, listen: int, upstream: int) -> None:
    import httpx
    import uvicorn
    from fastapi import FastAPI, Request
    from fastapi.responses import StreamingResponse
    from starlette.background import BackgroundTask

    base = f"http://127.0.0.1:{upstream}"
    while True:  # open the public port only once vLLM is up, so Modal's readiness check means "ready"
        try:
            if httpx.get(base + "/health", timeout=5).status_code == 200:
                break
        except httpx.HTTPError:
            pass
        time.sleep(2)
    client = httpx.AsyncClient(base_url=base, timeout=None)
    app = FastAPI()
    skip = {"host", "content-length", "transfer-encoding", "connection"}

    @app.api_route("/{path:path}", methods=["GET", "POST", "DELETE", "OPTIONS"])
    async def forward(path: str, request: Request):
        body = await request.body()
        if path.rstrip("/") == "v1/chat/completions":
            body = clean_request(body, mode)
        headers = {k: v for k, v in request.headers.items() if k.lower() not in skip}
        upstream_request = client.build_request(
            request.method, "/" + path, content=body, headers=headers, params=request.query_params
        )
        response = await client.send(upstream_request, stream=True)
        return StreamingResponse(
            response.aiter_raw(),
            status_code=response.status_code,
            headers={k: v for k, v in response.headers.items() if k.lower() not in skip},
            background=BackgroundTask(response.aclose),
        )

    uvicorn.run(app, host="0.0.0.0", port=listen, log_level="warning")


if __name__ == "__main__":
    serve(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
