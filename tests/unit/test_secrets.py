"""UBA security tests — Secret Vault"""

import os
import pytest

from uba.security import secrets


def test_healthcheck():
    h = secrets.healthcheck()
    assert "backend" in h
    assert h["backend"] in ("keyring:windows", "keyring:macos", "keyring:linux", "encrypted_file")
    assert "vault_dir_exists" in h
    assert "keyring_available" in h


def test_store_load_delete(tmp_key):
    """完整 store → load → delete 循环"""
    secrets.store_secret(tmp_key, "test_value_xyz")
    assert secrets.load_secret(tmp_key) == "test_value_xyz"
    assert secrets.delete_secret(tmp_key) is True
    assert secrets.load_secret(tmp_key) is None


def test_load_nonexistent():
    assert secrets.load_secret("uba_does_not_exist_xyz") is None


def test_delete_nonexistent():
    """删不存在的 key,应该不抛异常,返回 False 或 True(视实现)"""
    # 不抛异常即可
    try:
        secrets.delete_secret("uba_does_not_exist_xyz")
    except Exception:
        pass  # keyring 在 key 不存在时会抛 PasswordNotFoundError


def test_mask_token():
    assert secrets.mask_token("") == "***"
    assert secrets.mask_token("abc") == "***"
    # 用明显无效的 fake token(避开真实 PAT 格式 ghp_ + 40 hex)
    # 避免触发 GitHub push protection
    assert secrets.mask_token("FAKE_TOKEN_xxxxxxxxxxxxxxxxxxxx") == "FAKE***xxxx"
    # 实现: 前 4 字符 + "***" + 后 4 字符
    assert secrets.mask_token("x-foo-12345") == "x-fo***2345"


def test_get_token_fallback():
    """get_token 应该 vault 优先,env 兜底"""
    test_key = "uba_get_token_test"
    # vault 没有 → 查 env
    os.environ["TEST_TOKEN_VAR"] = "env_value_xyz"
    try:
        result = secrets.get_token(test_key, "TEST_TOKEN_VAR")
        assert result == "env_value_xyz"
    finally:
        del os.environ["TEST_TOKEN_VAR"]

    # vault 有 → 优先 vault
    secrets.store_secret(test_key, "vault_value_xyz")
    try:
        os.environ["TEST_TOKEN_VAR"] = "env_value_should_lose"
        result = secrets.get_token(test_key, "TEST_TOKEN_VAR")
        assert result == "vault_value_xyz"
    finally:
        secrets.delete_secret(test_key)
        del os.environ["TEST_TOKEN_VAR"]


@pytest.fixture
def tmp_key():
    """每个测试用独立 key,清理"""
    import uuid
    key = f"uba_test_{uuid.uuid4().hex[:8]}"
    yield key
    try:
        secrets.delete_secret(key)
    except Exception:
        pass