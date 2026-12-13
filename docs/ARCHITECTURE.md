# Arquitectura

`platforms/` implementa adaptadores; `core/` coordina monitorización, scheduler y cola; `services/` encapsula yt-dlp, historial, metadatos, Discord y backups; `database/` contiene modelos y conexión SQLite. SQLite conserva el estado operativo. `creators/<nombre>/historial.txt` es una bitácora legible adicional.
