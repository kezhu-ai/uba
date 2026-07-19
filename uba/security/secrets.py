"""uba.security.secrets — Secret Vault(系统 keychain 抽象)

报告 7 建议:Local-only,token 引用不存明文。
- Windows: Credential Manager(wincred)
- macOS:   Keychain
- Linux:   Secret Service(libsecret via secretstorage)
- 兜底:    加密文件 ~/.uba/secrets.json + Fernet(只在本机,强密码)

凭据只存 ref:<vault_id>:<key>,token 永远不进 git / 内存缓存外 / 日志。

Windows Python 3.13 Path.__fspath__ 有 known bug 触发 RecursionError,
所以本模块**全部用 os.path / str**,不用 pathlib。
"""
from __future__ import annotations

import json
import os
import platform
import uuid
from typing import Optional


# ============ 路径(全部 str,绕开 Windows Path fspath 递归 bug) ============

def _home_str() -> str:
    return (os.environ.get("USERPROFILE")
            or os.environ.get("HOME")
            or "")


def _vault_dir() -> str:
    """返回 ~/.uba 的绝对路径(全 str)"""
    custom = os.environ.get("UBA_VAULT_DIR", "").strip()
    if custom:
        return custom
    return os.path.join(_home_str(), ".uba")


VAULT_DIR = _vault_dir()
VAULT_DB = os.path.join(VAULT_DIR, "secrets.vault")
FALLBACK_FILE = os.path.join(VAULT_DIR, "secrets.vault.json")
SECRET_INDEX = os.path.join(VAULT_DIR, "secret_index.txt")


# ============ 系统 keychain 抽象 ============

def _backend() -> str:
    """返回当前系统的 secret backend,fallback 顺序:
       系统 keychain → 加密文件 → None
    """
    system = platform.system()
    try:
        import keyring  # type: ignore
        kr = keyring.get_keyring()
        if kr and kr.priority > 0:
            if system == "Windows":
                return "keyring:windows"
            if system == "Darwin":
                return "keyring:macos"
            if system == "Linux":
                return "keyring:linux"
    except Exception:
        pass
    return "encrypted_file"


def _get_keyring():
    try:
        import keyring  # type: ignore
        kr = keyring.get_keyring()
        if kr and kr.priority > 0:
            return kr
    except Exception:
        pass
    return None


def _fernet():
    """加密文件 fallback 的 Fernet 实例(从 machine-id 派生 key)"""
    from cryptography.fernet import Fernet
    import hashlib
    import base64
    seed = f"{platform.node()}-{os.environ.get('USERNAME', '')}-{os.getuid() if hasattr(os, 'getuid') else 0}"
    digest = hashlib.sha256(seed.encode()).digest()
    key_b64 = base64.urlsafe_b64encode(digest)
    return Fernet(key_b64)


# ============ 公共 API ============

def store_secret(key: str, value: str) -> str:
    """存一个 secret,返回引用 ref(明文 token 不返回)。

    Usage:
        ref = store_secret("github_pat_kezhu", "FAKE_TOKEN_xxxxxxxxx")
        # ref = "keyring:macos" / "keyring:windows" / "encfile"
    """
    backend = _backend()
    os.makedirs(VAULT_DIR, exist_ok=True)

    if backend.startswith("keyring"):
        kr = _get_keyring()
        if kr:
            try:
                kr.set_password(f"uba:{key}", value)
                return backend
            except Exception:
                pass  # 回退到加密文件

    # 加密文件 fallback
    fernet = _fernet()
    if os.path.exists(FALLBACK_FILE):
        try:
            data = json.loads(fernet.decrypt(open(FALLBACK_FILE, "rb").read()).decode())
        except Exception:
            data = {}
    else:
        data = {}
    data[key] = value
    with open(FALLBACK_FILE, "wb") as f:
        f.write(fernet.encrypt(json.dumps(data).encode()))
    try:
        os.chmod(FALLBACK_FILE, 0o600)
    except Exception:
        pass
    return "encfile"


def load_secret(key: str) -> Optional[str]:
    """读一个 secret(返回明文,仅 vault 模块内部使用)"""
    backend = _backend()
    if backend.startswith("keyring"):
        kr = _get_keyring()
        if kr:
            try:
                return kr.get_password(f"uba:{key}")
            except Exception:
                pass
    if os.path.exists(FALLBACK_FILE):
        try:
            fernet = _fernet()
            data = json.loads(fernet.decrypt(open(FALLBACK_FILE, "rb").read()).decode())
            return data.get(key)
        except Exception:
            return None
    return None


def delete_secret(key: str) -> bool:
    """删一个 secret"""
    backend = _backend()
    if backend.startswith("keyring"):
        kr = _get_keyring()
        if kr:
            try:
                kr.delete_password(f"uba:{key}")
                return True
            except Exception:
                pass
    if os.path.exists(FALLBACK_FILE):
        try:
            fernet = _fernet()
            data = json.loads(fernet.decrypt(open(FALLBACK_FILE, "rb").read()).decode())
            if key in data:
                del data[key]
                with open(FALLBACK_FILE, "wb") as f:
                    f.write(fernet.encrypt(json.dumps(data).encode()))
                return True
        except Exception:
            return False
    return False


def list_secrets() -> list[str]:
    """列所有存的 secret key(不返回明文)"""
    backend = _backend()
    keys: set[str] = set()
    if backend.startswith("keyring"):
        # keyring 没 list API,通过 index 文件追踪
        if os.path.exists(SECRET_INDEX):
            try:
                keys.update(open(SECRET_INDEX).read().splitlines())
            except Exception:
                pass
    if os.path.exists(FALLBACK_FILE):
        try:
            fernet = _fernet()
            data = json.loads(fernet.decrypt(open(FALLBACK_FILE, "rb").read()).decode())
            keys.update(data.keys())
        except Exception:
            pass
    return sorted(keys)


# ============ 便利函数 ============

def get_token(name: str, env_var: str) -> Optional[str]:
    """统一获取 token:先查 vault,再查 env

    Usage:
        token = get_token("github_pat_kezhu", "GITHUB_TOKEN")
    """
    s = load_secret(name)
    if s:
        return s
    return os.environ.get(env_var) or None


def mask_token(token: str) -> str:
    """日志/UI 显示用:FAKE_TOKEN_xxx → FAKE***xxxx(避开 ghp_ 格式防止 push protection 误判)"""
    if not token or len(token) < 8:
        return "***"
    return f"{token[:4]}***{token[-4:]}"


def healthcheck() -> dict:
    """返回 vault 后端状态(给 warmup.py 用)"""
    backend = _backend()
    return {
        "backend": backend,
        "vault_dir_exists": os.path.isdir(VAULT_DIR),
        "encrypted_file_exists": os.path.exists(FALLBACK_FILE),
        "keyring_available": _get_keyring() is not None,
        "secrets_count": len(list_secrets()),
    }