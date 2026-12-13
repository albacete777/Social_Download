# Instalación por sistema operativo

SocialVault requiere Python 3.11 o superior y Git. Se recomienda instalar FFmpeg para que yt-dlp pueda combinar correctamente audio y vídeo cuando sea necesario. Ejecuta los comandos en una terminal, no dentro del intérprete interactivo de Python.

## Windows 10/11

### 1. Instalar requisitos
Abre **PowerShell**. Puedes instalar Python, Git y FFmpeg con WinGet:

```powershell
winget install Python.Python.3.12
winget install Git.Git
winget install Gyan.FFmpeg
```

También puedes instalarlos desde sus páginas oficiales. Durante la instalación de Python, activa la opción **Add Python to PATH**.

Cierra y vuelve a abrir PowerShell después de instalar para actualizar el PATH. Comprueba:

```powershell
py --version
git --version
ffmpeg -version
```

Python debe mostrar la versión 3.11 o superior.

### 2. Descargar e instalar SocialVault

```powershell
git clone https://github.com/albacete777/Social_Download.git
cd Social_Download
py setup.py
```

En el asistente:
1. Confirma la creación del entorno virtual `.venv`.
2. Indica la carpeta donde quieres guardar los vídeos. Puede ser, por ejemplo, `D:\SocialVault\Videos`.
3. Decide si quieres configurar el webhook de Discord.

### 3. Ejecutar

```powershell
.\.venv\Scripts\python.exe main.py
```

Para consultar el estado:

```powershell
.\.venv\Scripts\python.exe main.py --status
```

## macOS

### 1. Instalar requisitos
Instala las herramientas de línea de comandos de Apple y Homebrew:

```bash
xcode-select --install
```

Si Homebrew no está instalado, sigue las instrucciones de https://brew.sh/. Después:

```bash
brew install python@3.12 git ffmpeg
```

Comprueba las instalaciones:

```bash
python3 --version
git --version
ffmpeg -version
```

Python debe mostrar la versión 3.11 o superior.

### 2. Descargar e instalar SocialVault

```bash
git clone https://github.com/albacete777/Social_Download.git
cd Social_Download
python3 setup.py
```

En el asistente, acepta crear el entorno virtual, elige la carpeta raíz de vídeos (por ejemplo, `~/Movies/SocialVault`) y configura Discord si lo necesitas.

### 3. Ejecutar

```bash
.venv/bin/python main.py
```

Para consultar el estado:

```bash
.venv/bin/python main.py --status
```

## Linux

### Debian y Ubuntu

Instala Python, el módulo venv, pip, Git y FFmpeg:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git ffmpeg
```

Comprueba las versiones:

```bash
python3 --version
git --version
ffmpeg -version
```

Se necesita Python 3.11 o superior. Si el repositorio de tu distribución ofrece una versión anterior, instala Python 3.11+ desde una fuente adecuada para tu distribución antes de continuar.

### Fedora

```bash
sudo dnf install -y python3 git ffmpeg
```

Asegúrate de tener disponible el módulo venv y Python 3.11+.

### Arch Linux

```bash
sudo pacman -Syu python git ffmpeg
```

### openSUSE

```bash
sudo zypper install python311 python311-pip git ffmpeg
```

Los nombres de paquetes pueden variar según la versión y los repositorios habilitados. Instala también el soporte venv correspondiente.

### Descargar e instalar SocialVault

Desde la terminal:

```bash
git clone https://github.com/albacete777/Social_Download.git
cd Social_Download
python3 setup.py
```

En el asistente, acepta crear `.venv`, elige dónde guardar los vídeos (por ejemplo, `/home/tu_usuario/Videos/SocialVault`) y configura Discord si lo necesitas.

### Ejecutar

```bash
.venv/bin/python main.py
```

Para consultar el estado:

```bash
.venv/bin/python main.py --status
```

## Inicio automático (opcional)

Después de instalar SocialVault, ejecuta una vez el script desde la carpeta raíz del repositorio:

- **Windows (PowerShell):** ` .\.venv\Scripts\python.exe scripts/autostart.py`
- **macOS:** `.venv/bin/python scripts/autostart.py`
- **Linux:** `.venv/bin/python scripts/autostart.py`

El script detecta el sistema y configura el inicio automático del usuario: carpeta Inicio de Windows, agente launchd en macOS o servicio systemd de usuario en Linux. En Windows y macOS se inicia al iniciar sesión; Linux también inicia con la sesión de usuario. Para que el servicio de Linux arranque desde el encendido aunque no haya inicio de sesión:

```bash
sudo loginctl enable-linger "$USER"
```

El programa debe tener acceso a Internet y el equipo debe estar encendido. No es posible descargar mientras el equipo está apagado. La base SQLite y la cola persistente conservan las tareas pendientes para que se procesen cuando SocialVault vuelva a ejecutarse. En macOS/Linux, el gestor de servicios vuelve a iniciar el proceso si se cierra inesperadamente.

Para quitarlo:
```bash
.venv/bin/python scripts/autostart.py --remove
```
En Windows utiliza:
```powershell
.\.venv\Scripts\python.exe scripts/autostart.py --remove
```

## Carpeta de descargas

El instalador crea la carpeta indicada si no existe y comprueba que SocialVault tenga permiso de escritura. La ubicación se guarda en `config/settings.json`, en la clave `download_dir`. Para cambiarla más adelante, edita esa clave; las nuevas descargas usarán la nueva ubicación. Los archivos que ya se descargaron no se mueven automáticamente.

Las carpetas se organizan por creador, plataforma y tipo de contenido:

```text
<download_dir>/<creador>/<plataforma>/videos/
```

## Actualizar yt-dlp

- Windows: `.\.venv\Scripts\python.exe -m pip install --upgrade yt-dlp`
- macOS/Linux: `.venv/bin/python -m pip install --upgrade yt-dlp`

## Solución de problemas

- **No se reconoce `py` o `python3`:** reinstala Python y asegúrate de añadirlo al PATH; abre una terminal nueva.
- **No se reconoce `git`:** instala Git y abre una terminal nueva.
- **No se reconoce `ffmpeg`:** comprueba que FFmpeg está en el PATH; cierra y vuelve a abrir la terminal.
- **No se puede crear `.venv`:** comprueba permisos de escritura en la carpeta del proyecto y que Python incluya el módulo venv.
- **No se puede escribir en la carpeta de vídeos:** elige una ubicación donde tu usuario tenga permisos de escritura.
