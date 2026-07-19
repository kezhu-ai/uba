"""uba stealth —— 反检测层

默认开 stealth,做 3 件事:
  1) 隐藏 webdriver / automation 痕迹
  2) User-Agent 随机化(可选)
  3) navigator.webdriver = undefined

注:Patchright 已经修补了 Playwright 12+ 检测点,本模块做的是补丁之外的增强。
"""

from __future__ import annotations

import random
from typing import Any

# 真实桌面 Chrome User-Agent 池(2026 最新)
USER_AGENTS = [
    # Windows Chrome 137
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
    # macOS Chrome 137
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
    # Windows Chrome 138
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36",
    # Linux Chrome 138
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36",
    # Windows Firefox 130
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:130.0) Gecko/20100101 Firefox/130.0",
]


def random_user_agent() -> str:
    """随机选一个真实 UA"""
    return random.choice(USER_AGENTS)


# Patchright 已处理的检测点(只是注释,代码在 patchright)
PATCHRIGHT_COVERS = [
    "navigator.webdriver",
    "navigator.languages",
    "navigator.plugins",
    "navigator.permissions.query.webdriver",
    "Runtime.enable CDP",
    "Page.addScriptToEvaluateOnNewDocument",
    "console.debug signature",
    "Error.prepareStackTrace",
    "iframe.contentWindow.self !== iframe.contentWindow",
    "Notification.permission",
    "chrome.runtime",
    "Permissions.query(headless)",
]


def patchright_already_handles() -> list[str]:
    """Patchright 已覆盖的检测点(返回清单供审计)"""
    return list(PATCHRIGHT_COVERS)


# 启动参数(走 Patchright launch_persistent_context)
STEALTH_LAUNCH_ARGS: list[str] = [
    "--disable-blink-features=AutomationControlled",
    "--disable-features=IsolateOrigins,site-per-process,AutomationControlled",
    "--disable-site-isolation-trials",
    "--disable-web-security",
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-dev-shm-usage",
    "--disable-accelerated-2d-canvas",
    "--disable-gpu",
    "--no-first-run",
    "--no-zygote",
    "--single-process",
    "--disable-background-networking",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-breakpad",
    "--disable-component-update",
    "--disable-default-apps",
    "--disable-extensions",
    "--disable-features=TranslateUI",
    "--disable-hang-monitor",
    "--disable-ipc-flooding-protection",
    "--disable-popup-blocking",
    "--disable-prompt-on-repost",
    "--disable-renderer-backgrounding",
    "--disable-sync",
    "--disable-translate",
    "--metrics-recording-only",
    "--no-default-browser-check",
    "--password-store=basic",
    "--use-mock-keychain",
    "--export-tagged-pdf",
    "--no-pings",
]


def build_context_kwargs(stealth: bool = True, **overrides: Any) -> dict[str, Any]:
    """构造 launch_persistent_context 的 kwargs(已注入反检测)"""
    kwargs: dict[str, Any] = {
        "headless": False,
        "args": STEALTH_LAUNCH_ARGS if stealth else [],
        "ignore_default_args": ["--enable-automation", "--enable-extensions"],
        "viewport": {"width": 1920, "height": 1080},
        "locale": "zh-CN",
        "timezone_id": "Asia/Shanghai",
        "geolocation": {"latitude": 39.9042, "longitude": 116.4074},  # 北京
        "permissions": ["geolocation", "notifications"],
        "color_scheme": "light",
        "device_scale_factor": 1,
        "is_mobile": False,
        "has_touch": False,
        "accept_downloads": True,
    }
    if stealth:
        kwargs["user_agent"] = random_user_agent()
    kwargs.update(overrides)
    return kwargs