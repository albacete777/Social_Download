import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from socialvault.services.instagram_archive import save_instagram_archive


def test_instagram_archive_writes_description_and_html(tmp_path):
    media = tmp_path / "Post [abc].jpg"
    media.write_bytes(b"image")
    txt, html = save_instagram_archive(
        tmp_path,
        {"id": "abc", "title": "Foto", "description": "Hola <mundo>", "webpage_url": "https://www.instagram.com/p/abc/"},
        {"path": str(media), "info": {}},
    )
    assert "Hola <mundo>" in txt.read_text(encoding="utf-8")
    html_content = html.read_text(encoding="utf-8")
    assert "Hola &lt;mundo&gt;" in html_content
    assert "https://www.instagram.com/p/abc/" in html_content
    assert "Post [abc].jpg" in html_content


def test_rate_limit_detection():
    from socialvault.services.ytdlp_downloader import _is_rate_limit_error
    assert _is_rate_limit_error(RuntimeError("HTTP Error 429: Too Many Requests"))
    assert not _is_rate_limit_error(RuntimeError("HTTP Error 403: Forbidden"))
