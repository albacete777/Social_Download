# Solución de problemas

- **El disco externo no está montado:** conecta el USB y comprueba el punto de montaje configurado. SocialVault pausa la cola para no escribir en el almacenamiento interno.
- **Límite de almacenamiento:** libera espacio o aumenta storage_limit_gb; después pulsa Encender en Discord o reinicia la cola.
- **Queda poco espacio libre:** revisa minimum_free_space_gb y el espacio disponible del volumen.
- **Extractor fallido:** actualiza yt-dlp; la plataforma puede haber cambiado o requerir acceso que no tienes.
- **Audio/vídeo separado o sin miniatura:** instala FFmpeg y comprueba ffmpeg -version.
- **Discord no conecta:** comprueba DISCORD_BOT_TOKEN en .env, activa el bot y revisa IDs de usuario/roles. Para notificaciones webhook revisa DISCORD_WEBHOOK_URL.
- **Los comandos slash no aparecen:** espera la sincronización de Discord y comprueba que el bot fue invitado con permiso para usar comandos de aplicaciones.
- **Acceso web local:** abre http://127.0.0.1:8765 en la Raspberry Pi.
- **Acceso web desde fuera:** configura web_host=0.0.0.0, SOCIALVAULT_WEB_TOKEN y una VPN o proxy HTTPS. No expongas el puerto directamente a Internet.
- **HTML portátil vacío:** selecciona la raíz de la biblioteca o la carpeta de un creador; no selecciones únicamente la carpeta youtube/instagram/tiktok.
- **No se puede escribir en la biblioteca:** comprueba permisos y que el disco esté montado.
- **Diagnóstico:** ejecuta .venv/bin/python main.py --diagnostics (Windows: .venv\Scripts\python.exe main.py --diagnostics).
