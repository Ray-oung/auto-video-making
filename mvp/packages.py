"""审核队列：待审 → approve/reject → 发布包落盘。"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from config import BASE_DIR

REVIEW_DIR = BASE_DIR / "output" / "review"
PUBLISH_DIR = BASE_DIR / "output" / "publish_ready"
QUEUE_PATH = REVIEW_DIR / "review_packages.json"


def ensure_dirs() -> None:
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    PUBLISH_DIR.mkdir(parents=True, exist_ok=True)


def _load_queue() -> list[dict[str, Any]]:
    ensure_dirs()
    if not QUEUE_PATH.exists():
        return []
    return json.loads(QUEUE_PATH.read_text(encoding="utf-8"))


def _save_queue(queue: list[dict[str, Any]]) -> None:
    ensure_dirs()
    QUEUE_PATH.write_text(json.dumps(queue, ensure_ascii=False, indent=2), encoding="utf-8")


def new_package(
    script: dict[str, Any],
    matched: list[dict[str, Any]],
    topic: str = "",
) -> dict[str, Any]:
    ensure_dirs()
    queue = _load_queue()
    pkg_id = f"pkg-{datetime.now().strftime('%Y%m%d%H%M%S')}-{len(queue) + 1}"
    pkg = {
        "id": pkg_id,
        "status": "pending",
        "topic": topic or script.get("title", ""),
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "script": script,
        "matched_materials": matched,
        "review_note": "",
    }
    queue.append(pkg)
    _save_queue(queue)
    return pkg


def list_packages(status: str = "") -> list[dict[str, Any]]:
    queue = _load_queue()
    if status:
        queue = [p for p in queue if p.get("status") == status]
    return queue


def get_package(pkg_id: str) -> dict[str, Any] | None:
    for p in _load_queue():
        if p.get("id") == pkg_id:
            return p
    return None


def _safe_name(text: str) -> str:
    return re.sub(r"[\\/:*?\"<>|]+", "_", text).strip()[:60] or "pkg"


def review(pkg_id: str, action: str, note: str = "") -> dict[str, Any]:
    queue = _load_queue()
    for p in queue:
        if p.get("id") != pkg_id:
            continue
        if action == "approve":
            p["status"] = "approved"
            p["reviewed_at"] = datetime.now().isoformat(timespec="seconds")
            p["review_note"] = note
            _write_publish_bundle(p)
        elif action == "reject":
            p["status"] = "rejected"
            p["reviewed_at"] = datetime.now().isoformat(timespec="seconds")
            p["review_note"] = note
        else:
            raise ValueError(f"未知操作：{action}，仅支持 approve/reject")
        _save_queue(queue)
        return p
    raise KeyError(f"未找到包：{pkg_id}")


def _write_publish_bundle(pkg: dict[str, Any]) -> None:
    """审核通过后，把每个平台要发布的内容写成一个 JSON（供上传器/n8n 消费）。"""
    ensure_dirs()
    script = pkg.get("script", {})
    platforms = script.get("per_platform", {})
    for platform, meta in platforms.items():
        bundle = {
            "package_id": pkg["id"],
            "platform": platform,
            "approved_at": pkg.get("reviewed_at"),
            "video_file": "",  # 后续由视频生成步骤回填
            "cover_file": "",  # 后续回填
            "title": meta.get("title", ""),
            "description": meta.get("description", ""),
            "hashtags": meta.get("hashtags", []),
            "subtitle_file": "",  # 后续回填（字幕 SRT）
            "materials": pkg.get("matched_materials", []),
        }
        name = f"{pkg['id']}_{platform}.json"
        (PUBLISH_DIR / name).write_text(
            json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8"
        )
