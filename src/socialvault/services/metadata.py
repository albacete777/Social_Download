import json
from pathlib import Path
from datetime import datetime, timezone
from ..utils.helpers import sha256_file

def write_metadata(path: str | Path, post: dict, creator: str, channel: str, platform: str, downloaded: dict):
    media = Path(downloaded["path"])
    payload = {
        "id": post.get("id"), "platform": platform, "creator": creator, "channel": channel,
        "title": post.get("title"), "description": post.get("description"),
        "original_url": post.get("webpage_url") or post.get("url"),
        "published_at": post.get("upload_date"), "downloaded_at": datetime.now(timezone.utc).isoformat(),
        "duration": post.get("duration"), "size_bytes": downloaded["size_bytes"],
        "filename": media.name, "sha256": downloaded.get("sha256") or sha256_file(media),
        "format": post.get("format"), "format_id": post.get("format_id")
    }
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload
