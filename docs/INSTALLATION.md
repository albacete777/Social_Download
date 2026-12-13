# Instalación

1. Instala Python 3.11+ y Git.
2. Instala FFmpeg (recomendado): Windows mediante winget/chocolatey; macOS `brew install ffmpeg`; Debian/Ubuntu `sudo apt install ffmpeg`.
3. Clona el repositorio y ejecuta `python setup.py`.
4. Elige si quieres crear/reutilizar `.venv`.
5. Cuando el instalador lo pregunte, indica la carpeta donde quieres guardar los vídeos. Se comprobarán los permisos de escritura y la ruta se guardará en `config/settings.json`.
6. Registra canales con `python main.py --add-channel`.
7. Inicia con `python main.py`.

El instalador crea/reutiliza `.venv` si se solicita. En Linux/macOS, el ejecutable está en `.venv/bin/python`; en Windows, `.venv\\Scripts\\python.exe`.
