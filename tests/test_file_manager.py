import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.services.file_manager import download_directory


def test_download_directory_uses_selected_root(tmp_path):
    root = tmp_path / "my videos"
    destination = download_directory(root, "Creator Name", "youtube")
    assert destination == root / "Creator Name" / "youtube" / "videos"
    assert destination.is_dir()


def test_download_directory_rejects_unknown_platform(tmp_path):
    with pytest.raises(ValueError, match="Plataforma"):
        download_directory(tmp_path, "Creator", "unknown")
