from urllib.parse import urlsplit, urlunsplit

from yt_dlp import YoutubeDL

from .base import PlatformAdapter


class YtDlpAdapter(PlatformAdapter):
    """Descubre publicaciones públicas enumeradas por el extractor de yt-dlp.

    La disponibilidad y profundidad del historial dependen de cada plataforma.
    No intenta eludir restricciones de acceso, privacidad o autenticación.
    """

    platform = ""

    def validate_url(self, url: str) -> bool:
        from ..utils.validators import validate_channel_url

        try:
            platform, _ = validate_channel_url(url)
            return platform == self.platform
        except ValueError:
            return False

    def _listing_url(self, channel_url: str) -> str:
        """Usa la pestaña de vídeos en canales de YouTube, no la portada."""
        if self.platform != "youtube":
            return channel_url

        parts = urlsplit(channel_url.strip())
        path = parts.path.rstrip("/")
        if not path:
            return channel_url

        last = path.rsplit("/", 1)[-1]
        is_channel_root = (
            last.startswith("@")
            or (len(path.split("/")) >= 2 and path.split("/")[-2] in {"channel", "c", "user"})
        )
        if is_channel_root:
            path += "/videos"
            return urlunsplit((parts.scheme, parts.netloc, path, "", ""))
        return channel_url

    def _video_url(self, entry: dict) -> str | None:
        url = entry.get("webpage_url") or entry.get("original_url") or entry.get("url")
        if isinstance(url, str) and url.startswith(("http://", "https://")):
            return url

        # extract_flat devuelve a menudo el ID, no la URL reproducible, en YouTube.
        extractor = str(entry.get("ie_key") or entry.get("extractor_key") or "").lower()
        video_id = entry.get("id")
        if self.platform == "youtube" and video_id and (
            not extractor or "youtube" in extractor
        ):
            return f"https://www.youtube.com/watch?v={video_id}"
        return None

    def list_posts(self, channel_url: str) -> list[dict]:
        options = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            # Flat evita resolver cada vídeo durante el descubrimiento, pero conserva
            # la lista completa del canal/playlist en lugar de tratarlo como un vídeo.
            "extract_flat": True,
            "ignoreerrors": True,
        }
        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(self._listing_url(channel_url), download=False)

        if not info:
            return []

        pending = list(info.get("entries") or [info])
        posts: list[dict] = []
        seen: set[str] = set()

        # Algunos extractores anidan playlists. Se recorren todas sus entradas.
        while pending:
            entry = pending.pop(0)
            if not isinstance(entry, dict):
                continue
            nested = entry.get("entries")
            if nested is not None:
                pending.extend(item for item in nested if item is not None)
                continue

            url = self._video_url(entry)
            if not url or url in seen:
                continue
            item = dict(entry)
            item["webpage_url"] = url
            item["url"] = url
            item.setdefault("id", url)
            seen.add(url)
            posts.append(item)

        return posts
