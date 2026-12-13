from html import escape
from pathlib import Path


def save_instagram_archive(folder: str | Path, post: dict, downloaded: dict) -> tuple[Path, Path]:
    """Guarda descripción en texto y una ficha HTML local de la publicación."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    info = downloaded.get("info") or {}
    title = post.get("title") or info.get("title") or post.get("id") or "Publicación de Instagram"
    description = post.get("description") or info.get("description") or ""
    url = post.get("webpage_url") or post.get("url") or info.get("webpage_url") or ""
    media_path = Path(downloaded["path"])
    relative_media = escape(media_path.name, quote=True)

    text_path = folder / "descripcion.txt"
    html_path = folder / "pagina.html"
    text_path.write_text(
        f"{title}\n\n{description}\n\nURL original: {url}\n",
        encoding="utf-8",
    )

    safe_title = escape(str(title))
    safe_description = escape(str(description))
    safe_url = escape(str(url), quote=True)
    html = f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{safe_title}</title>
  <meta name="description" content="{safe_description[:500]}">
  <link rel="canonical" href="{safe_url}">
  <style>body{{font-family:system-ui,sans-serif;max-width:900px;margin:3rem auto;padding:0 1rem;line-height:1.6}} img,video{{max-width:100%;height:auto}} .muted{{color:#666}}</style>
</head>
<body>
  <article>
    <h1>{safe_title}</h1>
    <p class="muted">Copia local de los datos disponibles durante la descarga.</p>
    <p><a href="{safe_url}">Abrir publicación original en Instagram</a></p>
    <p>{safe_description.replace(chr(10), '<br>')}</p>
    <p><a href="{relative_media}">Abrir archivo multimedia guardado: {relative_media}</a></p>
  </article>
</body>
</html>
"""
    html_path.write_text(html, encoding="utf-8")
    return text_path, html_path
