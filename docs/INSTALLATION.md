# Instalación por sistema operativo

SocialVault requiere Python 3.11 o superior, Git y FFmpeg recomendado. Ejecuta los comandos en una terminal.

## Windows 10/11

Instala Python, Git y FFmpeg con WinGet:

~~~powershell
winget install Python.Python.3.12
winget install Git.Git
winget install Gyan.FFmpeg
~~~

Después:

~~~powershell
git clone https://github.com/albacete777/Social_Download.git
cd Social_Download
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup.py
.\.venv\Scripts\python.exe main.py --diagnostics
.\.venv\Scripts\python.exe main.py
~~~

## macOS

~~~bash
xcode-select --install
brew install python@3.12 git ffmpeg
git clone https://github.com/albacete777/Social_Download.git
cd Social_Download
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python setup.py
.venv/bin/python main.py --diagnostics
systemctl --user status socialvault.service --no-pager -l
~~~

## Linux / Raspberry Pi

Debian, Ubuntu y Raspberry Pi OS (se recomienda la edición de 64 bits para Raspberry Pi):

~~~bash
sudo apt update
sudo apt install -y python3 python3-venv python3-dev python3-pip build-essential git ffmpeg libjpeg-dev zlib1g-dev libfreetype6-dev
git clone https://github.com/albacete777/Social_Download.git
cd Social_Download
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python setup.py
.venv/bin/python main.py --diagnostics
.venv/bin/python main.py
~~~

El asistente solicita:
- Ruta raíz de descargas.
- Si el disco externo debe verificarse como punto de montaje.
- Límite máximo de biblioteca, espacio libre mínimo y porcentaje de aviso.
- Frecuencia y retención de copias.
- Bot de Discord opcional, token, usuario administrador y roles autorizados.
- Biblioteca web local o con acceso no local protegido por token.
- Pausas, reintentos y opciones del extractor.

Cuando la carpeta está bajo /media, /mnt o /run/media en Linux, SocialVault guarda el punto de montaje real. Si el disco está desconectado durante la instalación, solicita la ruta esperada y no crea carpetas en la tarjeta SD. La cola se bloquea si el disco no está montado o la biblioteca no está dentro de él. Así evita escribir accidentalmente en la tarjeta SD.

## Biblioteca web

Con el motor en marcha, abre en la Raspberry Pi:

http://127.0.0.1:8765

La web lee automáticamente el USB configurado. También puedes abrir SocialVault-Library.html directamente en otro equipo, pulsar **Elegir carpeta** y seleccionar la biblioteca. En modo portátil, el navegador reproduce los archivos seleccionados desde ese equipo.

El acceso web no local requiere un token en .env y debe exponerse mediante HTTPS o VPN privada; no publiques directamente el puerto.

## Bot Discord

El bot de control es opcional. Si lo activas, añade el bot a tu servidor con los permisos de aplicaciones/comandos necesarios. El instalador solicita el token, tu ID de usuario y los IDs de roles autorizados.

Comandos: /control, /sistema, /estado, /cola, /errores, /actividad y /salud.

## Inicio automático

Al terminar la configuración, el instalador pregunta si quieres habilitar el inicio automático. En Raspberry Pi se recomienda responder **Sí**: crea y habilita `socialvault.service` con el mismo Python del entorno virtual, y arranca SocialVault. Si prefieres configurarlo después, ejecuta:

- Windows: .\.venv\Scripts\python.exe scripts/autostart.py
- macOS/Linux: .venv/bin/python scripts/autostart.py

El script configura el inicio automático del usuario y habilita el servicio. Si el instalador ya lo ha habilitado, no ejecutes `main.py` manualmente: el servicio ya está en marcha. En Raspberry Pi, para iniciar con el encendido aunque no haya sesión abierta:

~~~bash
sudo loginctl enable-linger "$USER"
~~~

Para quitar el inicio automático:

~~~bash
.venv/bin/python scripts/autostart.py --remove
~~~

## Comandos CLI

~~~bash
python main.py --status
python main.py --diagnostics
python main.py --check-now
python main.py --add-channel
python main.py --list-creators
python main.py --backup
~~~

## Actualizar yt-dlp

- Windows: .\.venv\Scripts\python.exe -m pip install --upgrade yt-dlp
- macOS/Linux: .venv/bin/python -m pip install --upgrade yt-dlp


## Restaurar una copia de seguridad

La restauración es manual y requiere detener SocialVault. No elimina ni modifica los archivos multimedia de la biblioteca.

Linux / Raspberry Pi:

~~~bash
systemctl --user stop socialvault.service
.venv/bin/python scripts/restore_backup.py backups/socialvault-FECHA.sqlite3
systemctl --user start socialvault.service
~~~

El instalador solicita escribir `RESTAURAR` antes de continuar. Si existe un ZIP `.config.zip` con el mismo nombre base, también restaura `settings.json` y `channels.txt`. Nunca restaura `.env`, cookies ni tokens. La base de datos anterior se conserva con el sufijo `.pre-restore-` para poder volver atrás.
