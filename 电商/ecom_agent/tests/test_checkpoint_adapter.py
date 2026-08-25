import pytest

from core.checkpoint_adapter import (
    CheckpointAdapter, MemoryCheckpointBackend, default_adapter,
)
from core.exceptions import StateError


def test_save_and_load_latest():
    adapter = CheckpointAdapter()
    adapter.save("t1", {"messages": ["hi"], "step": 0})
    state = adapter.load("t1")
    assert state["messages"] == ["hi"]
    assert state["step"] == 0


def test_save_returns_checkpoint_id():
    adapter = CheckpointAdapter()
    ckpt_id = adapter.save("t1", {"x": 1})
    assert ckpt_id.startswith("ckpt_")


def test_load_by_id():
    adapter = CheckpointAdapter()
    id1 = adapter.save("t1", {"v": 1})
    id2 = adapter.save("t1", {"v": 2})
    state = adapter.load("t1", id1)
    assert state["v"] == 1
    state2 = adapter.load("t1", id2)
    assert state2["v"] == 2


def test_load_default_returns_latest():
    adapter = CheckpointAdapter()
    adapter.save("t1", {"v": 1})
    adapter.save("t1", {"v": 2})
    state = adapter.load("t1")
    assert state["v"] == 2


def test_load_nonexistent_raises():
    adapter = CheckpointAdapter()
    with pytest.raises(StateError):
        adapter.load("nonexistent")


def test_try_load_nonexistent_returns_none():
    adapter = CheckpointAdapter()
    assert adapter.try_load("nonexistent") is None


def test_list_checkpoints():
    adapter = CheckpointAdapter()
    adapter.save("t1", {"v": 1})
    adapter.save("t1", {"v": 2})
    ckpts = adapter.list_checkpoints("t1")
    assert len(ckpts) == 2
    assert all("id" in c and "ts" in c for c in ckpts)


def test_delete_all_by_thread():
    adapter = CheckpointAdapter()
    adapter.save("t1", {"v": 1})
    adapter.save("t1", {"v": 2})
    n = adapter.delete("t1")
    assert n == 2
    assert adapter.list_checkpoints("t1") == []


def test_delete_single_checkpoint():
    adapter = CheckpointAdapter()
    id1 = adapter.save("t1", {"v": 1})
    adapter.save("t1", {"v": 2})
    n = adapter.delete("t1", id1)
    assert n == 1
    ckpts = adapter.list_checkpoints("t1")
    assert len(ckpts) == 1


def test_save_empty_thread_id_raises():
    adapter = CheckpointAdapter()
    with pytest.raises(StateError):
        adapter.save("", {"v": 1})


def test_save_non_dict_state_raises():
    adapter = CheckpointAdapter()
    with pytest.raises(StateError):
        adapter.save("t1", "not a dict")  # type: ignore


def test_use_backend_switches():
    adapter = CheckpointAdapter()
    adapter.save("t1", {"v": 1})
    new_backend = MemoryCheckpointBackend()
    adapter.use_backend(new_backend)
    # 切换后新 backend 是空的
    assert adapter.try_load("t1") is None


def test_state_is_isolated_copy():
    """保存后外部修改不影响已存状态"""
    adapter = CheckpointAdapter()
    state = {"v": [1, 2]}
    adapter.save("t1", state)
    state["v"].append(3)
    loaded = adapter.load("t1")
    assert loaded["v"] == [1, 2]


def test_default_adapter_is_memory():
    assert isinstance(default_adapter.backend, MemoryCheckpointBackend)
