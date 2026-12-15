# Arquitectura de SocialVault v2

SocialVault se divide en cuatro piezas que comparten la misma base de datos y el mismo motor:

1. **Motor (core/)**: monitoriza perfiles, descubre publicaciones y procesa una cola persistente de una descarga a la vez.
2. **Adaptadores (platforms/)**: extraen publicaciones de YouTube, Instagram y TikTok mediante yt-dlp.
3. **Servicios (services/)**: clasificación de contenido, nombres portables, staging de descargas, metadatos, miniaturas, almacenamiento, backups, Discord y actualizaciones.
4. **Biblioteca web (web/)**: escáner de carpetas, API HTTP con streaming por rangos y HTML adaptable a las tres plataformas.

## Identidad de publicaciones

La identidad se basa en plataforma, creador e ID original. El título se usa para presentar y nombrar; no es la clave primaria. Cambiar el título no crea una publicación distinta.

Post.content_type registra la clasificación:
- YouTube: videos o shorts.
- Instagram: reels o publicaciones.
- TikTok: videos.

## Descarga segura

yt-dlp descarga dentro de un staging privado y persistente por publicación bajo la carpeta de contenido. Los fragmentos sobreviven a interrupciones para que yt-dlp pueda reanudarlos. SocialVault valida todos los archivos y sus SHA-256 en staging; después publica la carpeta completa con un cambio atómico de directorio y limpia el staging. Los archivos finales existentes no se sobrescriben con bytes diferentes. Las publicaciones de varios elementos conservan cada elemento multimedia que entregue el extractor.

No hay migración automática de carpetas al iniciar. El escáner web es de solo lectura y no mueve ni borra originales.

## Estado operativo

SQLite conserva publicaciones, tareas, descargas y ajustes de ejecución. La cola, el estado de pausa y las operaciones pendientes sobreviven a reinicios. Discord escribe las órdenes en la misma base de datos; el motor las procesa entre descargas, por lo que un reinicio o una actualización no corta una descarga activa.

## Biblioteca web

La API solo sirve archivos dentro de download_dir, verifica rutas resueltas y soporta Range para la reproducción. El host predeterminado es 127.0.0.1. El acceso no local requiere token y debe protegerse adicionalmente con HTTPS o una VPN privada.

El HTML portátil puede abrirse como archivo local y leer una carpeta seleccionada mediante el selector del navegador. Los vídeos no se copian a un servidor en ese modo.

## Copias y almacenamiento

Los backups programados incluyen SQLite y un ZIP de la configuración no secreta. .env, cookies y tokens nunca se incluyen. La protección de almacenamiento comprueba que la biblioteca esté dentro del punto de montaje externo, el espacio libre y el límite de biblioteca antes de iniciar una nueva descarga. Durante la descarga vuelve a comprobar el montaje y vigila el espacio ocupado, incluidos los fragmentos temporales, para detener el proceso si se alcanza un límite.


## Restauración de copias

La restauración es una operación offline y explícita. Verifica la integridad SQLite y el contenido del ZIP, limita los archivos de configuración a `settings.json` y `channels.txt`, excluye secretos y conserva una copia previa de la base de datos y configuración.
