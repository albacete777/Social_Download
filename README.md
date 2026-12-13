# SocialVault

Herramienta Python para descubrir publicaciones y organizar descargas de creadores de YouTube, Instagram y TikTok. Utiliza yt-dlp para extracción y descarga cuando el extractor de la plataforma lo permite.

> La cobertura del historial depende de los extractores, del acceso público y de las restricciones de cada plataforma. No se garantiza el acceso a perfiles privados ni a todo el contenido histórico.

## Descubrimiento y descargas
- YouTube se consulta desde la URL raíz del canal. yt-dlp utiliza la lista general de subidas (uploads playlist), que incluye vídeos normales y Shorts; no se depende únicamente de las pestañas /videos y /shorts, que pueden omitir parte del historial.
- El descubrimiento recorre las entradas y playlists anidadas que devuelva yt-dlp y deduplica las publicaciones por URL/ID.
- SocialVault registra el número de elementos anunciado por yt-dlp (playlist_count), el número realmente recibido y advierte si el extractor devuelve menos elementos de los anunciados.
- Para evitar truncamientos conocidos de la paginación de YouTube, se requiere yt-dlp 2026.07.04 o posterior.
- Las publicaciones se deduplican por plataforma, canal e identificador y se añaden a una cola persistente.
- La cola procesa las descargas pendientes una a una y conserva los errores/reintentos. Si una descarga falla por un error normal, envía una advertencia a Discord indicando el motivo y el tiempo hasta el siguiente intento. Por defecto reintenta a los 5 y 15 minutos; desde el tercer fallo espera 30 minutos y aumenta la espera en tramos de 15 minutos hasta un máximo de 2 horas. Después sigue reintentando cada 2 horas. Los reintentos son ilimitados por defecto; se pueden limitar con download_retry_max_attempts.
- Instagram usa el extractor de yt-dlp para publicaciones de vídeo e imagen del perfil, incluidos Reels y publicaciones normales cuando están disponibles y son compatibles con la versión instalada. SocialVault elimina parámetros de seguimiento de la URL del perfil antes de consultar el extractor. El soporte para carruseles depende de lo que exponga el extractor.
- Instagram puede bloquear la extracción de perfiles públicos incluso con yt-dlp actualizado. Si el extractor devuelve cero publicaciones, SocialVault registra los avisos y errores del extractor; no se considera una consulta correcta por el mero hecho de no lanzar una excepción.
- Se puede configurar una sesión propia de Instagram mediante `instagram_cookies_file` en `config/settings.json`. La misma cookie se utiliza para descubrir publicaciones y descargarlas. Las cookies son credenciales de sesión: guárdalas fuera del repositorio, no las compartas ni las subas a Git. Una cookie no garantiza que Instagram permita la extracción y puede dejar de ser válida.
- Para cada publicación de Instagram descargada se guardan `descripcion.txt` y `pagina.html` junto al archivo multimedia. El HTML es una ficha local generada con los metadatos disponibles y un enlace a la publicación original; no es una copia literal del HTML privado servido por Instagram.
- Instagram y TikTok pueden requerir autenticación legítima para determinados perfiles o publicaciones. No se eluden controles de acceso.
- Si un extractor solo devuelve una parte del historial, revisa el log de SocialVault y la compatibilidad del extractor; el programa no puede descargar elementos que la plataforma no expone.

## Límites de la plataforma
Si yt-dlp recibe una respuesta explícita de límite (por ejemplo HTTP 429 o throttling), SocialVault pausa la tarea afectada y envía un aviso por Discord si está configurado. No rota IP, no usa Tor para evitar bloqueos ni reintenta repetidamente contra el límite. Los HTTP 403 genéricos no se clasifican automáticamente como rate limit porque también pueden indicar otros problemas de acceso.

## Características
- SQLite + SQLAlchemy, cola persistente y deduplicación.
- Adaptadores por plataforma basados en yt-dlp.
- Cada publicación se guarda en una carpeta propia con el título y el ID; dentro quedan sus archivos multimedia y metadatos.
- Descargas con el título real de cada publicación en el nombre del archivo (y su ID para evitar duplicados), manteniendo la extensión original.
- Al iniciar, repara y normaliza los nombres de todas las descargas registradas, incluyendo títulos con entidades HTML mal interpretadas por versiones anteriores; actualiza carpetas, archivos multimedia, sidecars, metadatos JSON y rutas SQLite.
- Descargas con hash SHA-256, metadatos JSON e historial TXT por creador.
- Logs rotativos, backups SQLite, CLI Rich y configuración JSON.
- El instalador solicita la carpeta de vídeos y puede configurar Discord.
- Inicio automático opcional en Windows, macOS y Linux.

## Requisitos
- Python 3.11 o superior.
- Git.
- FFmpeg recomendado para combinar audio y vídeo.

## Instalación rápida

### Windows 10/11 (PowerShell)
1. Instala Python 3.11+, Git y FFmpeg:
   ```powershell
   winget install Python.Python.3.12
   winget install Git.Git
   winget install Gyan.FFmpeg
   ```
2. Clona e instala:
   ```powershell
   git clone https://github.com/albacete777/Social_Download.git
   cd Social_Download
   py setup.py
   ```
3. Inicia:
   ```powershell
   .\.venv\Scripts\python.exe main.py
   ```

### macOS
```bash
xcode-select --install
brew install python@3.12 git ffmpeg
git clone https://github.com/albacete777/Social_Download.git
cd Social_Download
python3 setup.py
.venv/bin/python main.py
```

### Linux (Debian / Ubuntu)
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git ffmpeg
git clone https://github.com/albacete777/Social_Download.git
cd Social_Download
python3 setup.py
.venv/bin/python main.py
```

## Añadir creadores
Ejecuta `.venv/bin/python main.py --add-channel` (Windows: `.venv\\Scripts\\python.exe main.py --add-channel`). Introduce el nombre del creador y la URL del perfil/canal. Repite el proceso para vincular sus perfiles en otras plataformas.

## Configuración de Discord
Durante `setup.py`, responde que sí a la configuración de Discord e introduce el webhook. El instalador lo guarda en `.env` y activa `discord_enabled=true` en `config/settings.json`. Si ya está instalado, comprueba ambos valores y reinicia SocialVault. Cada descarga completada genera una notificación; los límites explícitos también generan un aviso y dejan la tarea pausada.

No publiques el webhook ni el archivo `.env`.

## Uso
```bash
python main.py --status
python main.py --check-now
python main.py --add-channel
python main.py --list-creators
python main.py --download-history
python main.py --backup
python main.py --statistics
```

## Actualizar yt-dlp
Windows:
```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade yt-dlp
```
macOS/Linux:
```bash
.venv/bin/python -m pip install --upgrade yt-dlp
```

## Limitaciones y uso responsable
Instagram y TikTok pueden limitar la extracción de perfiles, feeds, metadatos o contenido; YouTube también cambia sus extractores. Utiliza únicamente contenido al que tengas derecho de acceso y descarga, respetando los términos y la legislación aplicables.

## Cookies de YouTube (opcional)

Las cookies permiten que yt-dlp utilice una sesión de YouTube a la que ya tienes acceso. No son necesarias para contenido público y **no eliminan los límites de la plataforma**.

1. Inicia sesión en YouTube en tu navegador habitual.
2. Exporta tus propias cookies de YouTube en formato Netscape `cookies.txt` mediante una herramienta fiable.
3. Guarda el archivo en una ubicación privada, fuera del repositorio (por ejemplo `~/.config/socialvault/cookies-youtube.txt`).
4. Configura `youtube_cookies_file` en `config/settings.json` con la ruta absoluta.
5. Reinicia SocialVault.

Las cookies equivalen a credenciales de sesión: no las compartas, no las publiques, no las incluyas en capturas y no las añadas a Git. Si sospechas que se han filtrado, cierra las sesiones de Google y genera unas nuevas. Puedes desactivar esta función poniendo `youtube_cookies_file` a `null`.

## Pausas y protección ante límites

SocialVault espera de forma aleatoria entre 15 y 45 segundos entre descargas (configurable en el instalador). Si yt-dlp detecta HTTP 429/throttling, se detiene toda la cola y aplica un backoff progresivo persistente: 5, 15, 30 y 120 minutos. Después reanuda automáticamente las tareas pendientes. No rota IP, no usa Tor ni fuerza reintentos durante el bloqueo.

## Webhooks y actualizaciones automáticas

En `setup.py` puedes elegir un webhook único o tres separados: descargas, actualizaciones y errores/advertencias. Los webhooks y el token del bot se guardan en `.env`; nunca publiques ese archivo.

Si activas las actualizaciones automáticas, SocialVault consulta PyPI periódicamente. Cuando detecta una versión nueva envía **un aviso** con la versión instalada, la nueva versión disponible y la hora prevista. La actualización se ejecuta automáticamente a las **03:00 o 04:00**, según lo elegido en el instalador, usando la hora local del equipo. Si detecta una versión después de esa hora, la programa para la siguiente madrugada. Al terminar envía otro aviso con la versión anterior y la nueva instalada. No hay botón de actualización manual ni menciones `@everyone`.

La actualización espera a que termine cualquier descarga o consulta en curso. El estado de una actualización pendiente se conserva en `config/ytdlp_update_state.json`, por lo que no se pierde si reinicias SocialVault antes de la hora programada.

## Frecuencia de comprobación

El intervalo del programador y el intervalo mínimo por canal son independientes. Por defecto, aunque el programador despierte cada cinco minutos, cada perfil se consulta como máximo una vez cada quince minutos. Puedes cambiarlo en el instalador mediante «Intervalo mínimo entre consultas a cada canal». `--check-now` fuerza una comprobación inmediata.

## Reintentos de descargas fallidas

Cuando no se puede descargar una publicación por un error que no sea un límite explícito de la plataforma, SocialVault deja una advertencia en el log y en el webhook de errores/advertencias. El aviso incluye creador, publicación, motivo, número de intento y cuánto falta para el siguiente reintento (también muestra la hora aproximada). La espera predeterminada es de 5 minutos tras el primer fallo, 15 minutos tras el segundo y, desde el tercero, aumenta en tramos de 15 minutos (30, 45, 60... minutos) hasta alcanzar 2 horas. Una vez alcanzadas las 2 horas, continúa reintentando cada 2 horas. Por defecto no hay límite de intentos; para establecer uno, configura `download_retry_max_attempts` en `config/settings.json` (0 significa ilimitado).
