"""更新 third_party/social-auto-upload/conf.py 的 LOCAL_CHROME_PATH。
用法：python update_conf.py <conf.py路径> <浏览器路径>
"""
from __future__ import annotations

import re
import sys


def main() -> int:
    if len(sys.argv) != 3:
        print("用法：update_conf.py <conf.py路径> <浏览器路径>", file=sys.stderr)
        return 2
    conf_path, browser = sys.argv[1], sys.argv[2]
    text = open(conf_path, encoding="utf-8-sig").read()
    if re.search(r"LOCAL_CHROME_PATH\s*=", text):
        text = re.sub(
            r"LOCAL_CHROME_PATH\s*=\s*[^\n]*",
            f'LOCAL_CHROME_PATH = r"{browser}"',
            text,
            count=1,
        )
    else:
        text += f'\nLOCAL_CHROME_PATH = r"{browser}"\n'
    open(conf_path, "w", encoding="utf-8", newline="\n").write(text)
    print(f"updated conf.py -> {browser}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
