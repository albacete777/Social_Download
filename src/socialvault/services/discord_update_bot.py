import asyncio
import json
import logging
import os
import sys
import threading
from datetime import datetime, timedelta
from importlib.metadata import version
from pathlib import Path

import discord
import httpx
from packaging.version import Version


class YtDlpUpdateBot:
    """Detecta versiones nuevas y actualiza yt-dlp automáticamente durante la madrugada."""

    def __init__(self, token, channel_id, interval=21600, operation_lock=None,
                 update_hour=3, state_path="config/ytdlp_update_state.json", shared_client=None):
        self.token, self.channel_id = token, int(channel_id)
        self.interval = max(3600, int(interval))
        self.update_hour = int(update_hour) if int(update_hour) in (3, 4) else 3
        self.state_path = Path(state_path)
        self.logger = logging.getLogger("socialvault.discord_updates")
        self.shared_client = shared_client is not None
        self.client = shared_client or discord.Client(intents=discord.Intents.none())
        self.thread = None
        self._watch_task = None
        self.operation_lock = operation_lock or threading.Lock()
        self.pending = self._load_state()
        if self.shared_client:
            self.client.add_listener(self._on_shared_ready, "on_ready")
        else:
            self.client.event(self.on_ready)

    def _load_state(self):
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
            pending = data.get("pending")
            if pending and pending.get("new_version") and pending.get("scheduled_at"):
                return pending
        except (OSError, ValueError, TypeError):
            pass
        return None

    def _save_state(self):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(
            json.dumps({"pending": self.pending}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def _schedule_datetime(self, now):
        scheduled = now.replace(hour=self.update_hour, minute=0, second=0, microsecond=0)
        if scheduled <= now:
            scheduled += timedelta(days=1)
        return scheduled

    async def latest_version(self):
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get("https://pypi.org/pypi/yt-dlp/json")
            response.raise_for_status()
            return response.json()["info"]["version"]

    async def _notify(self, message):
        webhook = os.getenv("DISCORD_UPDATES_WEBHOOK_URL")
        if webhook:
            try:
                async with httpx.AsyncClient(timeout=15) as client:
                    response = await client.post(webhook, json={
                        "content": message[:1900],
                        "allowed_mentions": {"parse": []},
                    })
                    response.raise_for_status()
                    return True
            except Exception:
                self.logger.exception("No se pudo enviar el aviso al webhook de actualizaciones.")
        try:
            channel = self.client.get_channel(self.channel_id) or await self.client.fetch_channel(self.channel_id)
            await channel.send(message[:1900], allowed_mentions=discord.AllowedMentions.none())
            return True
        except Exception:
            self.logger.exception("No se pudo enviar el aviso al canal de Discord.")
            return False

    def _start_watch(self):
        if self._watch_task is None or self._watch_task.done():
            self._watch_task = asyncio.create_task(self._watch())

    async def on_ready(self):
        self.logger.info("Bot de actualizaciones Discord conectado.")
        self._start_watch()

    async def _on_shared_ready(self):
        self.logger.info("Comprobador de yt-dlp conectado al bot de control compartido.")
        self._start_watch()

    async def _stop_watch(self):
        if self._watch_task and not self._watch_task.done():
            self._watch_task.cancel()
            await asyncio.gather(self._watch_task, return_exceptions=True)
        self._watch_task = None

    async def _detect_update(self):
        current = version("yt-dlp")
        latest = await self.latest_version()
        if Version(latest) <= Version(current):
            return
        if self.pending and self.pending.get("new_version") == latest:
            return
        scheduled = self._schedule_datetime(datetime.now().astimezone())
        self.pending = {
            "old_version": current,
            "new_version": latest,
            "scheduled_at": scheduled.isoformat(),
        }
        self._save_state()
        await self._notify(
            f"**SocialVault — actualización de yt-dlp programada**\n"
            f"Versión instalada: `{current}`\n"
            f"Nueva versión: `{latest}`\n"
            f"Se actualizará automáticamente esta madrugada a las **{self.update_hour:02d}:00** "
            f"(hora local del equipo), para no interferir con las descargas."
        )

    async def _perform_scheduled_update(self):
        pending = self.pending
        if not pending:
            return
        old_version = pending.get("old_version") or version("yt-dlp")
        new_version = pending.get("new_version")
        await asyncio.to_thread(self.operation_lock.acquire)
        try:
            process = await asyncio.create_subprocess_exec(
                sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            output, _ = await process.communicate()
            if process.returncode == 0:
                installed_version = version("yt-dlp")
                message = (
                    "**SocialVault — actualización de yt-dlp completada**\n"
                    f"Versión anterior: `{old_version}`\n"
                    f"Versión nueva instalada: `{installed_version}`"
                )
                if new_version and Version(installed_version) < Version(new_version):
                    message += "\nLa versión instalada todavía no coincide con la última detectada."
                await self._notify(message)
                self.logger.info("yt-dlp actualizado de %s a %s.", old_version, installed_version)
                self.pending = None
                self._save_state()
            else:
                tail = output.decode("utf-8", errors="replace")[-900:]
                await self._notify(
                    f"**SocialVault — no se pudo actualizar yt-dlp**\n"
                    f"Versión anterior: `{old_version}` · Objetivo: `{new_version}`\n"
                    f"```\n{tail}\n```"
                )
                self.logger.error("Falló la actualización programada de yt-dlp (código %s).", process.returncode)
                retry_at = self._schedule_datetime(datetime.now().astimezone())
                self.pending["scheduled_at"] = retry_at.isoformat()
                self._save_state()
        except Exception:
            self.logger.exception("Error durante la actualización programada de yt-dlp.")
            retry_at = self._schedule_datetime(datetime.now().astimezone())
            self.pending["scheduled_at"] = retry_at.isoformat()
            self._save_state()
            await self._notify(
                f"**SocialVault — error actualizando yt-dlp**\n"
                f"Versión anterior: `{old_version}` · Objetivo: `{new_version}`"
            )
        finally:
            self.operation_lock.release()

    async def _watch(self):
        loop = asyncio.get_running_loop()
        next_check = loop.time()
        while not self.client.is_closed():
            try:
                now = datetime.now().astimezone()
                if self.pending:
                    scheduled = datetime.fromisoformat(self.pending["scheduled_at"])
                    if now >= scheduled:
                        await self._perform_scheduled_update()
                        next_check = loop.time()
                if not self.pending and loop.time() >= next_check:
                    await self._detect_update()
                    next_check = loop.time() + self.interval
            except Exception:
                self.logger.exception("Error en el planificador de actualizaciones de yt-dlp.")
                next_check = loop.time() + self.interval
            await asyncio.sleep(30)

    def start(self):
        if not self.token or not self.channel_id:
            return False
        if self.shared_client:
            # The control bot owns the Gateway connection; its on_ready listener
            # starts this watch task without opening a second session with the token.
            return True

        def runner():
            try:
                asyncio.run(self.client.start(self.token))
            except Exception:
                self.logger.exception("El bot de actualizaciones Discord se ha detenido.")

        self.thread = threading.Thread(target=runner, name="socialvault-discord-updater", daemon=True)
        self.thread.start()
        return True

    def close(self):
        if self.shared_client:
            loop = getattr(self.client, "loop", None)
            if loop and not loop.is_closed():
                future = asyncio.run_coroutine_threadsafe(self._stop_watch(), loop)
                try:
                    future.result(timeout=3)
                except Exception:
                    self.logger.exception("No se pudo detener ordenadamente el comprobador de yt-dlp.")
            return
        if self.client.is_ready() and self.client.loop:
            asyncio.run_coroutine_threadsafe(self.client.close(), self.client.loop)
