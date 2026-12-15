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


class FakeCarouselYoutubeDL(FakeYoutubeDL):
    def extract_info(self, url, download):
        template = self.options["outtmpl"]
        first = Path(template.replace("%(title).150B", "Carrusel").replace("[%(id)s]", "[child-media-a]").replace("%(ext)s", "jpg"))
        second = Path(template.replace("%(title).150B", "Carrusel").replace("[%(id)s]", "[child-media-b]").replace("%(ext)s", "mp4"))
        first.write_bytes(b"image one")
        second.write_bytes(b"video two")
        self.output = first
        return {"id": "post123", "title": "Carrusel", "_type": "playlist", "entries": [{}, {}]}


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


def test_instagram_carousel_keeps_every_media_item_in_publication_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(ytdlp_downloader, "YoutubeDL", FakeCarouselYoutubeDL)
    result = ytdlp_downloader.YtDlpDownloader({}).download(
        "https://www.instagram.com/p/post123/", tmp_path, "post123", title="Carrusel", platform="instagram"
    )
    files = result["files"]
    assert len(files) == 2
    assert [Path(item["path"]).name for item in files] == [
        "Carrusel [post123] (01).jpg",
        "Carrusel [post123] (02).mp4",
    ]
    assert all(Path(item["path"]).exists() for item in files)


def test_downloader_refuses_to_create_destination_when_usb_is_missing(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(
        ytdlp_downloader,
        "storage_mount_error",
        lambda root, settings: "El almacenamiento externo no está montado.",
    )
    destination = tmp_path / "usb" / "Creator" / "youtube" / "videos"
    with pytest.raises(RuntimeError, match="no está montado"):
        ytdlp_downloader.YtDlpDownloader({"require_download_mount": True}).download(
            "https://example.test/video", destination, "post123", title="Title", platform="youtube"
        )
    assert not destination.exists()


class FailingPartialYoutubeDL(FakeYoutubeDL):
    def extract_info(self, url, download):
        template = self.options["outtmpl"]
        partial = Path(template.replace("%(title).150B", "Interrupted").replace("[%(id)s]", "[post123]").replace("%(ext)s", "mp4") + ".part")
        partial.write_bytes(b"partial video bytes")
        raise RuntimeError("temporary network interruption")


def test_interrupted_download_keeps_private_staging_for_retry(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(ytdlp_downloader, "YoutubeDL", FailingPartialYoutubeDL)
    downloader = ytdlp_downloader.YtDlpDownloader({})
    with pytest.raises(RuntimeError, match="network interruption"):
        downloader.download(
            "https://example.test/video", tmp_path, "post123", title="Title", platform="youtube"
        )

    staging = list(tmp_path.glob(".socialvault-staging-*"))
    assert len(staging) == 1
    assert list(staging[0].glob("*.part"))[0].read_bytes() == b"partial video bytes"

    monkeypatch.setattr(ytdlp_downloader, "YoutubeDL", FakeYoutubeDL)
    result = downloader.download(
        "https://example.test/video", tmp_path, "post123", title="Title", platform="youtube"
    )
    assert Path(result["path"]).is_file()
    assert not list(tmp_path.glob(".socialvault-staging-*"))


class InspectingYoutubeDL(FakeYoutubeDL):
    last_options = None

    def __init__(self, options):
        super().__init__(options)
        type(self).last_options = options


def test_custom_ytdlp_options_cannot_override_private_staging_or_resume_safety(tmp_path, monkeypatch):
    monkeypatch.setattr(ytdlp_downloader, "YoutubeDL", InspectingYoutubeDL)
    settings = {
        "ytdlp_options": {
            "outtmpl": str(tmp_path / "outside" / "%(title)s.%(ext)s"),
            "noplaylist": False,
            "continuedl": False,
            "overwrites": True,
            "progress_hooks": [],
            "format": "worst",
        }
    }
    result = ytdlp_downloader.YtDlpDownloader(settings).download(
        "https://example.test/video", tmp_path, "post123", title="Title", platform="youtube"
    )
    options = InspectingYoutubeDL.last_options
    assert ".socialvault-staging-" in options["outtmpl"]
    assert options["noplaylist"] is True
    assert options["continuedl"] is True
    assert options["overwrites"] is False
    assert len(options["progress_hooks"]) == 1
    assert options["format"] != "worst"
    assert Path(result["path"]).is_file()
    assert not (tmp_path / "outside").exists()


class ProgressHookYoutubeDL(FakeYoutubeDL):
    def extract_info(self, url, download):
        info = super().extract_info(url, download)
        self.options["progress_hooks"][0]({"status": "downloading", "filename": str(self.output)})
        return info


def test_downloader_stops_when_in_progress_file_reaches_storage_limit(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(ytdlp_downloader, "YoutubeDL", ProgressHookYoutubeDL)
    settings = {
        "minimum_free_space_gb": 0,
        "storage_limit_gb": 1 / (1024 ** 3),
    }
    with pytest.raises(RuntimeError, match="límite"):
        ytdlp_downloader.YtDlpDownloader(settings).download(
            "https://example.test/video", tmp_path, "post123", title="Title", platform="youtube"
        )
    assert list(tmp_path.glob(".socialvault-staging-*"))
    assert not list(tmp_path.glob("Title [post123]"))


class InspectingCarouselYoutubeDL(FakeCarouselYoutubeDL):
    last_options = None

    def __init__(self, options):
        super().__init__(options)
        type(self).last_options = options


def test_instagram_carousel_does_not_disable_playlist_extraction(tmp_path, monkeypatch):
    monkeypatch.setattr(ytdlp_downloader, "YoutubeDL", InspectingCarouselYoutubeDL)
    result = ytdlp_downloader.YtDlpDownloader({}).download(
        "https://www.instagram.com/p/post123/", tmp_path, "post123", title="Carrusel", platform="instagram"
    )
    assert InspectingCarouselYoutubeDL.last_options["noplaylist"] is False
    assert len(result["files"]) == 2


class IncompleteCarouselYoutubeDL(FakeCarouselYoutubeDL):
    def extract_info(self, url, download):
        template = self.options["outtmpl"]
        first = Path(template.replace("%(title).150B", "Carrusel").replace("[%(id)s]", "[child-media-a]").replace("%(ext)s", "jpg"))
        first.write_bytes(b"image one")
        self.output = first
        return {"id": "post123", "title": "Carrusel", "_type": "playlist", "entries": [{}, {}]}


def test_incomplete_instagram_carousel_is_not_published_as_complete(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(ytdlp_downloader, "YoutubeDL", IncompleteCarouselYoutubeDL)
    with pytest.raises(RuntimeError, match="Publicación multimedia incompleta"):
        ytdlp_downloader.YtDlpDownloader({}).download(
            "https://www.instagram.com/p/post123/", tmp_path, "post123", title="Carrusel", platform="instagram"
        )

    assert not list(tmp_path.glob("Carrusel [post123]"))
    assert len(list(tmp_path.glob(".socialvault-staging-*"))) == 1
