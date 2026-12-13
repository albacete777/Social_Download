from .base import PlatformAdapter
from yt_dlp import YoutubeDL
from typing import Iterable

class YtDlpAdapter(PlatformAdapter):
    """Descubrimiento mediante extract_flat; puede no enumerar contenido en perfiles restringidos."""
    def validate_url(self, url: str) -> bool:
        from ..utils.validators import validate_channel_url
        try:
            platform, _ = validate_channel_url(url)
            return platform == self.platform
        except ValueError:
            return False

    def list_posts(self, channel_url: str) -> Iterable[dict]:
        opts = {"quiet": True, "skip_download": True, "extract_flat": "in_playlist", "ignoreerrors": True}
        with YoutubeDL(opts) as ydl:
            info = ydl.extract_info(channel_url, download=False)
        if not info:
            return []
        entries = info.get("entries")
        if entries is None:
            entries = [info]
        result = []
        for entry in entries:
            if not entry:
                continue
            item = dict(entry)
            item.setdefault("webpage_url", item.get("url"))
            result.append(item)
        return result
