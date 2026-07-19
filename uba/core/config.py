"""uba 配置层 —— Pydantic Settings,环境变量 + .env 双重支持"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """uba 全局配置"""

    model_config = SettingsConfigDict(
        env_prefix="UBA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ===== 浏览器 =====
    headless: bool = Field(default=True, description="默认 headless 模式")
    stealth: bool = Field(default=True, description="默认开 stealth 反检测")
    profile: Literal["default", "cloak", "firefox"] = Field(
        default="default",
        description="浏览器 profile:default=Patchright chromium,cloak=cloakbrowser stealth,firefox=Camoufox(预留)",
    )
    user_data_dir: str = Field(
        default=str(Path.home() / ".uba" / "profiles" / "default"),
        description="持久化 user-data-dir(保存 cookies/localStorage)",
    )

    # ===== LLM =====
    llm_model: str = Field(
        default="anthropic/claude-sonnet-4-5",
        description="默认 LLM(browse_with_goal 等高级工具用)",
    )
    llm_api_key: str | None = Field(
        default=None,
        description="LLM API key(默认读 ANTHROPIC_API_KEY / OPENAI_API_KEY 环境变量)",
    )

    # ===== 网络 =====
    proxy: str | None = Field(default=None, description="HTTP/SOCKS5 代理,如 http://127.0.0.1:7890")

    # ===== 行为 =====
    default_timeout_ms: int = Field(default=30_000, description="默认操作超时")
    humanize_delay_ms: int = Field(default=80, description="输入字符间延迟(模拟真人)")
    randomize_ua: bool = Field(default=True, description="User-Agent 随机化")


_settings: Settings | None = None


def get_settings() -> Settings:
    """全局单例"""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reset_settings() -> None:
    """测试时用"""
    global _settings
    _settings = None