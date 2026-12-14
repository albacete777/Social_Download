import os
import httpx
import logging


class DiscordNotifier:
    """Envía avisos a un webhook único o separa descargas, actualizaciones y alertas."""

    def __init__(self, enabled=False, webhook=None, mode="single"):
        self.enabled = bool(enabled)
        self.mode = mode
        self.logger = logging.getLogger("socialvault.discord")
        self.webhooks = {
            "downloads": webhook or os.getenv("DISCORD_DOWNLOADS_WEBHOOK_URL") or os.getenv("DISCORD_WEBHOOK_URL"),
            "updates": os.getenv("DISCORD_UPDATES_WEBHOOK_URL") or webhook or os.getenv("DISCORD_WEBHOOK_URL"),
            "alerts": os.getenv("DISCORD_ALERTS_WEBHOOK_URL") or webhook or os.getenv("DISCORD_WEBHOOK_URL"),
        }
        if mode == "single":
            shared = self.webhooks["downloads"]
            self.webhooks = {key: shared for key in self.webhooks}
        if self.enabled and not any(self.webhooks.values()):
            self.logger.warning("Discord está activado, pero no hay webhooks configurados.")

    def send(self, message: str, category="alerts", *, everyone=False) -> bool:
        if not self.enabled:
            return False
        webhook = self.webhooks.get(category) or self.webhooks.get("alerts")
        if not webhook:
            self.logger.warning("No hay webhook Discord para la categoría %s.", category)
            return False
        try:
            allowed = {"parse": ["everyone"]} if everyone else {"parse": []}
            response = httpx.post(webhook, json={"content": message[:1900], "allowed_mentions": allowed}, timeout=15)
            response.raise_for_status()
            return True
        except Exception:
            self.logger.exception("No se pudo enviar notificación Discord (%s).", category)
            return False
