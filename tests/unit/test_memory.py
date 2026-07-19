"""UBA Memory OS 测试(episodic / playbooks / preferences)"""

import tempfile
from pathlib import Path

import pytest

from uba.memory.episode import new_episode
from uba.memory.playbooks import SitePlaybook, PlaybookStore
from uba.memory.preferences import Preference, PreferenceStore
from uba.memory.store import MemoryStore, Episode


@pytest.fixture
def tmp_db(tmp_path):
    """每个测试用独立临时 SQLite db"""
    return tmp_path / "memory.db"


def test_episode_save_load(tmp_db):
    store = MemoryStore(db_path=tmp_db)
    ep = Episode(
        id="ep_test_001",
        site="example.com",
        goal="test",
        steps=[{"action": "click", "target": "@e1"}],
        result="success",
    )
    store.save(ep)
    got = store.get("ep_test_001")
    assert got is not None
    assert got.site == "example.com"
    assert got.goal == "test"
    assert got.steps[0]["action"] == "click"
    assert got.result == "success"


def test_episode_list_by_site(tmp_db):
    store = MemoryStore(db_path=tmp_db)
    for i in range(3):
        ep = Episode(id=f"ep_{i}", site="zhihu.com", goal=f"q{i}",
                     steps=[], result="success")
        store.save(ep)
    for i in range(2):
        ep = Episode(id=f"ep_other_{i}", site="other.com", goal=f"q{i}",
                     steps=[], result="success")
        store.save(ep)
    zhihu = store.list_by_site("zhihu.com")
    assert len(zhihu) == 3
    assert all(ep.site == "zhihu.com" for ep in zhihu)


def test_new_episode_generates_uuid():
    ep = new_episode(site="test.com", goal="test")
    assert ep.id  # not empty
    assert ep.site == "test.com"
    assert ep.steps == []


def test_playbook_upsert(tmp_db):
    store = PlaybookStore(db_path=tmp_db)
    pb = SitePlaybook(
        key="github.repository",
        site="github.com",
        page_type="repository",
        pattern="顶部有 tabs",
        recommended_refs={"e12": "Star"},
        risk_notes=["login_state_present"],
    )
    store.upsert(pb)
    got = store.get("github.repository")
    assert got is not None
    assert got.recommended_refs["e12"] == "Star"
    assert got.risk_notes == ["login_state_present"]


def test_playbook_upsert_update(tmp_db):
    store = PlaybookStore(db_path=tmp_db)
    pb1 = SitePlaybook(key="k", site="s", page_type="p", success_count=1)
    pb2 = SitePlaybook(key="k", site="s", page_type="p", success_count=5)
    store.upsert(pb1)
    store.upsert(pb2)
    got = store.get("k")
    assert got.success_count == 5


def test_playbook_outcome_recording(tmp_db):
    store = PlaybookStore(db_path=tmp_db)
    pb = SitePlaybook(key="k", site="s", page_type="p")
    store.upsert(pb)
    store.record_outcome("k", success=True)
    store.record_outcome("k", success=True)
    store.record_outcome("k", success=False)
    got = store.get("k")
    assert got.success_count == 2
    assert got.failure_count == 1
    assert got.last_used_at is not None


def test_preference_set_get(tmp_db):
    store = PreferenceStore(db_path=tmp_db)
    pref = Preference(namespace="default", key="language", value="zh-CN", confidence=0.9)
    store.set(pref)
    got = store.get("default", "language")
    assert got is not None
    assert got.value == "zh-CN"
    assert got.confidence == 0.9


def test_preference_all_dict(tmp_db):
    store = PreferenceStore(db_path=tmp_db)
    for k, v in [("language", "zh-CN"), ("theme", "dark"), ("max_results", "10")]:
        store.set(Preference(namespace="default", key=k, value=v))
    d = store.all_dict()
    assert d == {"language": "zh-CN", "theme": "dark", "max_results": "10"}


def test_preference_namespace_isolation(tmp_db):
    store = PreferenceStore(db_path=tmp_db)
    store.set(Preference(namespace="user_a", key="lang", value="en"))
    store.set(Preference(namespace="user_b", key="lang", value="zh"))
    assert store.get("user_a", "lang").value == "en"
    assert store.get("user_b", "lang").value == "zh"