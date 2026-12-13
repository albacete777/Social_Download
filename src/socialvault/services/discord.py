import os
import httpx
import logging


class DiscordNotifier:
    def __init__(self, enabled=False, webhook=None):
        self.webhook = webhook or os.getenv("DISCORD_WEBHOOK_URL")
        self.enabled = bool(enabled and self.webhook)
        self.logger = logging.getLogger("socialvault.discord")
        if enabled and not self.webhook:
            self.logger.warning(
                "Discord está activado en settings, pero falta DISCORD_WEBHOOK_URL en .env."
            )
        elif not enabled and self.webhook:
            self.logger.info(
                "Hay un webhook configurado, pero discord_enabled=false; no se enviarán notificaciones."
            )

    def send(self, message: str) -> bool:
        if not self.enabled:
            return False
        try:
            response = httpx.post(
                self.webhook,
                json={"content": message[:1900]},
                timeout=15,
            )
            response.raise_for_status()
            return True
        except Exception:
            self.logger.exception("No se pudo enviar notificación Discord.")
            return False
