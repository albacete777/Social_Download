import asyncio
import logging
import os
import subprocess
import sys
import threading
from importlib.metadata import version

import discord
import httpx
from packaging.version import Version


class YtDlpUpdateBot:
    """Bot opcional que anuncia releases y permite actualizar yt-dlp desde Discord."""

    def __init__(self, token, channel_id, interval=21600, operation_lock=None):
        self.token, self.channel_id = token, int(channel_id)
        self.interval = max(3600, int(interval))
        self.logger = logging.getLogger("socialvault.discord_updates")
        self.client = discord.Client(intents=discord.Intents.none())
        self.thread = None
        self._watch_task = None
        self._last_notified = None
        self._update_lock = threading.Lock()
        self.operation_lock = operation_lock or threading.Lock()
        self._view_registered = False
        self.view = UpdateNowView(self)
        self.client.event(self.on_ready)

    async def _send_updates_webhook(self, message, everyone=False):
        webhook = os.getenv("DISCORD_UPDATES_WEBHOOK_URL")
        if not webhook:
            return False
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.post(webhook, json={
                    "content": message[:1900],
                    "allowed_mentions": {"parse": ["everyone"] if everyone else []},
                })
                response.raise_for_status()
            return True
        except Exception:
            self.logger.exception("No se pudo enviar el aviso al webhook de actualizaciones.")
            return False

    async def latest_version(self):
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get("https://pypi.org/pypi/yt-dlp/json")
            response.raise_for_status()
            return response.json()["info"]["version"]

    async def on_ready(self):
        self.logger.info("Bot de actualizaciones Discord conectado.")
        if not self._view_registered:
            self.client.add_view(self.view)
            self._view_registered = True
        if self._watch_task is None:
            self._watch_task = asyncio.create_task(self._watch())

    async def _watch(self):
        while not self.client.is_closed():
            try:
                current, latest = version("yt-dlp"), await self.latest_version()
                if Version(latest) > Version(current) and latest != self._last_notified:
                    channel = self.client.get_channel(self.channel_id) or await self.client.fetch_channel(self.channel_id)
                    ping_sent = await self._send_updates_webhook(
                        f"@everyone **Nueva versión de yt-dlp disponible**\\nInstalada: {current} · Disponible: {latest}",
                        everyone=True,
                    )
                    alert = f"**Actualización disponible: yt-dlp {latest}**\\nPulsa el botón para actualizar ahora."
                    if not ping_sent:
                        alert = f"@everyone {alert}"
                    await channel.send(
                        alert,
                        view=self.view,
                        allowed_mentions=discord.AllowedMentions(everyone=not ping_sent),
                    )
                    self._last_notified = latest
            except Exception:
                self.logger.exception("Error comprobando la versión de yt-dlp.")
            await asyncio.sleep(self.interval)

    async def update_now(self, interaction):
        if not self._update_lock.acquire(blocking=False):
            await interaction.response.send_message("Ya hay una actualización en curso.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        await asyncio.to_thread(self.operation_lock.acquire)
        try:
            process = await asyncio.create_subprocess_exec(
                sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
            output, _ = await process.communicate()
            tail = output.decode("utf-8", errors="replace")[-1000:]
            if process.returncode == 0:
                current = version("yt-dlp")
                await interaction.followup.send(
                    f"**yt-dlp actualizado correctamente a {current}.** Reinicia SocialVault para cargar la nueva versión.",
                    ephemeral=True)
                await interaction.channel.send(f"SocialVault: actualización completada. yt-dlp {current}.")
                await self._send_updates_webhook(f"**SocialVault: actualización completada. yt-dlp {current}.**")
            else:
                await interaction.followup.send(
                    f"**La actualización ha fallado** (código {process.returncode}).\n```\n{tail}\n```",
                    ephemeral=True)
        except Exception as exc:
            self.logger.exception("No se pudo actualizar yt-dlp.")
            await interaction.followup.send(f"Error actualizando yt-dlp: {exc}", ephemeral=True)
        finally:
            self.operation_lock.release()
            self._update_lock.release()

    def start(self):
        if not self.token or not self.channel_id:
            return False
        def runner():
            asyncio.run(self.client.start(self.token))
        self.thread = threading.Thread(target=runner, name="socialvault-discord-bot", daemon=True)
        self.thread.start()
        return True

    def close(self):
        if self.client.is_ready():
            asyncio.run_coroutine_threadsafe(self.client.close(), self.client.loop)


class UpdateNowView(discord.ui.View):
    def __init__(self, updater):
        super().__init__(timeout=None)
        self.add_item(UpdateNowButton(updater))


class UpdateNowButton(discord.ui.Button):
    def __init__(self, updater):
        super().__init__(label="Actualizar ahora", style=discord.ButtonStyle.success,
                         custom_id="socialvault:ytdlp:update")
        self.updater = updater

    async def callback(self, interaction):
        await self.updater.update_now(interaction)
