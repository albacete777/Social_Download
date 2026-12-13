# Configuración

`config/settings.json` controla intervalo, carpeta de descargas, calidad, concurrencia, reintentos, logs y opciones yt-dlp. Los valores se validan al iniciar. Los secretos van en `.env`, nunca en JSON ni en Git.

## Carpeta de vídeos

Durante `python setup.py`, el instalador pregunta dónde quieres guardar los vídeos. Puedes introducir una ruta absoluta o relativa; las rutas relativas se resuelven desde la carpeta del proyecto. SocialVault crea la carpeta si no existe y comprueba que tenga permisos de escritura antes de guardarla.

La ruta elegida se almacena en `download_dir`. Para cambiarla más adelante, edita ese valor en `config/settings.json`. Las descargas nuevas se organizarán automáticamente como:

```text
<download_dir>/<creador>/<plataforma>/videos/
```

Cambiar la ruta no mueve los archivos descargados anteriormente.
