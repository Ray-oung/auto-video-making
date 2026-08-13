"""抖音登录（自定义稳定版）：

打开抖音创作服务平台 → 保存二维码图片 → 等待用户扫码/输入二次验证码 →
登录完成后把 cookie 写入 cookies/douyin_<account>.json。

用法：python mvp/login_douyin.py <account>
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

SAU_REPO = Path(__file__).resolve().parent.parent / "third_party" / "social-auto-upload"
sys.path.insert(0, str(SAU_REPO))

LOGIN_URL = "https://creator.douyin.com/"
SUCCESS_URL_MARKER = "creator.douyin.com/creator-micro"


async def run(account: str) -> int:
    os.environ.setdefault("SAU_BROWSER_CHANNEL", "msedge")
    from patchright.async_api import async_playwright
    from utils.login_qrcode import build_login_qrcode_path, save_data_url_image

    account_file = SAU_REPO / "cookies" / f"douyin_{account}.json"
    account_file.parent.mkdir(parents=True, exist_ok=True)

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            headless=False,
            channel=os.environ["SAU_BROWSER_CHANNEL"],
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
        )
        try:
            context = await browser.new_context()
            page = await context.new_page()
            await page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=90000)
            await page.wait_for_timeout(4000)
            print(f"PAGE_URL={page.url}", flush=True)

            # 已登录（URL 已进入 creator-micro）则直接保存 cookie
            if SUCCESS_URL_MARKER in page.url:
                await context.storage_state(path=str(account_file))
                print(f"ALREADY_LOGGED_IN={account_file}", flush=True)
                return 0

            # 尝试把二维码图片保存下来（页面已登录时跳过）
            try:
                qr_img = page.locator('div[class*="animate_qrcode_container"] img[src^="data:image"]').first
                await qr_img.wait_for(state="visible", timeout=8000)
                qr_src = await qr_img.get_attribute("src")
                qr_path = build_login_qrcode_path(str(account_file))
                save_data_url_image(qr_src, qr_path)
                print(f"QRCODE_IMAGE={qr_path}", flush=True)
            except Exception:
                print("QRCODE_NOT_FOUND（若浏览器里能看到二维码，请直接在窗口扫码）", flush=True)

            print("请在已弹出的浏览器窗口中完成登录：", flush=True)
            print("  1) 点击「我是创作者」进入登录页；", flush=True)
            print("  2) 扫码或用手机号登录；", flush=True)
            print("  3) 如出现短信验证码，请在窗口内输入。", flush=True)
            print("脚本会在检测到登录完成后自动保存 cookie，最长等待 9 分钟。", flush=True)

            # 等待登录完成：URL 进入 creator-micro 且登录元素消失
            completed = False
            for _ in range(180):  # 最长约 9 分钟
                url = page.url
                if SUCCESS_URL_MARKER in url:
                    markers = [
                        page.get_by_text("扫码登录", exact=True).first,
                        page.get_by_text("手机号登录", exact=True).first,
                        page.get_by_text("二维码失效", exact=True).first,
                        page.get_by_role("img", name="二维码").first,
                    ]
                    login_visible = False
                    for marker in markers:
                        try:
                            if await marker.count() and await marker.is_visible():
                                login_visible = True
                                break
                        except Exception:
                            continue
                    if not login_visible:
                        completed = True
                        break
                await asyncio.sleep(3)
            if not completed:
                print("登录超时：请重新运行并确保在窗口内完成扫码/验证码。", file=sys.stderr)
                return 1

            await asyncio.sleep(2)
            await context.storage_state(path=str(account_file))
            print(f"LOGIN_OK={account_file}")
            print("cookie 已保存。")
            return 0
        finally:
            try:
                await browser.close()
            except Exception:
                pass


def main() -> int:
    if len(sys.argv) != 2:
        print("用法：python login_douyin.py <account>", file=sys.stderr)
        return 2
    return asyncio.run(run(sys.argv[1]))


if __name__ == "__main__":
    raise SystemExit(main())
