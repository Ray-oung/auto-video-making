"""平台登录驱动：启动 social-auto-upload 的扫码登录流程。

用法：python mvp/login_platform.py <platform> <account_name>
登录期间二维码图片保存在 social-auto-upload/cookies/ 下，扫码完成后 cookie 落盘。
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

SAU_REPO = Path(__file__).resolve().parent.parent / "third_party" / "social-auto-upload"
sys.path.insert(0, str(SAU_REPO))


async def run(platform: str, account: str) -> int:
    from uploader.douyin_uploader.main import douyin_setup as douyin_login
    from uploader.tencent_uploader.main import tencent_setup as tencent_login
    from uploader.ks_uploader.main import ks_setup as ks_login
    from uploader.xiaohongshu_uploader.main import xiaohongshu_setup as xhs_login
    from uploader.youtube_uploader.main import youtube_setup as yt_login

    account_file = str(SAU_REPO / "cookies" / f"{platform}_{account}.json")
    setup_map = {
        "douyin": douyin_login,
        "tencent": tencent_login,
        "kuaishou": ks_login,
        "xiaohongshu": xhs_login,
        "youtube": yt_login,
    }
    setup = setup_map.get(platform)
    if not setup:
        print(f"不支持的平台：{platform}（支持：{list(setup_map)}）", file=sys.stderr)
        return 1

    print(f"开始 {platform} 登录：{account}")
    print("二维码图片将保存到 cookies 目录，扫码完成后进程自动结束。")
    result = await setup(account_file, handle=True, return_detail=True, headless=False)
    print(f"登录结果：success={result.get('success')} status={result.get('status')}")
    print(f"message={result.get('message')}")
    return 0 if result.get("success") else 1


def main() -> int:
    if len(sys.argv) != 3:
        print("用法：python login_platform.py <platform> <account_name>", file=sys.stderr)
        return 2
    return asyncio.run(run(sys.argv[1], sys.argv[2]))


if __name__ == "__main__":
    raise SystemExit(main())
