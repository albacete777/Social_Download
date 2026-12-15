# Changelog

## SocialVault v2 — reconstrucción publicada en main

- Motor de descargas con SQLite, cola persistente, deduplicación, staging reanudable y publicación atómica de medios validados.
- Organización por creador, plataforma, tipo de contenido, título e ID estable.
- Soporte de metadatos y carruseles de Instagram, miniaturas, SHA-256 y detección de duplicados.
- Protección del almacenamiento USB, límites de espacio y pausas ante límites de plataforma.
- Bot de Discord con permisos por usuario/rol, controles de cola y sistema, consultas y auditoría.
- Biblioteca web de solo lectura con streaming HTTP Range y HTML portátil con selección local de carpetas.
- Diagnóstico, copias de seguridad, restauración controlada y actualización con rollback.
- CI en cada push a main y en pull requests: Linux x86-64 y ARM64 (Python 3.11 y 3.13 en ARM64).
- Pendiente de validación física con Raspberry Pi, USB, descargas reales, Discord y navegadores.

## 0.1.0 — Primera entrega
- Núcleo SQLAlchemy/SQLite, adaptadores yt-dlp, cola persistente y descarga básica.
- Historial TXT por creador, metadatos JSON, Discord opcional, backup y CLI.
