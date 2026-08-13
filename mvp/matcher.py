"""素材自动匹配：按脚本分镜的 material_tags 对素材打分排序。"""
from __future__ import annotations

import re
from typing import Any

from materials import list_materials


def _tokenize(text: str) -> set[str]:
    text = text.lower()
    # 中文按单字+双字词组拆，英文按词拆，尽量宽松召回
    tokens: set[str] = set()
    cjk = re.findall(r"[\u4e00-\u9fff]+", text)
    for seg in cjk:
        for ch in seg:
            tokens.add(ch)
        if len(seg) >= 2:
            for i in range(len(seg) - 1):
                tokens.add(seg[i : i + 2])
    tokens.update(re.findall(r"[a-z0-9]+", text))
    return tokens


def score_material(mat: dict[str, str], query_tokens: set[str]) -> float:
    tags_text = mat.get("tags", "")
    desc_text = mat.get("description", "")
    product_line = mat.get("product_line", "")
    scene = mat.get("scene", "")
    hay_tokens = _tokenize(f"{tags_text} {desc_text} {product_line} {scene}")
    # 标签命中权重更高
    tag_tokens = _tokenize(tags_text)
    score = 0.0
    for t in query_tokens:
        if t in tag_tokens:
            score += 2.0
        elif t in hay_tokens:
            score += 1.0
    return score


def match_materials(
    script: dict[str, Any],
    top_k: int = 3,
    min_score: float = 0.5,
) -> list[dict[str, Any]]:
    """返回 [{seq, visual, narration, candidates: [{material, score}]}]"""
    mats = list_materials()
    result = []
    for shot in script.get("shots", []):
        tags = shot.get("material_tags") or []
        query = _tokenize(" ".join(tags))
        if not query:
            query = _tokenize(shot.get("visual", ""))
        scored = []
        for mat in mats:
            s = score_material(mat, query)
            if s >= min_score:
                scored.append({"material": mat, "score": round(s, 2)})
        scored.sort(key=lambda x: x["score"], reverse=True)
        result.append(
            {
                "seq": shot.get("seq"),
                "visual": shot.get("visual"),
                "narration": shot.get("narration"),
                "candidates": scored[:top_k],
                "matched": bool(scored),
            }
        )
    return result
