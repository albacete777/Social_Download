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


def test_youtube_shorts_use_separate_folder_inside_selected_root(tmp_path):
    root = tmp_path / "usb-library"
    destination = download_directory(root, "Creator Name", "youtube", content_type="shorts")
    assert destination == root / "Creator Name" / "youtube" / "shorts"
    assert destination.is_dir()


def test_non_shorts_stay_in_videos_folder(tmp_path):
    root = tmp_path / "usb-library"
    destination = download_directory(root, "Creator Name", "youtube", content_type="videos")
    assert destination == root / "Creator Name" / "youtube" / "videos"


def test_instagram_defaults_to_publicaciones(tmp_path):
    root = tmp_path / "usb-library"
    destination = download_directory(root, "Creator", "instagram")
    assert destination == root / "Creator" / "instagram" / "publicaciones"


def test_instagram_reels_and_posts_have_separate_directories(tmp_path):
    root = tmp_path / "usb-library"
    reels = download_directory(root, "Creator", "instagram", content_type="reels")
    posts = download_directory(root, "Creator", "instagram", content_type="publicaciones")
    assert reels == root / "Creator" / "instagram" / "reels"
    assert posts == root / "Creator" / "instagram" / "publicaciones"


def test_tiktok_uses_videos_directory(tmp_path):
    root = tmp_path / "usb-library"
    assert download_directory(root, "Creator", "tiktok") == root / "Creator" / "tiktok" / "videos"


def test_rejects_invalid_platform_content_type(tmp_path):
    with pytest.raises(ValueError, match="Tipo de contenido"):
        download_directory(tmp_path, "Creator", "youtube", content_type="reels")
