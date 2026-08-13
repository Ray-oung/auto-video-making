"""Browser channel helper: allow overriding the launch channel via env var.

Default keeps upstream behavior ("chromium"). Set SAU_BROWSER_CHANNEL=msedge
(or chrome) to reuse a locally installed Edge/Chrome instead of downloading
the patched Chromium build.
"""
import os

def get_browser_channel() -> str:
    return os.environ.get("SAU_BROWSER_CHANNEL", "chromium")
