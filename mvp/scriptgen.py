"""脚本生成：真实 LLM 调用 + 离线 Mock 兜底。输出结构化分镜脚本 JSON。"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from config import BASE_DIR, llm_configured
from llm import chat

OUT_DIR = BASE_DIR / "output" / "scripts"

SYSTEM_PROMPT = (
    "你是工厂企业的短视频编导。你只输出合法的 JSON，不要输出 Markdown 代码块或任何解释。"
    "JSON 结构如下：\n"
    "{\n"
    '  "title": "视频主标题",\n'
    '  "duration_sec": 30,\n'
    '  "target_platforms": ["douyin", "bilibili", "wechat"],\n'
    '  "per_platform": {\n'
    '    "douyin": {"title": "...", "hashtags": ["#...", "#..."], "description": "..."},\n'
    '    "bilibili": {"title": "...", "hashtags": ["..."], "description": "..."},\n'
    '    "wechat": {"title": "...", "hashtags": ["..."], "description": "..."}\n'
    "  },\n"
    '  "shots": [\n'
    "    {\n"
    '      "seq": 1,\n'
    '      "visual": "画面描述（含镜头运动/景别）",\n'
    '      "narration": "口播词（该镜头时长内的解说）",\n'
    '      "subtitle": "字幕文案",\n'
    '      "material_tags": ["车间", "产线", "质检"],\n'
    '      "duration_sec": 5\n'
    "    }\n"
    "  ]\n"
    "}\n"
    "要求：material_tags 用 2~6 个中文标签描述该镜头需要的画面；口播词口语化、有钩子；"
    "per_platform 中每个平台的标题/话题/简介都要单独编写，风格贴合该平台。"
)


def build_prompt(
    topic: str,
    product: str = "",
    audience: str = "",
    selling_points: str = "",
    duration: int = 30,
    platforms: list[str] | None = None,
    tone: str = "专业可信、有工厂实感",
) -> str:
    platforms = platforms or ["douyin", "bilibili", "wechat"]
    return (
        f"视频主题：{topic}\n"
        f"产品/业务：{product or '（待补充，用主题推断）'}\n"
        f"目标受众：{audience or '（待补充）'}\n"
        f"核心卖点：{selling_points or '（待补充，用主题推断）'}\n"
        f"时长：{duration} 秒\n"
        f"目标平台：{', '.join(platforms)}\n"
        f"风格：{tone}\n"
        "请生成完整脚本 JSON。"
    )


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            return json.loads(m.group(0))
        raise ValueError(f"LLM 输出不是合法 JSON：{text[:300]}")


def mock_script(
    topic: str,
    duration: int = 30,
    platforms: list[str] | None = None,
) -> dict[str, Any]:
    """离线演示脚本：结构完整，内容为占位，等配置 LLM 后由真实生成替换。"""
    platforms = platforms or ["douyin", "bilibili", "wechat"]
    seg = max(1, duration // 5)
    shots = [
        {
            "seq": i + 1,
            "visual": f"【第{i + 1}镜】主题「{topic}」相关画面（占位：请配置 LLM 后重新生成）",
            "narration": f"这是第{i + 1}句口播（占位文案）。",
            "subtitle": f"口播{i + 1}",
            "material_tags": ["车间", "产线", "质检", "出货"][: (i % 4) + 1],
            "duration_sec": seg,
        }
        for i in range(5)
    ]
    return {
        "title": f"{topic}（演示脚本）",
        "duration_sec": duration,
        "target_platforms": platforms,
        "per_platform": {
            "douyin": {"title": f"{topic}，工厂实拍告诉你真相", "hashtags": ["#工厂实拍", "#制造业"], "description": "一条视频看懂生产过程。"},
            "bilibili": {"title": f"{topic} | 走进工厂流水线", "hashtags": ["#制造业", "#工厂"], "description": "从原料到出货，全程实拍。"},
            "wechat": {"title": f"{topic}，为什么客户都选我们", "hashtags": ["#工厂", "#源头厂家"], "description": "欢迎实地考察。"},
        },
        "shots": shots,
        "_mock": True,
        "_generated_at": datetime.now().isoformat(timespec="seconds"),
    }


def generate_script(
    topic: str,
    product: str = "",
    audience: str = "",
    selling_points: str = "",
    duration: int = 30,
    platforms: list[str] | None = None,
    tone: str = "专业可信、有工厂实感",
) -> dict[str, Any]:
    if not llm_configured():
        script = mock_script(topic, duration, platforms)
    else:
        prompt = build_prompt(topic, product, audience, selling_points, duration, platforms, tone)
        raw = chat(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ]
        )
        script = _extract_json(raw)
        script["_generated_at"] = datetime.now().isoformat(timespec="seconds")
        script["_mock"] = False
    return script


def save_script(script: dict[str, Any], topic: str) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r'[\\/:*?"<>|]+', "_", topic).strip() or "script"
    path = OUT_DIR / f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{safe}.json"
    path.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_script(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
