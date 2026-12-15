import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.services.storage_guard import StorageGuard


def test_storage_guard_warns_at_configured_percentage(tmp_path):
    root = tmp_path / "library"
    root.mkdir()
    (root / "video.mp4").write_bytes(b"x" * 80)
    guard = StorageGuard({
        "storage_limit_gb": 1 / (1024 ** 3) * 100,
        "storage_warning_percent": 75,
        "minimum_free_space_gb": 0,
    })
    result = guard.check(root, force=True)
    assert result.allowed is True
    assert result.warning is True


def test_storage_guard_blocks_when_library_limit_is_reached(tmp_path):
    root = tmp_path / "library"
    root.mkdir()
    (root / "video.mp4").write_bytes(b"x" * 100)
    guard = StorageGuard({
        "storage_limit_gb": 100 / (1024 ** 3),
        "storage_warning_percent": 85,
        "minimum_free_space_gb": 0,
    })
    result = guard.check(root, force=True)
    assert result.allowed is False
    assert "límite" in result.reason


def test_storage_guard_requires_external_mount_when_configured(tmp_path):
    root = tmp_path / "library"
    guard = StorageGuard({
        "require_download_mount": True,
        "download_mountpoint": str(tmp_path / "not-mounted"),
    })
    result = guard.check(root, force=True)
    assert result.allowed is False
    assert "no está montado" in result.reason


def test_storage_guard_counts_temporary_staging_directories(tmp_path):
    root = tmp_path / "library"
    root.mkdir()
    (root / ".socialvault-staging").mkdir()
    (root / ".socialvault-staging" / "temporary.mp4").write_bytes(b"x" * 100)
    guard = StorageGuard({"minimum_free_space_gb": 0})
    result = guard.check(root, force=True)
    assert result.used_bytes == 100

def test_storage_limit_includes_partial_downloads_in_staging(tmp_path):
    root = tmp_path / "library"
    staging = root / ".socialvault-staging-post"
    staging.mkdir(parents=True)
    (staging / "video.mp4.part").write_bytes(b"x" * 100)
    guard = StorageGuard({
        "storage_limit_gb": 100 / (1024 ** 3),
        "minimum_free_space_gb": 0,
    })
    result = guard.check(root, force=True)
    assert result.allowed is False
    assert result.used_bytes == 100


def test_storage_guard_blocks_library_path_outside_mounted_disk(tmp_path, monkeypatch):
    from socialvault.services import storage_guard

    mountpoint = tmp_path / "usb"
    mountpoint.mkdir()
    outside = tmp_path / "sd-card-library"
    monkeypatch.setattr(storage_guard.os.path, "ismount", lambda path: Path(path) == mountpoint)
    guard = StorageGuard({
        "require_download_mount": True,
        "download_mountpoint": str(mountpoint),
        "minimum_free_space_gb": 0,
    })
    result = guard.check(outside, force=True)
    assert result.allowed is False
    assert "fuera del disco montado" in result.reason
    assert not outside.exists()


def test_storage_guard_rejects_filesystem_root_as_usb_mountpoint(tmp_path, monkeypatch):
    from socialvault.services import storage_guard

    monkeypatch.setattr(storage_guard.os.path, "ismount", lambda path: True)
    guard = StorageGuard({
        "require_download_mount": True,
        "download_mountpoint": "/",
        "minimum_free_space_gb": 0,
    })
    result = guard.check(tmp_path / "library", force=True)
    assert result.allowed is False
    assert "demasiado amplio" in result.reason
    assert not (tmp_path / "library").exists()
