import json

import httpx

from app.services import ai

provider = ai.resolve_provider()
messages = [
    {"role": "system", "content": "只输出 JSON。"},
    {"role": "user", "content": '返回 {"ok": true}，不要解释。'},
]

def run(label: str, extra: dict | None = None) -> None:
    payload = {
        "model": provider.model,
        "messages": messages,
        "max_tokens": 200,
        "temperature": 0,
        **(extra or {}),
    }
    with httpx.Client(timeout=60) as client:
        response = client.post(
            f"{provider.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {provider.api_key}", "Content-Type": "application/json"},
            json=payload,
        )
    try:
        data = response.json()
        message = data.get("choices", [{}])[0].get("message", {})
        print(
            json.dumps(
                {
                    "label": label,
                    "status": response.status_code,
                    "message_keys": sorted(message.keys()),
                    "content": message.get("content"),
                    "reasoning_content": message.get("reasoning_content"),
                    "finish_reason": data.get("choices", [{}])[0].get("finish_reason"),
                    "usage": data.get("usage"),
                    "error": data.get("error") if response.status_code >= 400 else None,
                },
                ensure_ascii=False,
            )
        )
    except Exception:
        print(label, response.status_code, response.text[:500])


run("normal")
run("thinking_off", {"chat_template_kwargs": {"enable_thinking": False}})
run("thinking_off_800", {"chat_template_kwargs": {"enable_thinking": False}, "max_tokens": 800})
