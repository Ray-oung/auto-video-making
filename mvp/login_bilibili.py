"""B站登录驱动（直接调用 B站 passport 扫码登录接口）。

用法：python mvp/login_bilibili.py <account>
二维码图片保存到 social-auto-upload/cookies/bilibili_<account>_qrcode.png，扫码后自动保存 cookie。
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

SAU_REPO = Path(__file__).resolve().parent.parent / "third_party" / "social-auto-upload"
sys.path.insert(0, str(SAU_REPO))


async def run(account: str) -> int:
    import hashlib
    import time
    import urllib.parse

    import requests
    import segno

    appkey = "4409e2ce8ffd12b8"
    appsec = "59b43e04ad6965f34319062b478f83dd"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "Referer": "https://www.bilibili.com/",
        "Origin": "https://www.bilibili.com",
        "Accept": "application/json, text/plain, */*",
    }

    def signed(params: dict) -> dict:
        params["sign"] = hashlib.md5(
            f"{urllib.parse.urlencode(params)}{appsec}".encode()
        ).hexdigest()
        return params

    session = requests.Session()
    qr_params = signed(
        {
            "appkey": appkey,
            "local_id": "0",
            "ts": int(time.time()),
        }
    )
    resp = session.post(
        "https://passport.bilibili.com/x/passport-tv-login/qrcode/auth_code",
        data=qr_params,
        headers=headers,
        timeout=10,
    )
    value = resp.json()
    if not value or value.get("code") != 0:
        print(f"获取二维码失败：{value}", file=sys.stderr)
        return 1

    qr_url = value["data"]["url"]
    qr_path = SAU_REPO / "cookies" / f"bilibili_{account}_qrcode.png"
    qr_path.parent.mkdir(parents=True, exist_ok=True)
    segno.make(qr_url).save(str(qr_path), scale=6, border=2)
    print(f"QRCODE_IMAGE={qr_path}", flush=True)
    print("请用 B站 App 扫码登录。", flush=True)

    poll_params = signed(
        {
            "appkey": appkey,
            "auth_code": value["data"]["auth_code"],
            "local_id": "0",
            "ts": int(time.time()),
        }
    )
    result = None
    for _ in range(120):
        await asyncio.sleep(1)
        poll_resp = session.post(
            "https://passport.bilibili.com/x/passport-tv-login/qrcode/poll",
            data=poll_params,
            headers=headers,
            timeout=10,
        )
        r = poll_resp.json()
        if r and r.get("code") == 0:
            result = r
            break
        if r and r.get("code") == 86038:
            print(f"二维码状态异常：{r}", file=sys.stderr)
            return 1
    if result is None or result.get("code") != 0:
        print("扫码登录超时（2 分钟内未完成）。", file=sys.stderr)
        return 1

    data = result["data"]
    cookies = data.get("cookie_info", {}).get("cookies", [])
    cookie_dict = {c["name"]: c["value"] for c in cookies}
    account_file = SAU_REPO / "cookies" / f"bilibili_{account}.json"
    account_file.write_text(
        json.dumps(
            {
                "cookies": cookie_dict,
                "access_token": data.get("token_info", {}).get("access_token", ""),
                "account": {"mid": data.get("mid", 0), "uname": data.get("uname", "")},
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"LOGIN_OK={account_file}", flush=True)
    return 0


def main() -> int:
    if len(sys.argv) != 2:
        print("用法：python login_bilibili.py <account>", file=sys.stderr)
        return 2
    return asyncio.run(run(sys.argv[1]))


if __name__ == "__main__":
    raise SystemExit(main())
