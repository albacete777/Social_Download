from __future__ import annotations

import asyncio
import logging
import threading
from collections import Counter
from datetime import timezone

import discord
from discord import app_commands
from sqlalchemy import select

from ..database.models import QueueTask, Post, Channel, Creator, AuditLog
from .runtime_state import get_runtime_value, set_runtime_value, request_system_action
from .health import collect_health


class DiscordControlBot:
    """Slash-command control surface for the shared SocialVault queue and process."""

    def __init__(self, token: str, session_factory, settings: dict):
        self.token = token
        self.Session = session_factory
        self.settings = settings
        self.logger = logging.getLogger("socialvault.discord_control")
        self.client = discord.Client(intents=discord.Intents.none())
        self.tree = app_commands.CommandTree(self.client)
        self.thread = None
        self._register_commands()
        self.client.event(self.on_ready)

    def _allowed(self, interaction: discord.Interaction, permission: str) -> bool:
        user_id = str(interaction.user.id)
        admins = {str(value) for value in self.settings.get("discord_admin_user_ids", [])}
        if user_id in admins:
            return True
        role_map = self.settings.get("discord_role_permissions", {}) or {}
        allowed_roles = {str(value) for value in role_map.get(permission, [])}
        member_roles = {str(role.id) for role in getattr(interaction.user, "roles", [])}
        return bool(allowed_roles.intersection(member_roles))

    async def _require(self, interaction: discord.Interaction, permission: str) -> bool:
        if self._allowed(interaction, permission):
            return True
        self._audit(interaction, f"permission:{permission}", "denied", "Permiso insuficiente.")
        await interaction.response.send_message(
            "No tienes permiso para utilizar esta función de SocialVault.",
            ephemeral=True,
        )
        return False

    def _audit(self, interaction: discord.Interaction, action: str, result: str, details: str = ""):
        try:
            user = interaction.user
            with self.Session() as session:
                session.add(AuditLog(
                    actor_id=str(user.id),
                    actor_name=str(getattr(user, "display_name", getattr(user, "name", user.id)))[:160],
                    action=action[:100],
                    result=result[:40],
                    details=details[:2000] if details else None,
                ))
                session.commit()
        except Exception:
            self.logger.exception("No se pudo guardar la auditoría de Discord.")

    def _set_queue_mode(self, mode: str):
        with self.Session() as session:
            set_runtime_value(session, "queue_mode", mode)

    def _queue_mode(self) -> str:
        with self.Session() as session:
            return get_runtime_value(session, "queue_mode", "running") or "running"

    async def on_ready(self):
        try:
            synced = await self.tree.sync()
            self.logger.info("Bot de control conectado; %s comandos slash sincronizados.", len(synced))
        except Exception:
            self.logger.exception("No se pudieron sincronizar los comandos slash.")

    def _register_commands(self):
        bot = self

        class ExpiringView(discord.ui.View):
            def __init__(self, timeout=300):
                super().__init__(timeout=timeout)
                self.message = None

            async def disable_message(self):
                for child in self.children:
                    child.disabled = True
                if self.message:
                    try:
                        await self.message.edit(view=self)
                    except discord.HTTPException:
                        pass

            async def on_timeout(self):
                await self.disable_message()

        class QueueControlView(ExpiringView):
            def __init__(self):
                super().__init__(timeout=300)
                self._used = False

            async def _apply(self, interaction, mode, label):
                if not await bot._require(interaction, "queue_control"):
                    return
                if self._used:
                    await interaction.response.send_message("Estos controles ya se utilizaron. Ejecuta /control para obtener botones nuevos.", ephemeral=True)
                    return
                self._used = True
                bot._set_queue_mode(mode)
                bot._audit(interaction, f"queue:{mode}", "applied", "La orden se aplicó a la cola persistente.")
                await interaction.response.send_message(
                    f"Cola {label}. La descarga que ya esté en curso podrá terminar.",
                    ephemeral=True,
                )
                await self.disable_message()
                self.stop()

            @discord.ui.button(label="Encender", style=discord.ButtonStyle.success, emoji="▶️")
            async def start_queue(self, interaction, button):
                await self._apply(interaction, "running", "activada")

            @discord.ui.button(label="Pausar", style=discord.ButtonStyle.primary, emoji="⏸️")
            async def pause_queue(self, interaction, button):
                await self._apply(interaction, "paused", "pausada")

            @discord.ui.button(label="Detener", style=discord.ButtonStyle.danger, emoji="⏹️")
            async def stop_queue(self, interaction, button):
                await self._apply(interaction, "stopped", "detenida")

        class ConfirmSystemView(ExpiringView):
            def __init__(self, action, label):
                super().__init__(timeout=60)
                self.action = action
                self.label = label

            @discord.ui.button(label="Confirmar operación", style=discord.ButtonStyle.danger)
            async def confirm(self, interaction, button):
                if not await bot._require(interaction, "system_control"):
                    return
                with bot.Session() as session:
                    accepted = request_system_action(
                        session, self.action,
                        actor_id=str(interaction.user.id),
                        actor_name=str(getattr(interaction.user, "display_name", getattr(interaction.user, "name", "Discord user"))),
                    )
                bot._audit(
                    interaction, f"system:{self.action}",
                    "queued" if accepted else "rejected",
                    "Operación pendiente hasta terminar la descarga activa." if accepted else "Ya había otra operación pendiente.",
                )
                message = (
                    f"Operación {self.label} solicitada. Se ejecutará al terminar la descarga activa."
                    if accepted else
                    "Ya hay otra operación del sistema pendiente. No se ha añadido una segunda."
                )
                await interaction.response.send_message(message, ephemeral=True)
                await self.disable_message()
                self.stop()

            @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
            async def cancel(self, interaction, button):
                bot._audit(interaction, f"system:{self.action}", "cancelled", "El usuario canceló la confirmación.")
                await interaction.response.send_message("Operación cancelada.", ephemeral=True)
                await self.disable_message()
                self.stop()

        class SystemControlView(ExpiringView):
            def __init__(self):
                super().__init__(timeout=300)
                self._used = False

            async def _request(self, interaction, action, label):
                if not await bot._require(interaction, "system_control"):
                    return
                if self._used:
                    await interaction.response.send_message("Este panel ya se utilizó. Ejecuta /sistema para obtener botones nuevos.", ephemeral=True)
                    return
                self._used = True
                confirmation = ConfirmSystemView(action, label)
                await interaction.response.send_message(
                    f"¿Confirmas la operación **{label}**? La descarga activa terminará antes.",
                    view=confirmation,
                    ephemeral=True,
                )
                confirmation.message = await interaction.original_response()
                await self.disable_message()
                self.stop()

            @discord.ui.button(label="Parar 10 minutos", style=discord.ButtonStyle.primary, emoji="⏱️")
            async def pause_ten_minutes(self, interaction, button):
                await self._request(interaction, "pause_10m", "la parada de 10 minutos")

            @discord.ui.button(label="Reiniciar", style=discord.ButtonStyle.secondary, emoji="🔄")
            async def restart(self, interaction, button):
                await self._request(interaction, "restart", "el reinicio")

            @discord.ui.button(label="Actualizar", style=discord.ButtonStyle.success, emoji="⬆️")
            async def update(self, interaction, button):
                await self._request(interaction, "update", "la actualización desde GitHub")

        @self.tree.command(name="control", description="Mostrar los controles de la cola de SocialVault")
        async def control(interaction: discord.Interaction):
            if not await self._require(interaction, "queue_control"):
                return
            mode = self._queue_mode()
            embed = discord.Embed(
                title="SocialVault · Control de cola",
                description=(
                    "**Encender:** reanuda las descargas pendientes.\n"
                    "**Pausar:** termina la descarga actual y no inicia otra.\n"
                    "**Detener:** detiene el procesamiento de la cola y conserva las tareas.\n\n"
                    f"Estado actual: **{mode}**."
                ),
                color=discord.Color.blurple(),
            )
            view = QueueControlView()
            await interaction.response.send_message(embed=embed, view=view)
            view.message = await interaction.original_response()

        @self.tree.command(name="sistema", description="Parar temporalmente, reiniciar o actualizar SocialVault")
        async def sistema(interaction: discord.Interaction):
            if not await self._require(interaction, "system_control"):
                return
            embed = discord.Embed(
                title="SocialVault · Acciones del sistema",
                description=(
                    "**Parar 10 minutos:** espera a que termine la descarga, detiene el proceso "
                    "durante diez minutos y lo inicia de nuevo.\n"
                    "**Reiniciar:** reinicia el proceso de SocialVault de forma ordenada.\n"
                    "**Actualizar:** obtiene la versión publicada en GitHub, instala dependencias, "
                    "ejecuta las pruebas y restaura la versión anterior si falla.\n\n"
                    "Todas estas operaciones esperan a que termine la descarga activa."
                ),
                color=discord.Color.dark_teal(),
            )
            view = SystemControlView()
            await interaction.response.send_message(embed=embed, view=view)
            view.message = await interaction.original_response()

        @self.tree.command(name="estado", description="Mostrar el estado de la cola de SocialVault")
        async def estado(interaction: discord.Interaction):
            if not await self._require(interaction, "view"):
                return
            with self.Session() as session:
                rows = list(session.execute(select(QueueTask.status)).all())
            counts = Counter(row[0] for row in rows)
            mode = self._queue_mode()
            labels = {
                "QUEUED": "En cola", "DOWNLOADING": "Descargando", "DONE": "Descargados",
                "FAILED": "Fallidos", "RETRY_WAIT": "Reintentando", "PAUSED": "En espera",
            }
            table = ["Estado              Cantidad", "-----------------------------"]
            for key in ("QUEUED", "DOWNLOADING", "DONE", "RETRY_WAIT", "FAILED", "PAUSED", "SKIPPED", "OMITTED"):
                table.append(f"{labels.get(key, key.title()):<20}{counts.get(key, 0):>6}")
            description = f"Cola: **{mode}**\n\n" + chr(96) * 3 + "text\n" + "\n".join(table) + "\n" + chr(96) * 3
            embed = discord.Embed(title="SocialVault · Estado", description=description)
            await interaction.response.send_message(embed=embed, ephemeral=True)

        class QueuePagesView(discord.ui.View):
            PAGE_SIZE = 10

            def __init__(self, rows):
                super().__init__(timeout=180)
                self.rows = rows
                self.page = 0
                self.message = None
                self._refresh_buttons()

            @property
            def page_count(self):
                return max(1, (len(self.rows) + self.PAGE_SIZE - 1) // self.PAGE_SIZE)

            def _refresh_buttons(self):
                self.previous.disabled = self.page <= 0
                self.next.disabled = self.page >= self.page_count - 1

            def make_embed(self):
                start = self.page * self.PAGE_SIZE
                page_rows = self.rows[start:start + self.PAGE_SIZE]
                lines = []
                for index, (post, task, _channel, creator) in enumerate(page_rows, start=start + 1):
                    title = (post.title or post.original_id).replace(chr(96), "'").replace("\\n", " ").replace("\\r", " ")[:65]
                    creator_name = creator.name.replace("\\n", " ").replace("\\r", " ")[:35]
                    lines.append(f"**#{index:03}** {title}\n{creator_name} · {post.platform} · {task.status}")
                content = "\\n\\n".join(lines) if lines else "No hay publicaciones pendientes."
                embed = discord.Embed(
                    title="SocialVault · Próximas descargas",
                    description=content,
                    color=discord.Color.blurple(),
                )
                embed.set_footer(text=f"Página {self.page + 1}/{self.page_count} · {len(self.rows)} publicaciones")
                return embed

            async def _change_page(self, interaction, delta):
                self.page = min(max(0, self.page + delta), self.page_count - 1)
                self._refresh_buttons()
                await interaction.response.edit_message(embed=self.make_embed(), view=self)

            @discord.ui.button(label="Anterior", style=discord.ButtonStyle.secondary, emoji="◀️")
            async def previous(self, interaction, button):
                await self._change_page(interaction, -1)

            @discord.ui.button(label="Siguiente", style=discord.ButtonStyle.secondary, emoji="▶️")
            async def next(self, interaction, button):
                await self._change_page(interaction, 1)

            async def on_timeout(self):
                for child in self.children:
                    child.disabled = True
                if self.message:
                    try:
                        await self.message.edit(view=self)
                    except discord.HTTPException:
                        pass

        @self.tree.command(name="cola", description="Ver las próximas publicaciones pendientes")
        async def cola(interaction: discord.Interaction):
            if not await self._require(interaction, "view"):
                return
            with self.Session() as session:
                records = session.execute(
                    select(Post, QueueTask, Channel, Creator)
                    .join(QueueTask, QueueTask.post_id == Post.id)
                    .join(Channel, Channel.id == Post.channel_id)
                    .join(Creator, Creator.id == Channel.creator_id)
                    .where(QueueTask.status.in_(["QUEUED", "DOWNLOADING", "RETRY_WAIT", "PAUSED"]))
                    .order_by(QueueTask.id).limit(100)
                ).all()
            view = QueuePagesView(records)
            await interaction.response.send_message(
                embed=view.make_embed(),
                view=view if view.page_count > 1 else None,
                ephemeral=True,
            )
            if view.page_count > 1:
                view.message = await interaction.original_response()

        @self.tree.command(name="salud", description="Comprobar el estado técnico de SocialVault")
        async def salud(interaction: discord.Interaction):
            if not await self._require(interaction, "view"):
                return
            with self.Session() as session:
                checks = collect_health(self.settings, session)
            lines = [
                f"{'OK' if check['ok'] else 'ERROR'} · **{check['name']}** — {check['detail']}"
                for check in checks
            ]
            embed = discord.Embed(
                title="SocialVault · Diagnóstico",
                description="\n".join(lines)[:4000],
                color=discord.Color.green() if all(check["ok"] for check in checks) else discord.Color.orange(),
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)

        @self.tree.command(name="errores", description="Ver publicaciones fallidas y pendientes de reintento")
        async def errores(interaction: discord.Interaction):
            if not await self._require(interaction, "view"):
                return
            with self.Session() as session:
                records = session.execute(
                    select(Post, QueueTask, Creator)
                    .join(QueueTask, QueueTask.post_id == Post.id)
                    .join(Channel, Channel.id == Post.channel_id)
                    .join(Creator, Creator.id == Channel.creator_id)
                    .where(QueueTask.status.in_(["FAILED", "RETRY_WAIT", "PAUSED"]))
                    .order_by(QueueTask.id.desc()).limit(10)
                ).all()
                lines = []
                for post, task, creator in records:
                    title = (post.title or post.original_id).replace(chr(96), "'")[:55]
                    reason = (task.error or "Sin detalle").replace(chr(96), "'").replace("\n", " ")[:180]
                    lines.append(f"{title} · {creator.name} · {task.status}\n> {reason}")
            content = "\n\n".join(lines) if lines else "No hay errores registrados."
            await interaction.response.send_message(
                embed=discord.Embed(title="SocialVault · Errores recientes", description=content[:4000]),
                ephemeral=True,
            )

        @self.tree.command(name="actividad", description="Ver el historial de acciones y operaciones")
        async def actividad(interaction: discord.Interaction):
            if not await self._require(interaction, "view"):
                return
            with self.Session() as session:
                records = list(session.scalars(
                    select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(15)
                ))
            lines = []
            for record in records:
                created = record.created_at
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                timestamp = created.astimezone().strftime("%d/%m %H:%M")
                actor = (record.actor_name or record.actor_id).replace("\\n", " ")[:35]
                details = (record.details or "").replace("\\n", " ").replace(chr(96), "'")[:100]
                lines.append(
                    f"`{timestamp}` **{actor}** · {record.action} · **{record.result}**"
                    + (f"\n> {details}" if details else "")
                )
            embed = discord.Embed(
                title="SocialVault · Actividad reciente",
                description="\n\n".join(lines) if lines else "Todavía no hay acciones registradas.",
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)

    def start(self) -> bool:
        if not self.token:
            return False

        def runner():
            try:
                asyncio.run(self.client.start(self.token))
            except Exception:
                self.logger.exception("El bot de control Discord se ha detenido.")

        self.thread = threading.Thread(target=runner, name="socialvault-discord-control", daemon=True)
        self.thread.start()
        return True

    def close(self):
        if self.client.is_ready() and self.client.loop:
            future = asyncio.run_coroutine_threadsafe(self.client.close(), self.client.loop)
            try:
                future.result(timeout=5)
            except Exception:
                self.logger.exception("No se pudo cerrar ordenadamente el bot de control.")
