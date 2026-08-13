"""发布适配层：把审核通过的发布包交给 social-auto-upload 上传。

依赖：third_party/social-auto-upload（已克隆），需要先运行 setup_sau.ps1 安装环境，
并对每个平台执行一次 `sau <platform> login --account <name>` 扫码登录。

平台映射（sau CLI 子命令）：
  douyin / bilibili / tencent(视频号) / kuaishou / xiaohongshu / youtube

用法（经 cli.py）：
  python mvp/cli.py publish --bundle <pkg-id>_douyin.json            # 发布单个
  python mvp/cli.py publish --all --dry-run                          # 预览全部待发布
  python mvp/cli.py tag-video --bundle <pkg-id>_douyin.json --video output/video.mp4 --cover cover.png
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from config import BASE_DIR

PUBLISH_DIR = BASE_DIR / "output" / "publish_ready"
CONFIG_PATH = BASE_DIR / "publisher_sau.config.json"
SAU_REPO = BASE_DIR.parent / "third_party" / "social-auto-upload"

PLATFORM_TO_SAU = {
    "douyin": "douyin",
    "bilibili": "bilibili",
    "wechat": "tencent",
    "kuaishou": "kuaishou",
    "xiaohongshu": "xiaohongshu",
    "youtube": "youtube",
}


@dataclass
class PublishConfig:
    sau_python: str = ""
    accounts: dict[str, str] = field(default_factory=dict)
    schedule: str = ""  # 格式 YYYY-MM-DD HH:MM；留空表示立即发布
    bilibili_tid: int = 249
    youtube_visibility: str = "public"
    tencent_draft: bool = False
    extra_args: dict[str, list[str]] = field(default_factory=dict)

    @classmethod
    def load(cls) -> "PublishConfig":
        if not CONFIG_PATH.exists():
            raise RuntimeError(
                f"缺少发布配置 {CONFIG_PATH}。请先复制 publisher_sau.config.example.json 并填写账号。"
            )
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return cls(
            sau_python=data.get("sau_python", ""),
            accounts=data.get("accounts", {}),
            schedule=data.get("schedule", ""),
            bilibili_tid=int(data.get("bilibili_tid", 249)),
            youtube_visibility=data.get("youtube_visibility", "public"),
            tencent_draft=bool(data.get("tencent_draft", False)),
            extra_args=data.get("extra_args", {}),
        )


def list_bundles() -> list[Path]:
    if not PUBLISH_DIR.exists():
        return []
    return sorted(PUBLISH_DIR.glob("*.json"))


def _load_bundle(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _resolve(value: str) -> str:
    """发布包里的路径以 mvp/ 为基准（发布包就在 mvp/output 下），转成绝对路径。"""
    p = Path(value)
    return str(p if p.is_absolute() else (BASE_DIR / p).resolve())


def _status_marker(path: Path) -> Path:
    return path.with_suffix(".published")


def is_published(bundle_path: Path) -> bool:
    return _status_marker(bundle_path).exists()


def mark_published(bundle_path: Path) -> None:
    _status_marker(bundle_path).write_text("published\n", encoding="utf-8")


def build_command(cfg: PublishConfig, bundle_path: Path) -> list[str]:
    """把一个发布包 JSON 转成 sau CLI 命令参数。"""
    bundle = _load_bundle(bundle_path)
    platform = bundle.get("platform", "")
    sau_platform = PLATFORM_TO_SAU.get(platform)
    if not sau_platform:
        raise ValueError(f"平台 {platform!r} 暂不支持，支持的映射：{PLATFORM_TO_SAU}")

    account = cfg.accounts.get(platform)
    if not account:
        raise RuntimeError(
            f"配置里没有 {platform} 的账号。请在 {CONFIG_PATH.name} 的 accounts 里添加，"
            "并对该账号先执行一次登录：sau <platform> login --account <name>"
        )

    video = _resolve(bundle.get("video_file", ""))
    if not video or not Path(video).is_file():
        raise RuntimeError(
            f"发布包 {bundle_path.name} 缺少视频文件（video_file 为空或文件不存在）。"
            "请先用 tag-video 命令把成片路径回填到发布包。"
        )

    title = bundle.get("title", "")
    if not title:
        raise RuntimeError(f"发布包 {bundle_path.name} 缺少标题")

    desc = bundle.get("description", "")
    tags_raw = bundle.get("hashtags", [])
    tags = ",".join(t.strip().lstrip("#") for t in tags_raw if t.strip())

    cmd = [cfg.sau_python or sys.executable, str(SAU_REPO / "sau_cli.py"), sau_platform, "upload-video"]
    cmd += ["--account", account]
    cmd += ["--file", video]
    cmd += ["--title", title]
    cmd += ["--desc", desc]
    if tags:
        cmd += ["--tags", tags]

    cover = bundle.get("cover_file", "")
    if cover and Path(_resolve(cover)).is_file():
        cmd += ["--thumbnail", _resolve(cover)]

    if cfg.schedule:
        cmd += ["--schedule", cfg.schedule]
    if sau_platform == "bilibili":
        cmd += ["--tid", str(cfg.bilibili_tid)]
    if sau_platform == "youtube":
        cmd += ["--visibility", cfg.youtube_visibility]
    if sau_platform == "tencent" and cfg.tencent_draft:
        cmd += ["--draft"]

    extra = cfg.extra_args.get(platform, [])
    if extra:
        cmd += extra
    return cmd


def publish_bundle(cfg: PublishConfig, bundle_path: Path, dry_run: bool = False) -> int:
    if is_published(bundle_path):
        print(f"跳过（已发布）：{bundle_path.name}")
        return 0
    cmd = build_command(cfg, bundle_path)
    print("执行：" + " ".join(cmd))
    if dry_run:
        return 0
    try:
        env = os.environ.copy()
        env.setdefault("SAU_BROWSER_CHANNEL", "msedge")
        result = subprocess.run(
            cmd,
            cwd=str(SAU_REPO),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
    except FileNotFoundError as e:
        raise RuntimeError(
            "未找到 social-auto-upload 运行环境。请先运行 mvp\\setup_sau.ps1 安装，"
            f"并检查配置里的 sau_python 路径。细节：{e}"
        ) from e
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)
    if result.returncode == 0:
        mark_published(bundle_path)
        print(f"发布任务已提交：{bundle_path.name}")
    else:
        print(f"发布失败（退出码 {result.returncode}）：{bundle_path.name}", file=sys.stderr)
    return result.returncode


def tag_video(bundle_name: str, video_path: str, cover_path: str = "") -> Path:
    """把成片/封面路径回填到发布包 JSON（相对 mvp/ 或绝对路径均可）。"""
    bundle_path = (PUBLISH_DIR / bundle_name) if not Path(bundle_name).is_absolute() else Path(bundle_name)
    if not bundle_path.exists():
        raise FileNotFoundError(f"发布包不存在：{bundle_path}")
    bundle = _load_bundle(bundle_path)
    bundle["video_file"] = video_path
    if cover_path:
        bundle["cover_file"] = cover_path
    bundle_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已回填 {bundle_path.name}：video_file={video_path}, cover_file={cover_path or '(未设置)'}")
    return bundle_path


def publish_all(dry_run: bool = False) -> int:
    cfg = PublishConfig.load()
    bundles = list_bundles()
    if not bundles:
        print("publish_ready 目录为空，没有待发布内容。")
        return 0
    failed = 0
    for b in bundles:
        try:
            code = publish_bundle(cfg, b, dry_run=dry_run)
            if code != 0:
                failed += 1
        except Exception as e:  # noqa: BLE001
            print(f"错误：{e}", file=sys.stderr)
            failed += 1
    print(f"完成：共 {len(bundles)} 个发布包，失败 {failed} 个。")
    return 1 if failed else 0
