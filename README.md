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
- Python 3.11 o superior.
- Git.
- FFmpeg recomendado para combinar audio y vídeo. Las instrucciones para cada sistema están más abajo.

## Instalación rápida

### Windows 10/11 (PowerShell)
1. Instala Python 3.11+ (marca **Add Python to PATH**) y Git. Puedes usar:
   ```powershell
   winget install Python.Python.3.12
   winget install Git.Git
   ```
2. Instala FFmpeg (recomendado):
   ```powershell
   winget install Gyan.FFmpeg
   ```
3. Abre una terminal nueva y ejecuta:
   ```powershell
   git clone https://github.com/albacete777/Social_Download.git
   cd Social_Download
   py setup.py
   ```
4. Sigue el instalador. Acepta crear el entorno virtual y elige la carpeta raíz donde guardar los vídeos.
5. Inicia SocialVault:
   ```powershell
   .\.venv\Scripts\python.exe main.py
   ```

### macOS (Terminal)
1. Instala Homebrew si todavía no lo tienes: https://brew.sh/
2. Instala las dependencias:
   ```bash
   xcode-select --install
   brew install python@3.12 git ffmpeg
   ```
3. Clona e instala:
   ```bash
   git clone https://github.com/albacete777/Social_Download.git
   cd Social_Download
   python3 setup.py
   ```
4. Sigue el instalador. Acepta crear el entorno virtual y elige la carpeta raíz donde guardar los vídeos.
5. Inicia SocialVault:
   ```bash
   .venv/bin/python main.py
   ```

### Linux (Debian / Ubuntu)
1. Actualiza paquetes e instala Python, Git, venv y FFmpeg:
   ```bash
   sudo apt update
   sudo apt install -y python3 python3-venv python3-pip git ffmpeg
   ```
   Asegúrate de que Python sea 3.11 o superior. En versiones antiguas de Ubuntu/Debian puede ser necesario instalar una versión más reciente de Python.
2. Clona e instala:
   ```bash
   git clone https://github.com/albacete777/Social_Download.git
   cd Social_Download
   python3 setup.py
   ```
3. Sigue el instalador. Acepta crear el entorno virtual y elige la carpeta raíz donde guardar los vídeos.
4. Inicia SocialVault:
   ```bash
   .venv/bin/python main.py
   ```

### Otras distribuciones Linux
Instala Python 3.11+, Git, pip/venv y FFmpeg con el gestor de paquetes de tu distribución (por ejemplo, `dnf`, `pacman` o `zypper`). Después ejecuta los mismos comandos de clonación e instalación indicados para Debian/Ubuntu, sustituyendo `python3` si tu distribución utiliza otro comando.

## Instalador y carpeta de vídeos
El instalador permite crear/reutilizar `.venv`, instala `requirements.txt` y solicita la carpeta raíz para los vídeos. La ruta se guarda en `config/settings.json`. Puedes introducir una ruta absoluta o relativa; se crea si no existe y se comprueba que sea escribible.

Las rutas para ejecutar el programa después de instalarlo son:
- Windows: `.venv\\Scripts\\python.exe main.py`
- macOS/Linux: `.venv/bin/python main.py`

## Uso
Sustituye el comando de Python según tu sistema operativo (Windows: `.venv\\Scripts\\python.exe`; macOS/Linux: `.venv/bin/python`):
```bash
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
Actualizar dentro del entorno virtual:
- Windows: `.venv\\Scripts\\python.exe -m pip install --upgrade yt-dlp`
- macOS/Linux: `.venv/bin/python -m pip install --upgrade yt-dlp`

## Backups
Ejecuta `main.py --backup` con el intérprete del entorno virtual para generar una copia consistente mediante la API de backup de SQLite.

## Limitaciones y uso responsable
- Instagram y TikTok pueden limitar extracción de perfiles, feeds, metadatos o contenido; YouTube también cambia sus extractores.
- No se eluden CAPTCHA, controles de acceso, restricciones de privacidad ni protecciones.
- Utiliza el programa únicamente con contenido al que tengas derecho de acceso y descarga, respetando términos y legislación aplicables.
