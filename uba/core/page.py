"""uba.core.page — page.json v0.1 Pydantic 模型

参考 deep-research-report.md"建议版 page.json" + page.json schema agent 设计。

这是 UBA Brain Engine 输出的统一观测对象。所有 MCP 工具返回这个格式。
"""

from __future__ import annotations

from collections import Counter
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


# ============ Page Understanding Graph (PUG) 报告 7 推荐扩展 ============

class Region(BaseModel):
    """页面区域(把 entities 按 z 序启发式分组)"""
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^r_[a-zA-Z0-9_一-鿿]{1,64}$",
                    description="稳定 region ID,如 r_main / r_sidebar")
    name: str = Field(min_length=1, max_length=64,
                      description="语义名,如 main_content / sidebar / header")
    bbox: list[int] | None = Field(default=None, description="[x1, y1, x2, y2];None=未知")


class Interactable(BaseModel):
    """可交互元素视图(给 LLM 一眼看懂,带 selector 候选)"""
    model_config = ConfigDict(extra="forbid")
    stable_ref: str = Field(pattern=r"^i_[a-zA-Z0-9_一-鿿]{1,64}$",
                            description="跨 session 稳定 ref(如 btn_star)")
    role: str = Field(min_length=1, max_length=32,
                      description="a11y role(button/link/input/...)")
    name: str = Field(min_length=1, max_length=200)
    selector_candidates: list[str] = Field(default_factory=list, max_length=8,
                                           description="CSS selector 候选列表,按优先级排")
    clickable: bool = Field(default=True)
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)


class PageState(BaseModel):
    """页面运行时状态(从 auth_state + URL + 实体派生)"""
    model_config = ConfigDict(extra="forbid")
    logged_in: bool = Field(default=False)
    org_context: str | None = Field(default=None, description="当前 org/workspace,如 my-team")
    unsaved_form: bool = Field(default=False, description="页面有未保存表单")
    blocking_modal: str | None = Field(default=None, description="阻塞性 modal 的描述")


class RecentAction(BaseModel):
    """最近一次操作(用于上下文连贯性)"""
    model_config = ConfigDict(extra="forbid")
    ts: datetime | None = Field(default=None, description="UTC 时间")
    action: str = Field(min_length=1, max_length=32, description="navigate/click/fill/...")
    target: str | None = Field(default=None, description="目标 ref/selector/URL")
    result: str | None = Field(default=None, max_length=128, description="ok/error/skipped")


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
    # === Page Understanding Graph (PUG) 扩展字段 — 报告 7 推荐,可选,默认空 ===
    regions: list[Region] = Field(default_factory=list, max_length=20)
    interactables: list[Interactable] = Field(default_factory=list, max_length=100)
    state: PageState = Field(default_factory=PageState)
    recent_actions: list[RecentAction] = Field(default_factory=list, max_length=20)
    site_facts: list[str] = Field(default_factory=list, max_length=32)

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

    def to_pug_graph(self) -> dict[str, Any]:
        """导出 Page Understanding Graph 视图(便于 LLM 一眼看懂)

        返回 5 个 section:
          - regions:      页面区域(分区)
          - interactables: 可交互元素(含 selector 候选)
          - state:        运行时状态(登录态/未保存表单/阻塞 modal)
          - recent_actions: 最近操作(供上下文连贯)
          - site_facts:   站点事实字符串列表
        """
        return {
            "schema": "pug/v0.1",
            "page": {
                "url": self.url,
                "site": self.site,
                "page_type": self.page_type.value,
                "summary": self.summary,
            },
            "regions": [r.model_dump(mode="json", exclude_none=True) for r in self.regions],
            "interactables": [
                i.model_dump(mode="json", exclude_none=True) for i in self.interactables
            ],
            "state": self.state.model_dump(mode="json", exclude_none=True),
            "recent_actions": [
                a.model_dump(mode="json", exclude_none=True) for a in self.recent_actions
            ],
            "site_facts": list(self.site_facts),
        }


# ============ PUG _derive_* 辅助函数 ============
# 这些函数是启发式的:从 entities + auth_state + URL + page_type 派生
# PUG 扩展字段。observe.build_page() 调用它们。

_INTERACTABLE_TYPES = {
    EntityType.BUTTON, EntityType.LINK, EntityType.INPUT,
    EntityType.TEXTAREA, EntityType.SELECT, EntityType.CHECKBOX,
    EntityType.RADIO, EntityType.MENU, EntityType.TAB,
}


def _derive_regions(entities: list[Entity]) -> list[Region]:
    """启发式:把 entities 按 z 序 + type 分组到 regions

    规则(简化版):
      - 前 1/4     → r_header
      - 中间 1/2   → r_main(只要有交互元素)
      - 后 1/4     → r_footer(只要有 LINK/IMAGE)
      - 永远至少给一个 r_main(空也保留,方便 LLM 知道"主区是空的")
    """
    n = len(entities)
    if n == 0:
        return [Region(id="r_main", name="main_content", bbox=None)]

    header_end = max(1, n // 4)
    footer_start = max(header_end + 1, (3 * n) // 4)

    regions: list[Region] = []
    if entities[:header_end]:
        regions.append(Region(id="r_header", name="header", bbox=[0, 0, 1280, 120]))
    # main 区永远在
    regions.append(Region(id="r_main", name="main_content",
                          bbox=[0, 80, 1280, 900]))
    tail = entities[footer_start:]
    if any(e.type in {EntityType.LINK, EntityType.IMAGE} for e in tail):
        regions.append(Region(id="r_footer", name="footer",
                              bbox=[0, 900, 1280, 1024]))
    return regions


def _slug_for_interactable(entity: Entity) -> str:
    """从 entity 生成 stable_ref(如 btn_star / lnk_docs)"""
    prefix = {
        EntityType.BUTTON: "btn",
        EntityType.LINK: "lnk",
        EntityType.INPUT: "inp",
        EntityType.TEXTAREA: "txt",
        EntityType.SELECT: "sel",
        EntityType.CHECKBOX: "chk",
        EntityType.RADIO: "rad",
        EntityType.MENU: "menu",
        EntityType.TAB: "tab",
    }.get(entity.type, "elm")
    # 从 name 抽第一个有意义的 token(英文)或前 8 个字符
    import re as _re
    name = entity.name or entity.ref
    token = _re.sub(r"[^a-zA-Z0-9_一-鿿]+", "_", name).strip("_").lower()
    token = token[:24] or entity.ref.lstrip("@")
    return f"{prefix}_{token}"[:64]


def _selector_candidates(entity: Entity) -> list[str]:
    """从 entity 派生 CSS selector 候选列表(按稳定性排序)"""
    import re as _re
    name = entity.name or ""
    candidates: list[str] = []

    # 1) aria-label(最稳定,按 a11y name 锁)
    if name:
        # 中文/特殊字符:用 contains(*=) 通配
        safe = name.replace('"', "'")
        candidates.append(f"[aria-label*='{safe}']")

    # 2) role + name 派生
    role_map = {
        EntityType.BUTTON: "button",
        EntityType.LINK: "a",
        EntityType.INPUT: "input",
        EntityType.TEXTAREA: "textarea",
        EntityType.SELECT: "select",
        EntityType.CHECKBOX: "input[type='checkbox']",
        EntityType.RADIO: "input[type='radio']",
        EntityType.MENU: "[role='menuitem']",
        EntityType.TAB: "[role='tab']",
    }
    tag = role_map.get(entity.type, "div")
    candidates.append(tag)

    # 3) text-based(短文本用 :has-text)
    if name and len(name) <= 30 and _re.match(r"^[\w\s一-鿿]+$", name):
        candidates.append(f"{tag}:has-text('{name[:24]}')")

    # 去重保序
    seen: set[str] = set()
    out: list[str] = []
    for c in candidates:
        if c and c not in seen:
            seen.add(c)
            out.append(c)
    return out[:6]


def _derive_interactables(entities: list[Entity]) -> list[Interactable]:
    """从 entities 派生可交互元素列表(选 clickable + 高 importance 的)"""
    out: list[Interactable] = []
    for e in entities:
        if e.type not in _INTERACTABLE_TYPES:
            continue
        out.append(Interactable(
            stable_ref=f"i_{_slug_for_interactable(e)}".replace("i_i_", "i_")[:64],
            role=e.type.value,
            name=e.name,
            selector_candidates=_selector_candidates(e),
            clickable=True,
            confidence=round(min(0.5 + e.importance * 0.5, 1.0), 2),
        ))
    return out[:50]


def _derive_state(entities: list[Entity], auth_state: AuthState, url: str) -> PageState:
    """从 entities + auth_state + URL 派生运行时状态"""
    # 登录态:直接复用 detect_auth_state 的结果
    logged_in = auth_state in (AuthState.LOGGED_IN, AuthState.PARTIAL)

    # org context:从 URL 抽(github.com/<org>/...)
    org_context: str | None = None
    try:
        from urllib.parse import urlparse as _up
        parts = (_up(url).path or "").strip("/").split("/")
        if len(parts) >= 2 and parts[0] and not parts[0].startswith("settings"):
            org_context = parts[0][:64]
    except Exception:
        pass

    # unsaved form:有 TEXTAREA / INPUT 且 form 名字含 draft/save/未保存
    names = " ".join(e.name.lower() for e in entities)
    unsaved = any(
        kw in names for kw in ("unsaved", "draft", "未保存", "草稿")
    )

    # blocking modal:有 modal/dialog 关键词的实体
    blocking_modal: str | None = None
    for e in entities:
        nl = e.name.lower()
        if any(kw in nl for kw in ("modal", "dialog", "弹窗", "对话框")):
            blocking_modal = e.name[:80]
            break

    return PageState(
        logged_in=logged_in,
        org_context=org_context,
        unsaved_form=unsaved,
        blocking_modal=blocking_modal,
    )


def _derive_site_facts(page_type: PageType, entities: list[Entity], url: str) -> list[str]:
    """从 page_type + entities + URL 派生站点事实字符串"""
    facts: list[str] = [f"page_type={page_type.value}", f"loaded {len(entities)} entities"]
    # 关键交互元素
    types = Counter(e.type for e in entities)
    top_types = ", ".join(f"{t.value}×{c}" for t, c in types.most_common(3))
    if top_types:
        facts.append(f"top elements: {top_types}")
    # URL 路径提示
    from urllib.parse import urlparse as _up
    path = (_up(url).path or "/").strip("/")
    if path:
        facts.append(f"path=/\"{path[:60]}\"")
    return facts[:8]