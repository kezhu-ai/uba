"""uba.observe — Brain Engine 骨架

把 a11y snapshot 转成 page.json:
  - page_type classifier (基于 URL + 页面元素启发式)
  - entity ranker (importance 计算)
  - primary_action 候选生成
  - risk_flag 检测

v0.1: 启发式(无 LLM 调用,确保本地可用)
v0.2: 加 LLM 增强(ranking + summary 由 Claude 优化)
"""

from __future__ import annotations

import re
from collections import Counter
from urllib.parse import urlparse

from uba.core.page import (
    ActionType,
    AuthState,
    Entity,
    EntityType,
    PageObservation,
    PageState,
    PageType,
    PrimaryAction,
    RiskFlag,
    _derive_interactables,
    _derive_regions,
    _derive_site_facts,
    _derive_state,
)


_INTERACTIVE_TYPES = {
    EntityType.BUTTON, EntityType.LINK, EntityType.INPUT,
    EntityType.TEXTAREA, EntityType.SELECT, EntityType.CHECKBOX,
    EntityType.RADIO, EntityType.MENU, EntityType.TAB,
}

_APPROVAL_KEYWORDS = (
    "delete", "remove", "drop", "submit", "pay", "confirm",
    "send", "publish", "撤销", "删除", "支付", "确认", "发送", "发布",
)

_PAYMENT_KEYWORDS = ("payment", "card", "cvv", "支付", "信用卡", "银行卡")
_CAPTCHA_KEYWORDS = ("hcaptcha", "recaptcha", "captcha", "人机验证")


def classify_page_type(url: str, title: str, entities: list[Entity]) -> PageType:
    """基于 URL + 标题 + 实体类型 启发式分类 page_type

    返回 PageType 枚举,无法识别返回 OTHER
    """
    url_lower = url.lower()
    title_lower = (title or "").lower()
    entity_types = Counter(e.type for e in entities)

    # URL-based 启发式(权重最高)
    if "/login" in url_lower or "signin" in url_lower or "/signup" in url_lower:
        return PageType.LOGIN
    if "/settings" in url_lower or "/preferences" in url_lower:
        return PageType.SETTINGS
    if "/search" in url_lower or "?q=" in url_lower or "search_query" in url_lower:
        return PageType.SEARCH
    if "/inbox" in url_lower or "/mail" in url_lower or "messages" in url_lower:
        return PageType.INBOX
    if "/hot" in url_lower or "/trending" in url_lower or "/feed" in url_lower:
        return PageType.FEED

    # GitHub-style: GitHub 仓库判定要在 /profile 之前(GitHub user 页也是 /user/)
    if "github.com/" in url_lower:
        path = url_lower.split("github.com/", 1)[1].split("?")[0].rstrip("/")
        if entity_types.get(EntityType.TAB, 0) >= 3:
            # GitHub repo 有 Code/Issues/PRs/Actions tabs
            if any(t in url_lower for t in ("/issues", "/pull", "/actions", "/projects")):
                return PageType.LIST
            return PageType.REPOSITORY
        # 路径至少 user/repo 两段(用户名/repo 名都允许 - 和 .)
        parts = [p for p in path.split("/") if p]
        if len(parts) >= 2 and all(p for p in parts[:2]):
            # 排除明显的非 repo 路径(GitHub 标准子页)
            if parts[0] not in ("sponsors", "marketplace", "settings", "notifications",
                                "explore", "topics", "trending", "new", "login", "logout"):
                return PageType.REPOSITORY

    # /user/profile 启发式(GitHub 之外)
    if "/user/" in url_lower or "/profile" in url_lower or "/users/" in url_lower:
        return PageType.PROFILE

    # Entity-based 启发式
    if entity_types.get(EntityType.FORM, 0) > 0 and entity_types.get(EntityType.INPUT, 0) >= 2:
        return PageType.FORM

    # 默认
    return PageType.OTHER


def detect_auth_state(entities: list[Entity], url: str) -> AuthState:
    """基于页面元素判断登录态(启发式,可能有误差)

    顺序: 先查"已登录"信号(更精确:logout/退出/个人中心/我的),
    再查"未登录"信号(登录/signin),最后 partial。
    "退出登录"包含"登录"子串,会被登录误判 — 顺序很重要。
    """
    names = " ".join(e.name.lower() for e in entities)
    url_lower = url.lower()

    # 1) 已登录信号(logout/退出/个人中心/我的)
    if any(k in names for k in ("logout", "log out", "登出", "个人中心", "我的")):
        return AuthState.LOGGED_IN
    # 单独"退出"也可能误伤,要严格
    if "退出" in names and "登录" not in names:
        return AuthState.LOGGED_IN

    # 2) 未登录信号(登录/signin)
    if any(k in names for k in ("登录", "登录/注册", "login", "sign in", "log in")):
        return AuthState.LOGGED_OUT

    # 3) 部分登录(头像 + 登录按钮都有,通常是登录框旁边有用户头像)
    if "头像" in names and "登录" in names:
        return AuthState.PARTIAL

    # 4) 默认未知
    return AuthState.UNKNOWN


def compute_importance(entity: Entity, position: int, total: int) -> float:
    """importance ∈ [0,1]

    公式: I = 0.45·type_w + 0.25·position_w + 0.20·text_w + 0.10·aria_w
    """
    type_w = {
        EntityType.HEADING: 0.9,
        EntityType.BUTTON: 0.7,
        EntityType.LINK: 0.5,
        EntityType.INPUT: 0.7,
        EntityType.TEXTAREA: 0.7,
        EntityType.SELECT: 0.6,
        EntityType.CHECKBOX: 0.4,
        EntityType.RADIO: 0.4,
        EntityType.MENU: 0.5,
        EntityType.TAB: 0.5,
        EntityType.IMAGE: 0.3,
        EntityType.TEXT: 0.2,
        EntityType.FORM: 0.5,
    }.get(entity.type, 0.3)

    pos_w = 1.0 - (position / max(total, 1)) * 0.5  # 靠前权重高
    text_w = min(len(entity.name) / 40.0, 1.0)
    score = 0.45 * type_w + 0.25 * pos_w + 0.20 * text_w + 0.10
    return round(min(max(score, 0.0), 1.0), 2)


def needs_approval(entity: Entity, page_type: PageType) -> bool:
    """判断动作是否需要人类确认(高风险)"""
    if page_type == PageType.SETTINGS:
        return True
    name_lower = entity.name.lower()
    return any(kw in name_lower for kw in _APPROVAL_KEYWORDS)


def build_primary_actions(
    entities: list[Entity],
    page_type: PageType,
    goal: str | None,
    top_k: int = 5,
) -> list[PrimaryAction]:
    """从 entities 生成 Top-K 主行动候选

    排序: 重要性降序,取前 top_k 个交互元素
    fill vs click: input/textarea/select → fill;其他 → click
    """
    goal_words = set((goal or "").lower().split())

    candidates: list[tuple[Entity, float]] = []
    for e in entities:
        if e.type not in _INTERACTIVE_TYPES:
            continue
        # 简单 goal match
        match = 0.0
        if goal_words:
            e_words = set(e.name.lower().split())
            overlap = len(goal_words & e_words)
            if overlap:
                match = min(overlap / len(goal_words), 1.0)
        score = 0.7 * e.importance + 0.3 * match
        candidates.append((e, score))

    candidates.sort(key=lambda x: -x[1])

    actions = []
    for e, score in candidates[:top_k]:
        if e.type in {EntityType.INPUT, EntityType.TEXTAREA, EntityType.SELECT}:
            act = ActionType.FILL
        else:
            act = ActionType.CLICK
        actions.append(PrimaryAction(
            action=act,
            target_ref=e.ref,
            confidence=round(min(score + 0.1, 1.0), 2),
            needs_approval=needs_approval(e, page_type),
            preconditions=[],
        ))
    return actions


def detect_risk_flags(
    page_type: PageType,
    auth_state: AuthState,
    entities: list[Entity],
    html_text: str = "",
) -> list[RiskFlag]:
    """检测页面风险标记"""
    flags: list[RiskFlag] = []

    if auth_state == AuthState.LOGGED_IN:
        flags.append(RiskFlag.LOGIN_PRESENT)

    if page_type == PageType.FORM:
        flags.append(RiskFlag.FORM_SUBMIT)

    if page_type == PageType.LOGIN:
        flags.append(RiskFlag.PRIVATE)

    html_lower = html_text.lower() if html_text else ""
    if any(kw in html_lower for kw in _PAYMENT_KEYWORDS):
        flags.append(RiskFlag.PAYMENT)
    if any(kw in html_lower for kw in _CAPTCHA_KEYWORDS):
        flags.append(RiskFlag.CAPTCHA)
    if "<iframe" in html_lower and "sandbox" not in html_lower:
        flags.append(RiskFlag.IFRAME_UNTRUSTED)
    if any(e.name and any(kw in e.name.lower() for kw in _APPROVAL_KEYWORDS) for e in entities):
        flags.append(RiskFlag.DESTRUCTIVE)
    if any(e.name and "download" in e.name.lower() for e in entities):
        flags.append(RiskFlag.DOWNLOAD_UNKNOWN)

    # 去重保序
    seen = set()
    return [f for f in flags if not (f in seen or seen.add(f))]


def generate_summary(entities: list[Entity], page_type: PageType, site: str) -> str:
    """一句话摘要(给 LLM)"""
    counts: Counter = Counter(e.type for e in entities)
    top_types = ", ".join(f"{t.value}×{c}" for t, c in counts.most_common(3))
    return f"{site} {page_type.value} 页(共 {len(entities)} 个交互元素,{top_types})"


def build_page(
    snapshot_raw: dict,
    session_id: str,
    url: str,
    site: str,
    title: str,
    user_goal: str | None = None,
    html_text: str = "",
) -> PageObservation:
    """从 Playwright a11y snapshot 生成 page.json

    Args:
        snapshot_raw: Playwright `page.accessibility.snapshot()` 输出
        session_id: 当前 session
        url: 当前 URL
        site: 注册域
        title: 页面 title
        user_goal: 用户目标(可选)
        html_text: 页面 HTML 文本(可选,供 risk 检测)

    Returns:
        PageObservation(page.json v0.1)
    """
    # 1. 提取 entities(从 snapshot 的 refs 字典转)
    refs = snapshot_raw.get("refs", {}) or {}
    raw_entities = []
    for ref_str, info in refs.items():
        # ref 是 "e12" 格式,转成 Entity.ref 用的 "@e12"
        ref_full = f"@{ref_str}"
        etype = _a11y_role_to_entity_type(info.get("role", ""))
        ename = info.get("name", "").strip() or info.get("role", "")
        eid = f"e_{_slugify(ename)}_{ref_str}"
        raw_entities.append(Entity(
            id=eid[:80],  # 限制长度
            ref=ref_full,
            type=etype,
            name=ename,
            importance=0.5,  # placeholder,below recompute
        ))

    # 2. 算 importance(按位置)
    for i, e in enumerate(raw_entities):
        e.importance = compute_importance(e, i, len(raw_entities))

    # 3. 分类 page_type
    page_type = classify_page_type(url, title, raw_entities)

    # 4. 检测 auth_state
    auth_state = detect_auth_state(raw_entities, url)

    # 5. 主行动
    primary_actions = build_primary_actions(raw_entities, page_type, user_goal)

    # 6. 风险标记
    risk_flags = detect_risk_flags(page_type, auth_state, raw_entities, html_text)

    # 7. 摘要
    summary = generate_summary(raw_entities, page_type, site)

    # 8. memory hooks
    from uba.core.page import MemoryHooks, Evidence
    evidence = Evidence(
        a11y_snapshot_id=snapshot_raw.get("a11y_snapshot_id", "unknown"),
        screenshot_id=snapshot_raw.get("screenshot_id", "n/a"),
    )
    memory_hooks = MemoryHooks(
        site_playbook_key=f"{site}.{page_type.value}".replace("/", "_")[:128],
        episodic_tags=_extract_tags(user_goal),
    )

    # 9. PUG 扩展字段(报告 7 推荐,启发式自动填)
    regions = _derive_regions(raw_entities)
    interactables = _derive_interactables(raw_entities)
    state = _derive_state(raw_entities, auth_state, url)
    site_facts = _derive_site_facts(page_type, raw_entities, url)

    return PageObservation(
        session_id=session_id,
        url=url,
        site=site,
        page_type=page_type,
        auth_state=auth_state,
        user_goal=user_goal,
        summary=summary,
        entities=raw_entities,
        primary_actions=primary_actions,
        risk_flags=risk_flags,
        memory_hooks=memory_hooks,
        evidence=evidence,
        regions=regions,
        interactables=interactables,
        state=state,
        site_facts=site_facts,
    )


def _a11y_role_to_entity_type(a11y_role: str) -> EntityType:
    """Playwright a11y role → UBA EntityType"""
    mapping = {
        "button": EntityType.BUTTON,
        "link": EntityType.LINK,
        "textbox": EntityType.INPUT,
        "searchbox": EntityType.INPUT,
        "combobox": EntityType.SELECT,
        "checkbox": EntityType.CHECKBOX,
        "radio": EntityType.RADIO,
        "heading": EntityType.HEADING,
        "img": EntityType.IMAGE,
        "image": EntityType.IMAGE,
        "tab": EntityType.TAB,
        "menuitem": EntityType.MENU,
        "menu": EntityType.MENU,
        "form": EntityType.FORM,
    }
    return mapping.get(a11y_role.lower(), EntityType.TEXT)


def _slugify(s: str) -> str:
    """slugify:中文保留(Unicode),其他字符转 _"""
    import unicodedata
    # 把中文字符保留(转拼音太复杂,直接保留 unicode char)
    parts = re.split(r"[^a-zA-Z0-9_一-鿿]+", (s or "").lower())
    out = "_".join(p for p in parts if p).strip("_")[:48]
    return out or "node"


def _extract_tags(goal: str | None) -> list[str]:
    """从 user_goal 抽 episodic_tags(简单分词)"""
    if not goal:
        return []
    # 中文按 2 字切片,英文按空格
    tags = []
    parts = re.split(r"[\s,。、]+", goal)
    for p in parts:
        if len(p) >= 2:
            tags.append(p[:16])
    return tags[:8]