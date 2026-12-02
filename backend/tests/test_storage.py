import pytest

from app.services.storage import LocalStorage, new_key


def test_local_storage_round_trip(tmp_path):
    s = LocalStorage(tmp_path)
    key = new_key("Call Recording.WAV")
    assert key.endswith(".wav") and "/" not in key
    s.save(key, b"data", "audio/wav")
    assert s.read(key) == b"data"
    s.delete(key)
    s.delete(key)  # idempotent
    assert not (tmp_path / key).exists()


@pytest.mark.parametrize("key", ["../escape.txt", "sub/dir.txt", "/etc/passwd"])
def test_local_storage_rejects_path_traversal(tmp_path, key):
    with pytest.raises(ValueError):
        LocalStorage(tmp_path / "store").read(key)
