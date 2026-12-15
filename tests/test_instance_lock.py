import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
import main


def test_instance_lock_prevents_two_queue_workers(tmp_path):
    lock_path = tmp_path / "socialvault.lock"
    first = main.acquire_instance_lock(lock_path)
    try:
        import pytest
        with pytest.raises(SystemExit, match="Ya hay otra instancia"):
            main.acquire_instance_lock(lock_path)
    finally:
        first.close()

    second = main.acquire_instance_lock(lock_path)
    second.close()



def test_instance_lock_is_inherited_across_exec(tmp_path, monkeypatch):
    lock_path = tmp_path / "socialvault.lock"
    first = main.acquire_instance_lock(lock_path)
    main.preserve_instance_lock_for_exec(first)
    descriptor = first.fileno()
    assert os.get_inheritable(descriptor)
    assert os.environ["SOCIALVAULT_LOCK_FD"] == str(descriptor)

    duplicate = os.dup(descriptor)
    os.environ["SOCIALVAULT_LOCK_FD"] = str(duplicate)
    inherited = main.acquire_instance_lock(lock_path)
    assert inherited.fileno() == duplicate
    inherited.close()
    first.close()
