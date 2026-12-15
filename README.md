# SocialVault

Motor de descargas y biblioteca multimedia para creadores de YouTube, Instagram y TikTok. SocialVault utiliza `yt-dlp` para descubrir y descargar publicaciones cuando los extractores y los permisos de la plataforma lo permiten.

> No se eluden controles de acceso, límites de la plataforma ni restricciones de perfiles privados. La cobertura del historial depende de lo que exponga cada extractor.

## Estructura de biblioteca v2

Cada creador tiene una carpeta independiente. La plataforma y el tipo de contenido se separan de forma explícita:

```text
<download_dir>/
├── Creador/
│   ├── youtube/
│   │   ├── videos/
│   │   └── shorts/
│   ├── instagram/
│   │   ├── reels/
│   │   └── publicaciones/
│   └── tiktok/
│       └── videos/
└── Otro creador/...
```

Cada publicación se guarda en una carpeta propia con el título real y el ID estable:

```text
youtube/videos/
└── Título de la publicación [ID]/
    ├── Título de la publicación [ID].mp4
    ├── Título de la publicación [ID].json
    └── miniatura.jpg
```

Reglas:
- Los nombres se basan en el título proporcionado por el extractor al descargar.
- Se preservan Unicode y acentos; solo se sustituyen caracteres no válidos para los sistemas de archivos.
- Se aplican límites de longitud en bytes UTF-8 y se protegen nombres reservados de Windows.
- El ID distingue publicaciones con títulos iguales.
- Las descargas se escriben primero en un staging privado y persistente por publicación. Si se interrumpe el proceso, yt-dlp puede reanudar los fragmentos en el siguiente intento. Solo se publica la carpeta final cuando todos los medios se validan; el staging se limpia al completar o al agotar los reintentos.
- Los archivos existentes nunca se sobrescriben con contenido diferente.
- Los carruseles de Instagram conservan los elementos multimedia detectados por yt-dlp.
- No se ejecutan migraciones automáticas de la biblioteca al iniciar.

## Motor de descargas

- SQLite y SQLAlchemy con cola persistente.
- Deduplicación por plataforma, creador e ID de publicación.
- Clasificación explícita de YouTube Shorts, Instagram Reels/publicaciones y vídeos de TikTok.
- Metadatos JSON por archivo, ficha local de Instagram y miniaturas.
- SHA-256 y comprobación de archivos finales.
- Reintentos progresivos para fallos recuperables.
- Pausa segura ante límites explícitos como HTTP 429; no rota IP ni fuerza reintentos.
- Comprobación del disco externo, espacio libre y límite de almacenamiento antes y durante cada descarga; los fragmentos temporales también cuentan para el límite.
- Si el disco externo configurado no está montado o la ruta de biblioteca no está dentro de ese montaje, la cola se pausa para evitar escribir accidentalmente en la tarjeta SD.

## Biblioteca web

La biblioteca tiene dos modos:

1. **HTML portátil:** abre `SocialVault-Library.html` en un navegador y pulsa **Elegir carpeta**. Selecciona la raíz de la biblioteca (o una carpeta de creador). El navegador lee los archivos seleccionados localmente; no hace falta subirlos a un servidor ni copiar los vídeos.
2. **Biblioteca de la Raspberry Pi:** SocialVault sirve la misma interfaz en `http://127.0.0.1:8765` y escanea automáticamente `download_dir`. La reproducción admite peticiones HTTP por rangos para poder avanzar por los vídeos. La biblioteca combina archivos descargados con estados de cola de SQLite, permite buscar globalmente, filtrar por fecha/estado, guardar favoritos y navegar por un feed vertical de TikTok con autoplay opcional.

El HTML portátil funciona con las carpetas que selecciones en el dispositivo donde lo abras. Para ver desde otro lugar los archivos conectados físicamente a la Raspberry Pi, utiliza el servidor mediante una VPN privada o un proxy HTTPS con autenticación. Si configuras `web_host=0.0.0.0`, el instalador exige un token en `.env`; no expongas el puerto directamente a Internet.

## Bot de Discord (opcional)

Durante la instalación puedes activar un bot con comandos slash y botones:

- `/control`: encender, pausar o detener la cola.
- `/sistema`: parar diez minutos, reiniciar o actualizar SocialVault desde GitHub.
- `/estado`: tabla de tareas pendientes, descargadas, fallidas y en reintento.
- `/cola`: próximas publicaciones.
- `/errores`: últimos errores y motivos.
- `/actividad`: historial global de detecciones, descargas, errores, controles de Discord y operaciones del sistema.
- `/salud`: diagnóstico del montaje USB, almacenamiento, conectividad, proceso principal, base de datos, FFmpeg, yt-dlp y servicios.

Las acciones del sistema se confirman y quedan pendientes hasta que termine la descarga activa. Los permisos se asignan por ID de usuario y por rol, separando control de cola, control del sistema y consultas. Los tokens se guardan en `.env`, nunca en Git.

## Seguridad y mantenimiento

- El actualizador de GitHub guarda la configuración local, comprueba los cambios, instala dependencias, ejecuta las pruebas y restaura el commit anterior si algo falla.
- Copias programadas de SQLite y de la configuración no secreta (`settings.json` y `channels.txt`). El archivo `.env`, cookies y tokens no se incluyen en las copias.
- Retención configurable de copias de seguridad.
- Diagnóstico por CLI: `python main.py --diagnostics`.
- El HTML y la API web no permiten borrar los archivos originales. La biblioteca web solo lee archivos; los estados de cola proceden de SQLite.

## Instalación

Se necesita Python 3.11+, Git y FFmpeg recomendado.

### Raspberry Pi / Debian / Ubuntu (Raspberry Pi OS de 64 bits recomendado)

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-dev python3-pip build-essential git ffmpeg libjpeg-dev zlib1g-dev libfreetype6-dev
git clone https://github.com/albacete777/Social_Download.git
cd Social_Download
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python setup.py
.venv/bin/python main.py --diagnostics
systemctl --user status socialvault.service --no-pager -l
```

El asistente solicita la carpeta de descargas, comprueba si se trata de un punto de montaje externo, configura Discord opcional, el acceso web, los límites de almacenamiento y la retención de copias. También ofrece habilitar `socialvault.service` automáticamente. Si lo habilitas, no ejecutes `main.py` manualmente: el servicio ya estará funcionando. Para que arranque incluso sin iniciar sesión, ejecuta una vez `sudo loginctl enable-linger "$USER"`. Si eliges no activar el inicio automático, inicia la aplicación manualmente con `.venv/bin/python main.py`.

### Windows

```powershell
git clone https://github.com/albacete777/Social_Download.git
cd Social_Download
py -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
.\\.venv\\Scripts\\python.exe setup.py
.\\.venv\\Scripts\\python.exe main.py
```

### macOS

```bash
git clone https://github.com/albacete777/Social_Download.git
cd Social_Download
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python setup.py
.venv/bin/python main.py --diagnostics
.venv/bin/python main.py
```

Si activas el inicio automático en macOS, launchd iniciará SocialVault al iniciar sesión; no ejecutes una segunda instancia manualmente.

## Comandos CLI

```bash
python main.py --status
python main.py --diagnostics
python main.py --check-now
python main.py --add-channel
python main.py --list-creators
python main.py --download-history
python main.py --backup
```

## Desarrollo y validación

El repositorio utiliza `main` como única rama de trabajo. GitHub Actions valida automáticamente los cambios enviados a `main` y las propuestas de cambio, en Linux x86-64 y ARM64 (Python 3.11 y 3.13 en ARM64). La validación automatizada no sustituye las pruebas físicas con Raspberry Pi, USB, cuentas de plataformas, Discord y navegadores.

## Restaurar una copia de seguridad

Detén el servicio y ejecuta `.venv/bin/python scripts/restore_backup.py backups/socialvault-FECHA.sqlite3`. La restauración pide confirmación y conserva la base de datos anterior. Consulta [la guía de instalación](docs/INSTALLATION.md#restaurar-una-copia-de-seguridad).
