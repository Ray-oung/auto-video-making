"""素材库：materials/ 目录 + materials.csv 元数据表。"""
from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any
from datetime import datetime

from config import BASE_DIR

MATERIALS_DIR = BASE_DIR / "materials"
CSV_PATH = BASE_DIR / "materials.csv"
FIELDS = [
    "id",
    "path",
    "type",
    "product_line",
    "scene",
    "language",
    "tags",
    "description",
    "updated_at",
]


def ensure_structure() -> None:
    for sub in ("videos", "images", "docs", "audio"):
        (MATERIALS_DIR / sub).mkdir(parents=True, exist_ok=True)
    if not CSV_PATH.exists():
        with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()


def _normalize_tags(tags: str | list[str]) -> str:
    if isinstance(tags, list):
        tags = ",".join(tags)
    parts = [t.strip() for t in tags.replace("，", ",").split(",") if t.strip()]
    return ",".join(sorted(set(parts)))


def add_material(
    path: str,
    mtype: str,
    product_line: str = "",
    scene: str = "",
    language: str = "zh",
    tags: str = "",
    description: str = "",
) -> dict[str, Any]:
    ensure_structure()
    rows = list_materials()
    existing_ids = {r["id"] for r in rows}
    n = 1
    while f"m{n:04d}" in existing_ids:
        n += 1
    row = {
        "id": f"m{n:04d}",
        "path": path,
        "type": mtype,
        "product_line": product_line,
        "scene": scene,
        "language": language,
        "tags": _normalize_tags(tags),
        "description": description.strip(),
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    with CSV_PATH.open("a", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writerow(row)
    return row


def list_materials() -> list[dict[str, str]]:
    if not CSV_PATH.exists():
        return []
    with CSV_PATH.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def search_materials(keyword: str = "") -> list[dict[str, str]]:
    rows = list_materials()
    kw = keyword.strip().lower()
    if not kw:
        return rows
    result = []
    for r in rows:
        haystack = " ".join(
            [
                r.get("product_line", ""),
                r.get("scene", ""),
                r.get("tags", ""),
                r.get("description", ""),
                r.get("path", ""),
            ]
        ).lower()
        if kw in haystack or re.search(re.escape(kw), haystack):
            result.append(r)
    return result
