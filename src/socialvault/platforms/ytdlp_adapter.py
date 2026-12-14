import logging
from collections import deque
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from yt_dlp import YoutubeDL

from .base import PlatformAdapter


class _YtDlpLogger:
    """Conecta los avisos del extractor con los logs de SocialVault."""

    def __init__(self, logger: logging.Logger, context: str):
        self.logger = logger
        self.context = context

    def debug(self, message):
        if message and not str(message).startswith("[debug]"):
            self.logger.debug("yt-dlp [%s]: %s", self.context, message)

    def warning(self, message):
        self.logger.warning("yt-dlp [%s]: %s", self.context, message)

    def error(self, message):
        self.logger.error("yt-dlp [%s]: %s", self.context, message)


class YtDlpAdapter(PlatformAdapter):
    """Descubre publicaciones públicas enumeradas por el extractor de yt-dlp.

    La disponibilidad y profundidad del historial dependen de cada plataforma.
    No intenta eludir restricciones de acceso, privacidad o autenticación.
    """

    platform = ""

    def __init__(self, settings: dict | None = None):
        self.settings = settings or {}
        self.logger = logging.getLogger("socialvault.extractor")

    def validate_url(self, url: str) -> bool:
        from ..utils.validators import validate_channel_url

        try:
            platform, _ = validate_channel_url(url)
            return platform == self.platform
        except ValueError:
            return False

    def _listing_urls(self, channel_url: str) -> list[str]:
        """Devuelve la URL canónica de descubrimiento de cada plataforma."""
        parts = urlsplit(channel_url.strip())
        path = parts.path.rstrip("/")

        if self.platform == "instagram":
            # Los parámetros de seguimiento efímeros no forman parte del perfil.
            clean_path = path or "/"
            return [urlunsplit((parts.scheme, parts.netloc, clean_path + "/", "", ""))]

        if self.platform != "youtube":
            return [channel_url]

        # La URL raíz del canal hace que yt-dlp use la lista general de subidas
        # (uploads playlist), que incluye vídeos y Shorts. Las pestañas /videos
        # y /shorts pueden omitir parte del historial y no deben ser la fuente
        # principal de descubrimiento.
        tab_names = {"videos", "shorts", "streams", "live", "featured", "playlists"}
        segments = path.split("/")
        if segments and segments[-1].lower() in tab_names:
            path = "/".join(segments[:-1]).rstrip("/") or "/"

        if not path:
            path = "/"
        channel_root = urlunsplit((parts.scheme, parts.netloc, path, "", ""))
        shorts_path = (path.rstrip("/") + "/shorts") if path != "/" else "/shorts"
        shorts_url = urlunsplit((parts.scheme, parts.netloc, shorts_path, "", ""))
        # Consultar primero la pestaña Shorts permite guardar una URL canónica
        # /shorts/ID incluso cuando la lista general solo devuelve /watch?v=ID.
        return [shorts_url, channel_root]

    def _cookie_options(self) -> dict:
        setting_name = {
            "youtube": "youtube_cookies_file",
            "instagram": "instagram_cookies_file",
        }.get(self.platform)
        cookie_file = self.settings.get(setting_name) if setting_name else None
        if not cookie_file:
            return {}

        cookie_path = Path(cookie_file).expanduser()
        if not cookie_path.is_file():
            raise FileNotFoundError(
                f"No existe el archivo de cookies configurado para {self.platform}: {cookie_path}"
            )
        return {"cookiefile": str(cookie_path.resolve())}

    def _video_url(self, entry: dict) -> str | None:
        url = entry.get("webpage_url") or entry.get("original_url") or entry.get("url")
        if isinstance(url, str) and url.startswith(("http://", "https://")):
            return url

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
            "no_warnings": False,
            "skip_download": True,
            "extract_flat": True,
            "ignoreerrors": True,
            "extractor_retries": 2,
            "socket_timeout": 30,
        }
        options.update(self._cookie_options())

        posts: list[dict] = []
        seen: set[str] = set()

        for listing_url in self._listing_urls(channel_url):
            context = f"{self.platform}:{listing_url}"
            self.logger.info("Iniciando descubrimiento con yt-dlp: %s", context)
            ydl_options = options | {"logger": _YtDlpLogger(self.logger, context)}
            with YoutubeDL(ydl_options) as ydl:
                info = ydl.extract_info(listing_url, download=False)

            if not info:
                self.logger.warning("yt-dlp no devolvió metadatos para %s", context)
                continue

            advertised_count = info.get("playlist_count")
            pending = deque(info.get("entries") or [info])
            while pending:
                entry = pending.popleft()
                if not isinstance(entry, dict):
                    continue
                nested = entry.get("entries")
                if nested is not None:
                    pending.extend(item for item in nested if item is not None)
                    continue

                url = self._video_url(entry)
                dedupe_key = str(entry.get("id") or url or "")
                if not url or not dedupe_key or dedupe_key in seen:
                    continue
                item = dict(entry)
                is_shorts_listing = self.platform == "youtube" and urlsplit(listing_url).path.rstrip("/").endswith("/shorts")
                if is_shorts_listing and entry.get("id"):
                    url = f"https://www.youtube.com/shorts/{entry['id']}"
                    item["is_short"] = True
                item["webpage_url"] = url
                item["url"] = url
                item.setdefault("id", url)
                seen.add(dedupe_key)
                posts.append(item)

            self.logger.info(
                "Descubrimiento %s: yt-dlp entregó %s publicaciones (playlist_count=%s).",
                context, len(posts), advertised_count if advertised_count is not None else "no disponible",
            )
            if isinstance(advertised_count, int) and advertised_count > len(posts):
                self.logger.warning(
                    "Posible historial incompleto en %s: YouTube anuncia %s elementos, "
                    "pero yt-dlp solo entregó %s. Revisa la versión de yt-dlp y los avisos "
                    "del extractor anteriores.",
                    context, advertised_count, len(posts),
                )

        if self.platform == "instagram" and not posts:
            self.logger.warning(
                "Instagram no devolvió publicaciones para %s. El extractor de yt-dlp "
                "puede estar bloqueado por cambios de Instagram o requerir una sesión "
                "válida configurada mediante instagram_cookies_file.",
                channel_url,
            )

        self.logger.info(
            "Descubrimiento final %s: %s publicaciones únicas.",
            self.platform, len(posts),
        )
        return posts
