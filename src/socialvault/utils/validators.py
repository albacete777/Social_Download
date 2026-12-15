from urllib.parse import urlparse
import html
import re
import unicodedata

PLATFORM_DOMAINS = {
    "youtube": {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"},
    "instagram": {"instagram.com", "www.instagram.com"},
    "tiktok": {"tiktok.com", "www.tiktok.com", "vm.tiktok.com", "vt.tiktok.com"},
}
_WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def detect_platform(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("URL inválida: se requiere http(s) y un dominio.")
    host = parsed.netloc.lower().split(":")[0]
    for platform, domains in PLATFORM_DOMAINS.items():
        if host in domains:
            return platform
    raise ValueError(f"Plataforma no admitida: {host}")


def validate_channel_url(url: str) -> tuple[str, str]:
    platform = detect_platform(url)
    parsed = urlparse(url.strip())
    parts = [part for part in parsed.path.split("/") if part]

    if platform == "youtube":
        valid_handle = bool(parts and parts[0].startswith("@") and len(parts[0]) > 1)
        valid_legacy = bool(
            len(parts) >= 2
            and parts[0] in {"channel", "c", "user"}
            and parts[1]
        )
        if not (valid_handle or valid_legacy):
            raise ValueError("Se necesita una URL de canal de YouTube (/@usuario, /channel/ID, /c/nombre o /user/nombre).")

    if platform == "instagram":
        reserved = {"accounts", "explore", "p", "reel", "reels", "stories", "direct"}
        if len(parts) != 1 or parts[0].lower() in reserved:
            raise ValueError("Se necesita una URL de perfil de Instagram, no una publicación o sección.")

    if platform == "tiktok":
        if len(parts) != 1 or not parts[0].startswith("@") or len(parts[0]) < 2:
            raise ValueError("Se necesita una URL de perfil de TikTok, no un vídeo individual.")

    return platform, url.strip()


def normalize_title(value: str | None) -> str | None:
    """Decode HTML entities and normalize Unicode without losing valid title text."""
    if value is None:
        return None
    text = html.unescape(str(value))
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"[\u200b-\u200f\u202a-\u202e\ufeff]", "", text)
    return text.strip()


def safe_filename(value: str, max_length: int = 120) -> str:
    """Create a portable single path component with a UTF-8 byte limit."""
    value = normalize_title(value) or ""
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value)
    value = re.sub(r"\s+", " ", value).strip(" .")
    limit = max(1, int(max_length))
    value = value.encode("utf-8")[:limit].decode("utf-8", "ignore").rstrip(" .")
    if not value:
        value = "sin_titulo"
    if value.split(".", 1)[0].upper() in _WINDOWS_RESERVED:
        value = f"_{value}"
    return value
