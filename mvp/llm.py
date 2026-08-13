"""OpenAI 兼容 LLM 调用（DeepSeek / 豆包 / 通义 / OpenAI）。仅标准库。"""
from __future__ import annotations

import json
import urllib.request
import urllib.error

from config import get


def chat(messages: list[dict[str, str]], temperature: float = 0.7) -> str:
    base_url = get("LLM_BASE_URL", "https://api.deepseek.com/v1").rstrip("/")
    api_key = get("LLM_API_KEY")
    model = get("LLM_MODEL", "deepseek-chat")
    if not api_key:
        raise RuntimeError("未配置 LLM_API_KEY，请填写 mvp/.env（可参考 .env.example）")

    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "stream": False,
    }
    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"LLM 调用失败 HTTP {e.code}: {body[:500]}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"LLM 网络错误: {e}") from e

    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as e:
        raise RuntimeError(f"LLM 返回格式异常: {json.dumps(data, ensure_ascii=False)[:500]}") from e
