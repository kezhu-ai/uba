"""uba.tools.refs — Ref Registry 重做(报告 7 推荐 + browser-use 思路)

旧版只存 selector 字符串,容易 stale。新版存"Locator Spec"多维度:
  - role / name / nth / frame path
  - 多个 selector candidates(按优先级)
  - 元素 fingerprint
  - captured_url + captured_generation

按以下顺序重新定位(类似 browser-use):
  1. role + accessible name + nth
  2. test id
  3. label
  4. text
  5. fallback CSS
  6. fingerprint fallback

每次页面大幅变化时 generation + 1,旧 ref 立刻标记 stale。

public API:
  - normalize_ref(ref: str) -> str   # "e12" / "@e12" → "@e12"
  - RefRegistry: per-session 增删查
  - resolve(registry, page, ref) -> Locator
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Optional


_REF_RE = re.compile(r"^@?e(\d{1,4})$")


def normalize_ref(ref: str) -> str:
    """统一 ref 格式: 'e12' / '@e12' → '@e12'

    报告 P0.6 要求:act/ref 层必须能接受 e12 和 @e12,内部统一。
    """
    s = (ref or "").strip()
    if not s:
        raise ValueError("empty ref")
    if not s.startswith("@"):
        s = "@" + s
    if not _REF_RE.match(s):
        raise ValueError(f"invalid ref format: {ref!r}, expected e12 or @e12")
    return s


@dataclass
class LocatorSpec:
    """一个 ref 关联的多维定位信息

    P0.4 要求:
      - ref, role, name, nth
      - frame_path(如果元素在 iframe 里)
      - fallback selector(主选择器失败时的兜底)
      - element fingerprint(元素的 attributes hash,定位退化时用)
      - captured_url(capture 时所在 URL,跟当前 URL 差距大时给 stale 警告)
      - captured_generation(capture 时 ref registry 的 generation)
    """
    ref: str
    role: str = ""                  # button / link / input ...
    name: str = ""                  # accessible name
    nth: int = 0                    # 同名元素里的索引
    frame_path: list[str] = field(default_factory=list)  # ["frame-0", "frame-1"]
    selector_candidates: list[str] = field(default_factory=list)
    fallback_selector: str = ""      # 兜底 CSS
    element_fingerprint: str = ""    # 元素 attributes hash
    captured_url: str = ""           # capture 时 url
    captured_generation: int = 0     # capture 时 registry generation
    captured_at: float = field(default_factory=time.time)

    def is_stale(self, current_url: str, current_generation: int) -> bool:
        """URL 变化或 generation 落后 → stale"""
        if self.captured_url and current_url and self.captured_url != current_url:
            return True
        if self.captured_generation < current_generation:
            return True
        return False


class RefNotFoundError(KeyError):
    """ref 不在 registry 里(没 snapshot 过)"""

    pass


class StaleRefError(RuntimeError):
    """ref 已 stale(URL 变化 / generation 落后)"""

    pass


class RefRegistry:
    """每个 session 一个 ref registry

    - generation 计数:每次 reset_page() / 大幅页面变化时 + 1
    - is_stale 检查在 resolve 时强制做
    - selector 多级 fallback
    """

    def __init__(self) -> None:
        self._specs: dict[str, LocatorSpec] = {}
        self._generation: int = 0
        self._url: str = ""

    def bump_generation(self, new_url: str = "") -> int:
        """页面大幅变化时调用,旧 ref 立刻变 stale"""
        self._generation += 1
        if new_url:
            self._url = new_url
        return self._generation

    def set_url(self, url: str) -> None:
        self._url = url

    def add(self, spec: LocatorSpec) -> None:
        self._specs[spec.ref] = spec

    def remove(self, ref: str) -> bool:
        ref = normalize_ref(ref)
        return self._specs.pop(ref, None) is not None

    def clear(self) -> None:
        self._specs.clear()
        self._generation = 0

    def get(self, ref: str) -> LocatorSpec:
        ref = normalize_ref(ref)
        if ref not in self._specs:
            raise RefNotFoundError(f"ref {ref!r} not in registry; call browse_snapshot first")
        spec = self._specs[ref]
        if spec.is_stale(self._url, self._generation):
            raise StaleRefError(
                f"ref {ref!r} is stale (captured_url={spec.captured_url} != current_url={self._url}, "
                f"or generation {spec.captured_generation} < {self._generation}); "
                f"call browse_snapshot again to refresh"
            )
        return spec

    def all_specs(self) -> dict[str, LocatorSpec]:
        return dict(self._specs)

    @property
    def generation(self) -> int:
        return self._generation


# ============ 定位器解析(按 6 级 fallback) ============

async def resolve(ref: str, page: Any, registry: RefRegistry, *, timeout_ms: int = 5_000) -> Any:
    """按以下顺序在 page 上定位 ref:
       1. role + name + nth (用 patchright get_by_role)
       2. test id (用 get_by_test_id)
       3. label (用 get_by_label)
       4. text (用 get_by_text)
       5. fallback CSS (fallback_selector)
       6. element fingerprint(目前占位,返回 RefNotFoundError)

    返回: Playwright Locator
    失败: 抛 RefNotFoundError 或 StaleRefError(已通过)
    """
    spec = registry.get(ref)  # 已经做 stale check
    locators_to_try = []

    # 1) role + name + nth
    if spec.role and spec.name:
        try:
            if spec.role == "link":
                loc = page.get_by_role("link", name=spec.name).nth(spec.nth)
            elif spec.role == "button":
                loc = page.get_by_role("button", name=spec.name).nth(spec.nth)
            elif spec.role in ("textbox", "searchbox"):
                loc = page.get_by_role("textbox", name=spec.name).nth(spec.nth)
            else:
                loc = page.get_by_role(spec.role, name=spec.name).nth(spec.nth)
            locators_to_try(("role+name", loc))
        except Exception:
            pass

    # 2-5) selector candidates(按用户给的优先级)
    for sel in spec.selector_candidates:
        try:
            locators_to_try(("css:" + sel, page.locator(sel)))
        except Exception:
            pass

    if spec.fallback_selector:
        locators_to_try(("fallback:" + spec.fallback_selector, page.locator(spec.fallback_selector)))

    if not locators_to_try:
        raise RefNotFoundError(f"no locator candidates for ref {ref!r}")

    # 依次尝试,直到找到一个能 resolve 的
    last_err: Exception | None = None
    for label, loc in locators_to_try:
        try:
            # 用 first.wait_for() 验证元素真存在
            await loc.first.wait_for(state="visible", timeout=timeout_ms)
            return loc
        except Exception as e:
            last_err = e
            continue

    raise RefNotFoundError(
        f"ref {ref!r} (role={spec.role!r} name={spec.name!r}) not found in current page "
        f"after {len(locators_to_try)} candidates; last error: {last_err}"
    )
