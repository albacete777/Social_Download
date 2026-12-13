# SocialVault

Herramienta Python para descubrir publicaciones y organizar descargas de creadores de YouTube, Instagram y TikTok. Utiliza yt-dlp para extracción y descarga cuando el extractor de la plataforma lo permite.

> Estado inicial: primera versión funcional del núcleo. La cobertura real depende de los extractores disponibles y de las restricciones de cada plataforma. No se garantiza el acceso a todo el historial ni a perfiles privados.

## Características
- SQLite + SQLAlchemy, cola persistente y deduplicación por plataforma/canal/ID.
- Adaptadores separados por plataforma basados en yt-dlp.
- Descargas con la API Python de yt-dlp, reanudación nativa cuando el servidor/formato lo admite y hash SHA-256.
- Historial TXT por creador, metadatos JSON, logs rotativos y backups SQLite.
- CLI Rich, configuración JSON y webhook Discord opcional.
- El instalador pregunta dónde guardar los vídeos, comprueba que la carpeta sea escribible y guarda la ruta.

## Requisitos
Python 3.11+. FFmpeg recomendado para combinar audio/vídeo. Instala FFmpeg desde el gestor de paquetes de tu sistema o desde https://ffmpeg.org/.

## Instalación
```bash
git clone https://github.com/albacete777/Social_Download.git
cd Social_Download
python setup.py
```
El instalador permite crear/reutilizar `.venv`, instala `requirements.txt` y solicita la carpeta raíz para los vídeos. La ruta se guarda en `config/settings.json`. Activa el entorno virtual si quieres ejecutar con `python`; también puedes invocar directamente `.venv/bin/python` (Windows: `.venv\\Scripts\\python.exe`).

## Uso
```bash
python main.py
python main.py --status
python main.py --check-now
python main.py --add-channel
python main.py --list-creators
python main.py --download-history
python main.py --maintenance
python main.py --backup
python main.py --statistics
```

## Configuración
Edita `config/settings.json`. Intervalo mínimo de monitorización: 30 segundos. `quality`: `best`, `1080p`, `720p` u `original`. `ytdlp_options` permite opciones avanzadas de yt-dlp; evita introducir secretos.

La opción `download_dir` contiene la carpeta raíz donde se guardan los vídeos. Puedes cambiarla manualmente en cualquier momento; las siguientes descargas utilizarán la nueva ruta. Dentro se crean automáticamente carpetas por creador, plataforma y tipo de contenido, por ejemplo:
```text
<carpeta_elegida>/
└── Nombre del creador/
    └── youtube/
        └── videos/
```

Para Discord copia `.env.example` a `.env`, establece `DISCORD_WEBHOOK_URL` y activa `discord_enabled` en settings. Nunca publiques `.env`.

## Importación channels.txt
Formato:
```text
# CREADOR: Nombre
https://www.youtube.com/@canal
https://www.tiktok.com/@usuario
```
La importación por lotes está prevista en el parser de la siguiente iteración; la versión inicial permite registrar canales mediante `--add-channel`.

## Estructura
- `src/socialvault/`: lógica modular.
- `creators/`: biblioteca de historial y metadatos por creador.
- `config/`: configuración.
- `logs/`: actividad y errores.
- `backups/`: backups SQLite.
- `tests/`: pruebas automáticas.

## yt-dlp
Actualizar dentro del entorno:
```bash
.venv/bin/python -m pip install --upgrade yt-dlp
```
En Windows usa `.venv\\Scripts\\python.exe -m pip install --upgrade yt-dlp`.

## Backups
`python main.py --backup` genera una copia consistente mediante la API de backup de SQLite.

## Limitaciones y uso responsable
- Instagram y TikTok pueden limitar extracción de perfiles, feeds, metadatos o contenido; YouTube también cambia sus extractores.
- No se eluden CAPTCHA, controles de acceso, restricciones de privacidad ni protecciones.
- Utiliza el programa únicamente con contenido al que tengas derecho de acceso y descarga, respetando términos y legislación aplicables.
