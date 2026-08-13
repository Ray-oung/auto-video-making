"""命令行入口。用法：python mvp/cli.py --help"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from materials import add_material, ensure_structure, list_materials, search_materials
from matcher import match_materials
from packages import list_packages, new_package, review
from publisher_sau import PUBLISH_DIR, PublishConfig, list_bundles, publish_all, publish_bundle, tag_video
from scriptgen import generate_script, load_script, save_script


def _print(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def cmd_init(_: argparse.Namespace) -> None:
    ensure_structure()
    print("素材库结构已就绪：mvp/materials/{videos,images,docs,audio} + mvp/materials.csv")


def cmd_add(a: argparse.Namespace) -> None:
    row = add_material(
        path=a.path,
        mtype=a.type,
        product_line=a.product_line,
        scene=a.scene,
        language=a.language,
        tags=a.tags,
        description=a.description,
    )
    print(f"已添加素材 {row['id']}：{row['path']}")


def cmd_list(_: argparse.Namespace) -> None:
    rows = list_materials()
    if not rows:
        print("素材库为空。先用 init 初始化，再用 add 添加素材。")
        return
    for r in rows:
        print(f"{r['id']}\t{r['type']}\t{r['product_line']}\t{r['tags']}\t{r['path']}")


def cmd_search(a: argparse.Namespace) -> None:
    rows = search_materials(a.keyword)
    if not rows:
        print(f"没有匹配「{a.keyword}」的素材")
        return
    for r in rows:
        print(f"{r['id']}\t{r['type']}\t{r['tags']}\t{r['description'][:40]}\t{r['path']}")


def cmd_gen_script(a: argparse.Namespace) -> None:
    script = generate_script(
        topic=a.topic,
        product=a.product,
        audience=a.audience,
        selling_points=a.selling_points,
        duration=a.duration,
        platforms=a.platforms,
        tone=a.tone,
    )
    path = save_script(script, a.topic)
    print(f"脚本已生成：{path}")
    if script.get("_mock"):
        print("提示：当前未配置 LLM_API_KEY，输出为离线演示脚本。配置后会自动调用真实大模型。")


def cmd_build(a: argparse.Namespace) -> None:
    if a.script:
        script = load_script(a.script)
        topic = script.get("title", "")
    elif a.topic:
        script = generate_script(topic=a.topic, duration=a.duration, platforms=a.platforms)
        topic = a.topic
    else:
        raise SystemExit("build 需要 --script <文件> 或 --topic <主题>")
    matched = match_materials(script)
    pkg = new_package(script, matched, topic=topic)
    print(f"待审包已创建：{pkg['id']}（状态：pending）")
    missing = sum(1 for m in matched if not m["matched"])
    if missing:
        print(f"提示：有 {missing} 个分镜没有匹配到素材，可在素材库补素材或后续用 AI 生成画面。")


def cmd_packages(a: argparse.Namespace) -> None:
    for p in list_packages(a.status or ""):
        _print(
            {
                "id": p["id"],
                "status": p["status"],
                "topic": p["topic"],
                "created_at": p["created_at"],
                "shots": len(p.get("script", {}).get("shots", [])),
                "matched_shots": sum(1 for m in p.get("matched_materials", []) if m.get("matched")),
            }
        )


def cmd_review(a: argparse.Namespace) -> None:
    pkg = review(a.id, a.action, a.note)
    print(f"{pkg['id']} -> {pkg['status']}")
    if pkg["status"] == "approved":
        print("发布包已写入 mvp/output/publish_ready/")


def cmd_publish(a: argparse.Namespace) -> None:
    if a.bundle:
        cfg = PublishConfig.load()
        path = (PUBLISH_DIR / a.bundle) if not Path(a.bundle).is_absolute() else Path(a.bundle)
        if not path.exists():
            raise FileNotFoundError(f"发布包不存在：{path}")
        code = publish_bundle(cfg, path, dry_run=a.dry_run)
        raise SystemExit(code)
    raise SystemExit(publish_all(dry_run=a.dry_run))


def cmd_tag_video(a: argparse.Namespace) -> None:
    tag_video(a.bundle, a.video, a.cover)


def main() -> None:
    parser = argparse.ArgumentParser(prog="mvp", description="自动宣传视频 MVP")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="初始化素材库目录和 CSV")

    p = sub.add_parser("add", help="添加素材到素材库")
    p.add_argument("--path", required=True, help="素材文件路径（相对 mvp/ 或绝对路径）")
    p.add_argument("--type", required=True, choices=["video", "image", "doc", "audio"], help="素材类型")
    p.add_argument("--product-line", default="")
    p.add_argument("--scene", default="", help="场景：车间/产线/质检/出货/展会等")
    p.add_argument("--language", default="zh")
    p.add_argument("--tags", default="", help="逗号分隔标签")
    p.add_argument("--description", default="")
    p.set_defaults(func=cmd_add)

    sub.add_parser("list", help="列出全部素材").set_defaults(func=cmd_list)

    p = sub.add_parser("search", help="按关键词搜索素材")
    p.add_argument("--keyword", required=True)
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("gen-script", help="生成脚本")
    p.add_argument("--topic", required=True)
    p.add_argument("--product", default="")
    p.add_argument("--audience", default="")
    p.add_argument("--selling-points", default="")
    p.add_argument("--duration", type=int, default=30)
    p.add_argument("--platforms", nargs="*", default=["douyin", "bilibili", "wechat"])
    p.add_argument("--tone", default="专业可信、有工厂实感")
    p.set_defaults(func=cmd_gen_script)

    p = sub.add_parser("build", help="由脚本构建待审包")
    p.add_argument("--script", default="", help="脚本 JSON 文件路径")
    p.add_argument("--topic", default="")
    p.add_argument("--duration", type=int, default=30)
    p.add_argument("--platforms", nargs="*", default=["douyin", "bilibili", "wechat"])
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("list-packages", help="查看审核队列")
    p.add_argument("--status", choices=["pending", "approved", "rejected"], default="")
    p.set_defaults(func=cmd_packages)

    p = sub.add_parser("review", help="人工审核：approve / reject")
    p.add_argument("--id", required=True)
    p.add_argument("--action", required=True, choices=["approve", "reject"])
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_review)

    p = sub.add_parser("publish", help="把审核通过的发布包交给 social-auto-upload 上传")
    p.add_argument("--bundle", default="", help="发布包文件名（如 pkg-xxx_douyin.json）；留空则发布全部")
    p.add_argument("--all", dest="all_flag", action="store_true", help="发布全部（与 --bundle 二选一）")
    p.add_argument("--dry-run", action="store_true", help="只打印命令，不真正上传")
    p.set_defaults(func=cmd_publish)

    p = sub.add_parser("tag-video", help="把成片/封面路径回填到发布包")
    p.add_argument("--bundle", required=True, help="发布包文件名（如 pkg-xxx_douyin.json）")
    p.add_argument("--video", required=True, help="成片视频文件路径")
    p.add_argument("--cover", default="", help="封面图片路径（可选）")
    p.set_defaults(func=cmd_tag_video)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, KeyError, OSError, SystemExit) as e:
        if isinstance(e, SystemExit):
            raise
        print(f"错误：{e}", file=sys.stderr)
        sys.exit(1)
