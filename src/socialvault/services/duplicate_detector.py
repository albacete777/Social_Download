from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import select

from ..database.models import Download
from ..utils.helpers import sha256_file


def reuse_identical_file(session, new_path: str | Path, sha256: str) -> str | None:
    """Replace duplicate bytes with a hard link when the filesystem supports it."""
    target = Path(new_path)
    existing = session.scalar(
        select(Download).where(Download.sha256 == sha256, Download.path.is_not(None)).limit(1)
    )
    if existing is None or not existing.path:
        return None

    source = Path(existing.path)
    if not source.is_file() or source.resolve() == target.resolve():
        return None
    try:
        if sha256_file(source) != sha256:
            return None
    except OSError:
        return None
    if not target.is_file():
        return None

    temporary_link = target.with_name(target.name + ".socialvault-linktmp")
    try:
        temporary_link.unlink(missing_ok=True)
        os.link(source, temporary_link)
        temporary_link.replace(target)
        return str(source)
    except OSError:
        try:
            temporary_link.unlink(missing_ok=True)
        except OSError:
            pass
        return None
