import sys
from pathlib import Path
from unittest.mock import patch, MagicMock
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.services.ytdlp_downloader import YtDlpDownloader

def test_downloader_uses_ytdlp_api(tmp_path):
    fake_file = tmp_path / "post.mp4"
    fake_file.write_bytes(b"video")
    info = {"id": "post", "title": "test"}
    with patch("socialvault.services.ytdlp_downloader.YoutubeDL") as ydl:
        instance = ydl.return_value.__enter__.return_value
        instance.extract_info.return_value = info
        instance.prepare_filename.return_value = str(fake_file)
        result = YtDlpDownloader({"quality":"best"}).download("https://example.com/v", tmp_path, "post")
    assert result["size_bytes"] == 5
