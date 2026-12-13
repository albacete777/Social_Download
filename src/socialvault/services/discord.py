import os
import httpx
import logging

class DiscordNotifier:
    def __init__(self, enabled=False, webhook=None):
        self.enabled = enabled
        self.webhook = webhook or os.getenv("DISCORD_WEBHOOK_URL")
        self.logger = logging.getLogger("socialvault.discord")

    def send(self, message: str) -> bool:
        if not self.enabled or not self.webhook:
            return False
        try:
            response = httpx.post(self.webhook, json={"content": message[:1900]}, timeout=10)
            response.raise_for_status()
            return True
        except Exception:
            self.logger.exception("No se pudo enviar notificación Discord.")
            return False
