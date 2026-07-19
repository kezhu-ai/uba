"""uba.core.page — page.json v0.1 Pydantic 模型

参考 deep-research-report.md"建议版 page.json" + page.json schema agent 设计。

这是 UBA Brain Engine 输出的统一观测对象。所有 MCP 工具返回这个格式。
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ============ Enums ============

class PageType(str, Enum):
    REPOSITORY = "repository"  # GitHub repo, GitLab project
    INBOX = "inbox"            # 邮件列表
    FEED = "feed"              # 信息流、热榜
    FORM = "form"              # 表单页
    SEARCH = "search"          # 搜索结果
    PROFILE = "profile"        # 个人主页
    DETAIL = "detail"          # 文章详情、视频详情
    LIST = "list"              # 通用列表
    SETTINGS = "settings"      # 设置页
    LOGIN = "login"            # 登录页
    OTHER = "other"


class AuthState(str, Enum):
    LOGGED_IN = "logged_in"
    LOGGED_OUT = "logged_out"
    UNKNOWN = "unknown"
    PARTIAL = "partial"  # 部分登录(某种状态)


class ActionType(str, Enum):
    CLICK = "click"
    FILL = "fill"
    SUBMIT = "submit"
    NAVIGATE = "navigate"
    SCROLL = "scroll"
    HOVER = "hover"
    SELECT = "select"
    UPLOAD = "upload"
    DOWNLOAD = "download"


class EntityType(str, Enum):
    BUTTON = "button"
    LINK = "link"
    INPUT = "input"
    TEXTAREA = "textarea"
    SELECT = "select"
    FORM = "form"
    HEADING = "heading"
    TEXT = "text"
    IMAGE = "image"
    TAB = "tab"
    MENU = "menu"
    CHECKBOX = "checkbox"
    RADIO = "radio"


class RiskFlag(str, Enum):
    EXTERNAL_NAV_LOW = "external_navigation_low"
    EXTERNAL_NAV_HIGH = "external_navigation_high"
    LOGIN_PRESENT = "login_state_present"
    CAPTCHA = "captcha_suspected"
    PAYMENT = "payment_form"
    DESTRUCTIVE = "destructive_action"
    PRIVATE = "private_data_exposure"
    IFRAME_UNTRUSTED = "iframe_untrusted"
    DOWNLOAD_UNKNOWN = "download_unknown"
    FORM_SUBMIT = "form_submit_required"


# ============ Sub-models ============

class Entity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^e_[a-zA-Z0-9_一-鿿]{1,64}$",
                     description="稳定 ID,跨 session 复用(支持中文)")
    ref: str = Field(pattern=r"^@e\d{1,4}$", description="本 session 内的 ref(对应 a11y snapshot)")
    type: EntityType
    name: str = Field(min_length=1, max_length=200)
    importance: float = Field(ge=0.0, le=1.0, description="重要性 ∈ [0,1],Brain Engine 排序用")
    attrs: dict[str, Any] = Field(default_factory=dict)


class PrimaryAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: ActionType
    target_ref: str = Field(pattern=r"^@e\d{1,4}$")
    confidence: float = Field(ge=0.0, le=1.0)
    needs_approval: bool = Field(default=False, description="高风险动作需要人类确认")
    preconditions: list[str] = Field(default_factory=list, max_length=16)


class MemoryHooks(BaseModel):
    model_config = ConfigDict(extra="forbid")
    site_playbook_key: str | None = Field(default=None, pattern=r"^[a-z0-9._-]{1,128}$",
                                          description="对应 Site Playbook 表的 key,如 github.repository")
    episodic_tags: list[str] = Field(default_factory=list, max_length=16)


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    a11y_snapshot_id: str
    screenshot_id: str
    dom_scope: str | None = None
    network_digest: str | None = Field(default=None, max_length=64)


# ============ Main model ============

class PageObservation(BaseModel):
    """UBA 统一观测对象 — Brain Engine 输出的 page.json v0.1

    这个对象是 UBA 的核心数据结构。所有 LLM/Agent 都基于这个决策,
    而不是直接看 raw DOM / a11y tree。
    """

    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["0.1"] = "0.1"
    session_id: str = Field(pattern=r"^sess_[A-Za-z0-9_]+$")
    url: str
    site: str = Field(description="注册域,如 github.com")
    page_type: PageType
    auth_state: AuthState
    user_goal: str | None = Field(default=None, description="当前用户目标(可空,默认不指定)")
    summary: str | None = Field(default=None, max_length=500, description="页面一句话摘要")
    entities: list[Entity] = Field(default_factory=list, max_length=500)
    primary_actions: list[PrimaryAction] = Field(default_factory=list, max_length=20)
    risk_flags: list[RiskFlag] = Field(default_factory=list)
    memory_hooks: MemoryHooks = Field(default_factory=MemoryHooks)
    evidence: Evidence
    captured_at: datetime | None = None

    @field_validator("url")
    @classmethod
    def _http_url(cls, v: str) -> str:
        if not (v.startswith("http://") or v.startswith("https://")):
            raise ValueError("url must be http(s)")
        return v

    def to_json(self) -> dict[str, Any]:
        """导出为 JSON dict(供 MCP 工具返回)"""
        return self.model_dump(mode="json", exclude_none=False)

    def brief(self) -> str:
        """生成 LLM prompt 友好的紧凑摘要"""
        lines = [
            f"## PageObservation {self.site} ({self.page_type.value})",
            f"URL: {self.url}",
            f"Auth: {self.auth_state.value}",
        ]
        if self.user_goal:
            lines.append(f"User goal: {self.user_goal}")
        if self.summary:
            lines.append(f"Summary: {self.summary}")
        if self.entities:
            lines.append(f"\n## Top entities ({len(self.entities)} total)")
            for e in sorted(self.entities, key=lambda x: -x.importance)[:10]:
                lines.append(f"  {e.ref} {e.type.value} \"{e.name}\" (imp={e.importance})")
        if self.primary_actions:
            lines.append(f"\n## Primary actions")
            for a in self.primary_actions[:5]:
                appr = "⚠️ need approval" if a.needs_approval else ""
                lines.append(f"  {a.action.value} {a.target_ref} (conf={a.confidence}) {appr}")
        if self.risk_flags:
            lines.append(f"\n## Risks: {', '.join(r.value for r in self.risk_flags)}")
        return "\n".join(lines)