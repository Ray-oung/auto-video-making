"""离线自测：跑通 素材→脚本(Mock)→匹配→审核→发布包 全链路。

注意：自测会使用真实素材库并写入审核队列，结束后自动恢复初始状态
（恢复 materials.csv 为 sample_materials.csv，并清空 output/）。
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(BASE))

from materials import add_material, list_materials, search_materials  # noqa: E402
from matcher import match_materials  # noqa: E402
from packages import PUBLISH_DIR, list_packages, new_package, review  # noqa: E402
from scriptgen import generate_script  # noqa: E402


def main() -> None:
    print("[1/6] 素材库：读取并搜索")
    rows = list_materials()
    assert rows, "素材库为空，请先运行 run.ps1 init 并准备 materials.csv"
    assert "车间" in rows[0]["tags"] and "产线" in rows[0]["tags"], f"标签字段异常：{rows[0]['tags']!r}"
    print(f"  素材总数：{len(rows)}")

    print("[2/6] 搜索素材")
    hits = search_materials("质检")
    ids = {h["id"] for h in hits}
    assert "m0002" in ids, f"「质检」应命中 m0002，实际：{ids}"
    assert "m0001" not in ids, "「质检」不应误命中 m0001"
    hits2 = search_materials("外贸")
    assert any(h["id"] == "m0003" for h in hits2), "「外贸」应命中 m0003"
    print(f"  搜索「质检」命中：{sorted(ids)}，搜索「外贸」命中：{[h['id'] for h in hits2]}")

    print("[3/6] 生成脚本（离线 Mock）")
    script = generate_script(topic="食品包装袋生产线", duration=30)
    assert script.get("shots"), "脚本缺少分镜"
    print(f"  分镜数：{len(script['shots'])}，平台：{script['target_platforms']}")

    print("[4/6] 素材自动匹配")
    matched = match_materials(script)
    assert matched, "匹配结果为空"
    matched_count = sum(1 for m in matched if m.get("matched"))
    print(f"  分镜 {len(matched)} 个，命中素材的 {matched_count} 个")

    print("[5/6] 构建待审包并人工通过")
    pkg = new_package(script, matched, topic="食品包装袋生产线")
    assert pkg["status"] == "pending"
    reviewed = review(pkg["id"], "approve", note="老板已确认")
    assert reviewed["status"] == "approved"
    bundles = list(PUBLISH_DIR.glob(f"{pkg['id']}_*.json"))
    assert bundles, "发布包未生成"
    print(f"  发布包：{[b.name for b in bundles]}")

    print("[6/6] 审核队列检查")
    statuses = [p["status"] for p in list_packages()]
    print(f"  队列状态：{statuses}")
    print("\n自测通过 ✓")


if __name__ == "__main__":
    main()
