from urllib.parse import urlparse
import re

PLATFORM_DOMAINS = {
    "youtube": {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"},
    "instagram": {"instagram.com", "www.instagram.com"},
    "tiktok": {"tiktok.com", "www.tiktok.com", "vm.tiktok.com", "vt.tiktok.com"},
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
    if platform == "youtube" and not any(x in parsed.path for x in ("/@", "/channel/", "/c/", "/user/", "/")):
        raise ValueError("No parece una URL de canal de YouTube.")
    if platform == "instagram" and parsed.path.strip("/") in {"", "accounts", "explore"}:
        raise ValueError("Se necesita una URL de perfil de Instagram.")
    if platform == "tiktok" and not parsed.path.strip("/").startswith("@"):
        raise ValueError("Se necesita una URL de perfil de TikTok.")
    return platform, url.strip()

def safe_filename(value: str, max_length: int = 120) -> str:
    value = re.sub(r'[<>:"/\\\\|?*\\x00-\\x1f]', "_", value).strip(" .")
    return (value or "sin_titulo")[:max_length]
