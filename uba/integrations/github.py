"""uba.integrations.github — GitHub App Device Flow 集成

报告 7 建议:长期集成用 GitHub App(细粒度 + 短期令牌),不用 PAT 网页自动化。

Device Flow 流程(GitHub 推荐 for CLI/headless agent):
  1) agent 调 POST /login/device/code → 拿 device_code + user_code + verification_uri
  2) agent 告诉用户:打开 verification_uri,输入 user_code
  3) agent 轮询 POST /login/oauth/access_token → 拿 access_token
  4) token 通过 Secret Vault 存储(明文不落盘)
  5) 后续所有 GitHub API 调用走这个 access_token

凭据(用户申请一次):
  - GITHUB_APP_CLIENT_ID    (env 变量)
  - GITHUB_APP_CLIENT_SECRET (env 变量,可选 for Device Flow)
  - GITHUB_APP_NAME          (display 用,如 "UBA by kezhu-ai")

注意:
  - Device Flow 适合 **本机 agent**(无后端服务)
  - 短期 token(1 小时),refresh 需要 GitHub App 支持
  - 默认不 scope,需要 GitHub App 配置过
"""
from __future__ import annotations

import json
import os
import time
import webbrowser
from pathlib import Path
from typing import Any, Optional

import httpx

from uba.security.secrets import store_secret, load_secret, get_token, mask_token


DEVICE_CODE_URL = "https://github.com/login/device/code"
ACCESS_TOKEN_URL = "https://github.com/login/oauth/access_token"
API_BASE = "https://api.github.com"

POLL_INTERVAL = 5  # 秒
TIMEOUT = 600  # 10 分钟


def _client_id() -> str:
    cid = os.environ.get("GITHUB_APP_CLIENT_ID", "").strip()
    if not cid:
        raise ValueError(
            "GITHUB_APP_CLIENT_ID 未设置。请在 https://github.com/settings/apps/new 创建 GitHub App 并 export。"
        )
    return cid


def _client_secret() -> str:
    return os.environ.get("GITHUB_APP_CLIENT_SECRET", "").strip()


def request_device_code(scopes: list[str] | None = None) -> dict:
    """第一步:申请 device code

    Returns:
        {
            "device_code": str,    # 内部轮询用
            "user_code": str,      # 给用户在浏览器输入
            "verification_uri": str,  # 用户访问的 URL
            "expires_in": int,
            "interval": int,       # 轮询间隔秒
        }
    """
    if scopes is None:
        scopes = ["repo", "read:user"]  # 默认 scope
    r = httpx.post(
        DEVICE_CODE_URL,
        headers={"Accept": "application/json"},
        data={"client_id": _client_id(), "scope": " ".join(scopes)},
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def poll_access_token(device_code: str, interval: int = POLL_INTERVAL,
                       timeout: int = TIMEOUT) -> dict:
    """第二步:轮询换 access token

    Raises:
        TimeoutError: 用户在 timeout 内没完成授权
    """
    start = time.time()
    payload = {
        "client_id": _client_id(),
        "device_code": device_code,
        "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
    }
    secret = _client_secret()
    if secret:
        payload["client_secret"] = secret

    while time.time() - start < timeout:
        time.sleep(interval)
        r = httpx.post(ACCESS_TOKEN_URL, headers={"Accept": "application/json"},
                        data=payload, timeout=30)
        data = r.json()

        if "access_token" in data:
            return data
        err = data.get("error")
        if err in ("authorization_pending", "slow_down"):
            if err == "slow_down":
                interval = min(interval + 5, 30)  # 退避
            continue
        if err == "expired_token":
            raise TimeoutError("device_code 过期,请重新调用 request_device_code()")
        if err == "access_denied":
            raise PermissionError("用户拒绝授权")
        raise RuntimeError(f"Device Flow 错误: {err} - {data.get('error_description', '')}")

    raise TimeoutError(f"用户 {timeout}s 内未完成 Device Flow 授权")


def authorize(scopes: list[str] | None = None, open_browser: bool = True,
              secret_name: str = "github_app_user") -> dict:
    """Device Flow 完整流程:申请 → 提示用户 → 轮询 → 存 vault

    Args:
        scopes: GitHub App 授权 scope,默认 ["repo", "read:user"]
        open_browser: 是否自动打开 verification_uri
        secret_name: vault 里存的 key 名

    Returns:
        {"access_token": str, "scope": str, "token_type": "bearer"}
    """
    print("[1/3] 申请 device code...")
    dc = request_device_code(scopes)
    print(f"[2/3] 请在浏览器打开 {dc['verification_uri']}")
    print(f"      输入 user_code: {dc['user_code']}")
    print(f"      (有效期 {dc.get('expires_in', 900)}s,我会每 {dc.get('interval', 5)}s 轮询)")
    if open_browser:
        try:
            webbrowser.open(dc["verification_uri"])
        except Exception:
            pass  # 浏览器开不了就手动

    print("[3/3] 等待你授权...")
    result = poll_access_token(dc["device_code"], interval=dc.get("interval", POLL_INTERVAL),
                                timeout=dc.get("expires_in", TIMEOUT))

    # 存进 vault(明文 token 不落盘)
    store_secret(secret_name, result["access_token"])
    print(f"✅ 授权成功!token 已存到 vault({mask_token(result['access_token'])})")
    return result


def get_authorization(secret_name: str = "github_app_user") -> Optional[str]:
    """从 vault 读 GitHub token(vault 没有就 None)"""
    return load_secret(secret_name) or get_token("github_pat_kezhu", "GITHUB_TOKEN")


def _client() -> httpx.Client:
    """构造鉴权 client"""
    token = get_authorization()
    if not token:
        return None
    return httpx.Client(
        base_url=API_BASE,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        timeout=30,
    )


# ============ GitHub API 操作(报告建议的 3 个: star / fork / create repo) ============

def get_user() -> dict:
    """GET /user — 当前用户信息"""
    c = _client()
    if not c:
        return {"error": "未授权,先调 authorize() 或 export GITHUB_TOKEN"}
    r = c.get("/user")
    r.raise_for_status()
    return r.json()


def star_repo(owner: str, repo: str) -> dict:
    """PUT /user/starred/{owner}/{repo}"""
    c = _client()
    if not c:
        return {"error": "未授权"}
    r = c.put(f"/user/starred/{owner}/{repo}")
    return {"status": r.status_code, "starred": r.status_code == 204}


def unstar_repo(owner: str, repo: str) -> dict:
    """DELETE /user/starred/{owner}/{repo}"""
    c = _client()
    if not c:
        return {"error": "未授权"}
    r = c.delete(f"/user/starred/{owner}/{repo}")
    return {"status": r.status_code, "unstarred": r.status_code == 204}


def fork_repo(owner: str, repo: str) -> dict:
    """POST /repos/{owner}/{repo}/forks"""
    c = _client()
    if not c:
        return {"error": "未授权"}
    r = c.post(f"/repos/{owner}/{repo}/forks")
    r.raise_for_status()
    return r.json()


def create_repo(name: str, private: bool = False, description: str = "") -> dict:
    """POST /user/repos — 当前用户下创建仓库"""
    c = _client()
    if not c:
        return {"error": "未授权"}
    r = c.post("/user/repos", json={
        "name": name,
        "private": private,
        "description": description,
    })
    r.raise_for_status()
    return r.json()


def search_repos(query: str, per_page: int = 10) -> dict:
    """GET /search/repositories — 公开搜索(无需 token)"""
    r = httpx.get(
        f"{API_BASE}/search/repositories",
        params={"q": query, "per_page": per_page},
        headers={"Accept": "application/vnd.github+json"},
        timeout=30,
    )
    r.raise_for_status()
    return r.json()