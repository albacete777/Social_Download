import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from socialvault.services import ytdlp_downloader


class FakeYoutubeDL:
    def __init__(self, options):
        self.options = options
        self.output = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def extract_info(self, url, download):
        template = self.options["outtmpl"]
        self.output = Path(template.replace("%(title).150B", "Título: correcto").replace("[%(id)s]", "[post123]").replace("%(ext)s", "mp4"))
        self.output.write_bytes(b"valid video bytes")
        return {"id": "post123", "title": "Título: correcto", "ext": "mp4"}

    def prepare_filename(self, info):
        return self.output


def test_downloader_uses_extractor_title_and_publishes_only_final_named_file(tmp_path, monkeypatch):
    monkeypatch.setattr(ytdlp_downloader, "YoutubeDL", FakeYoutubeDL)
    result = ytdlp_downloader.YtDlpDownloader({}).download(
        "https://example.test/video", tmp_path, "post123", title="Título antiguo", platform="youtube"
    )

    final = Path(result["path"])
    assert final.exists()
    assert final.name == "Título_ correcto [post123].mp4"
    assert final.parent.name == "Título_ correcto [post123]"
    assert final.read_bytes() == b"valid video bytes"
    assert result["size_bytes"] == len(b"valid video bytes")
    assert len(result["sha256"]) == 64
    assert not list(tmp_path.glob(".socialvault-*"))


def test_downloader_never_overwrites_different_existing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(ytdlp_downloader, "YoutubeDL", FakeYoutubeDL)
    folder = tmp_path / "Título_ correcto [post123]"
    folder.mkdir()
    original = folder / "Título_ correcto [post123].mp4"
    original.write_bytes(b"different existing bytes")

    result = ytdlp_downloader.YtDlpDownloader({}).download(
        "https://example.test/video", tmp_path, "post123", title="Título antiguo", platform="youtube"
    )

    assert Path(result["path"]).name == "Título_ correcto [post123] (2).mp4"
    assert original.read_bytes() == b"different existing bytes"
