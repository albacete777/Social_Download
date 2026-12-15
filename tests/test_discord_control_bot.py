import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.database.database import Database
from socialvault.database.models import Creator, Channel, Post, QueueTask
from socialvault.services.discord_control_bot import DiscordControlBot


class FakeResponse:
    def __init__(self):
        self.payload = None

    async def send_message(self, *args, **kwargs):
        self.payload = {"args": args, **kwargs}


class FakeMessage:
    async def edit(self, **kwargs):
        self.payload = kwargs


class FakeInteraction:
    def __init__(self):
        self.user = SimpleNamespace(id=123, roles=[], display_name="Admin")
        self.response = FakeResponse()
        self.message = FakeMessage()

    async def original_response(self):
        return self.message


def test_discord_queue_command_creates_paginated_view(tmp_path):
    db = Database(f"sqlite:///{tmp_path/'discord-queue.sqlite3'}")
    db.initialize()
    with db.Session() as session:
        creator = Creator(name="creator")
        session.add(creator)
        session.flush()
        channel = Channel(creator_id=creator.id, platform="youtube", url="https://youtube.com/@creator")
        session.add(channel)
        session.flush()
        for index in range(11):
            post = Post(
                platform="youtube", channel_id=channel.id,
                original_id=f"post{index}", title=f"Video {index}",
                url=f"https://youtube.com/watch?v=post{index}",
            )
            session.add(post)
            session.flush()
            session.add(QueueTask(post_id=post.id, status="QUEUED"))
        session.commit()

    bot = DiscordControlBot("not-a-real-token", db.Session, {"discord_admin_user_ids": ["123"]})
    command = bot.tree.get_command("cola")
    interaction = FakeInteraction()
    asyncio.run(command.callback(interaction))

    view = interaction.response.payload["view"]
    assert view.page_count == 2
    assert view.previous.disabled is True
    assert view.next.disabled is False
    assert "Página 1/2" in interaction.response.payload["embed"].footer.text


def test_discord_control_buttons_are_disabled_after_timeout(tmp_path):
    db = Database(f"sqlite:///{tmp_path/'discord-control.sqlite3'}")
    db.initialize()
    bot = DiscordControlBot("not-a-real-token", db.Session, {"discord_admin_user_ids": ["123"]})
    command = bot.tree.get_command("control")
    interaction = FakeInteraction()
    asyncio.run(command.callback(interaction))

    view = interaction.response.payload["view"]
    assert view.message is interaction.message
    asyncio.run(view.on_timeout())
    assert all(button.disabled for button in view.children)
    assert interaction.message.payload["view"] is view
    assert bot.tree.get_command("actividad") is not None


def test_discord_queue_button_persists_mode_and_audit_actor(tmp_path):
    from socialvault.database.models import AuditLog, ApplicationSetting

    db = Database(f"sqlite:///{tmp_path/'discord-audit.sqlite3'}")
    db.initialize()
    bot = DiscordControlBot("not-a-real-token", db.Session, {"discord_admin_user_ids": ["123"]})
    command = bot.tree.get_command("control")
    interaction = FakeInteraction()
    asyncio.run(command.callback(interaction))
    view = interaction.response.payload["view"]
    asyncio.run(view._apply(interaction, "paused", "pausada"))
    assert all(button.disabled for button in view.children)
    assert interaction.message.payload["view"] is view
    # Old controls cannot override the action or write a second audit entry.
    asyncio.run(view._apply(interaction, "stopped", "detenida"))

    with db.Session() as session:
        mode = session.get(ApplicationSetting, "queue_mode")
        audit = session.query(AuditLog).one()
        assert mode.value == "paused"
        assert audit.actor_id == "123"
        assert audit.actor_name == "Admin"
        assert audit.action == "queue:paused"
        assert audit.result == "applied"
