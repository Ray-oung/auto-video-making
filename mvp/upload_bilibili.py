"""B站上传驱动（使用 pip 版 biliup，不依赖独立二进制）。

用法：python mvp/upload_bilibili.py <account> <video_file> <title> <desc> [tags...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SAU_REPO = Path(__file__).resolve().parent.parent / "third_party" / "social-auto-upload"
sys.path.insert(0, str(SAU_REPO))


def main() -> int:
    if len(sys.argv) < 5:
        print("用法：upload_bilibili.py <account> <video_file> <title> <desc> [tags...]", file=sys.stderr)
        return 2
    account, video_file, title, desc = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    tags = sys.argv[5:] or ["测试"]

    from biliup.plugins.bili_webup import BiliBili, Data

    account_file = SAU_REPO / "cookies" / f"bilibili_{account}.json"
    if not account_file.exists():
        print(f"账号文件不存在：{account_file}，请先登录。", file=sys.stderr)
        return 1
    user = json.loads(account_file.read_text(encoding="utf-8"))

    video = Data(
        copyright=1,  # 原创
        source="",
        tid=249,  # 科技
        cover="",
        title=title,
        desc=desc,
        dynamic="",
        tag=tags,
    )
    up = BiliBili(video)
    up.login(str(account_file), user)
    print(f"登录态：{up.cookies is not None}", flush=True)

    print("上传视频...", flush=True)
    info = up.upload_file(video_file, tasks=3)
    print(f"上传结果：{info}", flush=True)
    video.append(info)

    print("提交稿件（网页端 API）...", flush=True)
    ret = up.submit_web()
    print(f"提交结果：{ret}", flush=True)
    if ret.get("code") == 0:
        print(f"PUBLISH_OK aid={ret.get('data', {}).get('aid')}", flush=True)
        return 0
    print("提交失败", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
