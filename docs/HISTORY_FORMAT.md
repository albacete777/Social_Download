# Formato de historial

Cada creador tiene `creators/<nombre>/historial.txt`. Los eventos se añaden, nunca se truncan, con fecha local, categoría y descripción. Categorías: INFO, MONITOR, DETECTION, DOWNLOAD, SUCCESS, ERROR, PROFILE, CONFIG, MAINTENANCE y BACKUP.


Los mismos eventos operativos también se guardan en la tabla SQLite `audit_logs`, junto con las acciones de Discord y las operaciones del sistema. El comando `/actividad` muestra los eventos globales más recientes. Los archivos por creador usan saltos de línea reales y siguen siendo legibles aunque SQLite no esté disponible.
