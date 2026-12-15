# Configuración

`config/settings.json` controla el motor y la biblioteca. Los secretos se guardan en `.env`, nunca en JSON ni en Git.

## Carpetas de descargas

`download_dir` es la raíz de la biblioteca. SocialVault organiza cada creador por plataforma y tipo:

- YouTube: `youtube/videos` y `youtube/shorts`.
- Instagram: `instagram/reels` y `instagram/publicaciones`.
- TikTok: `tiktok/videos`.

Cada publicación tiene su carpeta con título e ID. Los archivos temporales se guardan fuera de las carpetas finales y solo se publican al completar la descarga.

## Almacenamiento externo

Si eliges una ruta bajo `/media`, `/mnt` o `/run/media` en Linux, el instalador guarda el punto de montaje. Antes de descargar, SocialVault verifica que siga montado y que `download_dir` esté realmente dentro de ese punto de montaje. También comprueba el montaje durante la descarga para abortar si se desconecta el USB. Si falta, pausa la cola para evitar llenar el almacenamiento interno de la Raspberry Pi.

- `storage_limit_gb`: máximo de datos que SocialVault puede guardar dentro de la biblioteca; `null` significa sin límite.
- `storage_warning_percent`: porcentaje a partir del que se envía un aviso.
- `minimum_free_space_gb`: espacio libre mínimo que debe quedar en el disco. SocialVault cuenta también los archivos temporales y comprueba el límite durante la descarga, no solo al iniciarla. SocialVault cuenta también los archivos temporales y comprueba el límite durante la descarga, no solo al iniciarla.

## Biblioteca web

- `web_enabled`: inicia la biblioteca junto con el motor.
- `web_host`: por defecto `127.0.0.1`, solo accesible localmente.
- `web_port`: por defecto `8765`.
- Para acceso no local, el instalador utiliza `0.0.0.0` y exige `SOCIALVAULT_WEB_TOKEN` en `.env`. Utiliza HTTPS o una VPN privada.

El HTML portátil está en `SocialVault-Library.html`. Ábrelo en el navegador y selecciona la carpeta raíz; los archivos se leen localmente mediante el selector de carpetas del navegador. La interfaz incluye búsqueda global, filtros por fecha y estado, favoritos, vistas adaptadas a cada plataforma y feed vertical de TikTok.

## Discord

El bot de control es opcional:
- `discord_control_bot_enabled`: activa el bot.
- `DISCORD_BOT_TOKEN` en `.env`.
- `discord_admin_user_ids`: usuarios administradores.
- `discord_role_permissions`: IDs de roles autorizados para `queue_control`, `system_control` y `view`.

Los permisos se verifican en el servidor al ejecutar cada comando y al pulsar cada botón.

## Copias de seguridad

- `backup_interval_hours`: intervalo de copias automáticas.
- `backup_retention_days`: días de retención.
- Se copia SQLite y un ZIP de `settings.json` y `channels.txt`.
- No se incluyen `.env`, cookies ni tokens.

## Otras opciones

El instalador configura calidad, pausas, intervalos de consulta, reintentos y cookies opcionales. Consulta los valores actuales de `config/settings.json`; los valores predeterminados se completan automáticamente al cargar la configuración.
