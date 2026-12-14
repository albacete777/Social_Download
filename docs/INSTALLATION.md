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
.venv/bin/python main.py
~~~

## Linux / Raspberry Pi

Debian y Ubuntu:

~~~bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git ffmpeg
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

Cuando la carpeta está bajo /media, /mnt o /run/media en Linux, SocialVault guarda el punto de montaje y detiene la cola si el disco no está conectado. Así evita escribir accidentalmente en la tarjeta SD.

## Biblioteca web

Con el motor en marcha, abre en la Raspberry Pi:

http://127.0.0.1:8765

La web lee automáticamente el USB configurado. También puedes abrir src/socialvault/web/static/library.html directamente en otro equipo, pulsar **Elegir carpeta** y seleccionar la biblioteca. En modo portátil, el navegador reproduce los archivos seleccionados desde ese equipo.

El acceso web no local requiere un token en .env y debe exponerse mediante HTTPS o VPN privada; no publiques directamente el puerto.

## Bot Discord

El bot de control es opcional. Si lo activas, añade el bot a tu servidor con los permisos de aplicaciones/comandos necesarios. El instalador solicita el token, tu ID de usuario y los IDs de roles autorizados.

Comandos: /control, /sistema, /estado, /cola, /errores y /salud.

## Inicio automático (opcional)

Después de instalar, ejecuta:

- Windows: .\.venv\Scripts\python.exe scripts/autostart.py
- macOS/Linux: .venv/bin/python scripts/autostart.py

El script configura el inicio automático del usuario. En Linux, para iniciar con el encendido aunque no haya sesión abierta:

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
