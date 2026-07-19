"""UBA GitHub App Device Flow tests"""

import os
from unittest.mock import patch, MagicMock

import pytest
import httpx

from uba.integrations import github


def test_request_device_code_missing_client_id():
    """没 GITHUB_APP_CLIENT_ID 应该报错"""
    with patch.dict(os.environ, {}, clear=True):
        os.environ.pop("GITHUB_APP_CLIENT_ID", None)
        with pytest.raises(ValueError, match="GITHUB_APP_CLIENT_ID"):
            github.request_device_code()


def test_request_device_code_success():
    """正常返回 dict"""
    fake_resp = MagicMock()
    fake_resp.json.return_value = {
        "device_code": "abc123",
        "user_code": "WDJB-MJHT",
        "verification_uri": "https://github.com/login/device",
        "expires_in": 900,
        "interval": 5,
    }
    fake_resp.raise_for_status = MagicMock()
    with patch.dict(os.environ, {"GITHUB_APP_CLIENT_ID": "test_client_id"}):
        with patch("httpx.post", return_value=fake_resp):
            r = github.request_device_code()
    assert r["device_code"] == "abc123"
    assert r["user_code"] == "WDJB-MJHT"
    assert r["interval"] == 5


def test_get_authorization_no_token():
    """没授权时,get_authorization 返回 None"""
    with patch.dict(os.environ, {}, clear=True):
        # vault 没存 + env 没设
        result = github.get_authorization("uba_does_not_exist_xyz")
    # 可能是 None 或 空字符串
    assert result is None or result == ""


def test_star_repo_no_auth():
    """没 token 时返回 error"""
    with patch.dict(os.environ, {}, clear=True):
        result = github.star_repo("foo", "bar")
    assert "error" in result


def test_get_user_no_auth():
    """没 token 时返回 error"""
    with patch.dict(os.environ, {}, clear=True):
        result = github.get_user()
    assert "error" in result