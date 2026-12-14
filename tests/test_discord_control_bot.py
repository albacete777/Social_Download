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

    async def send_message(self, **kwargs):
        self.payload = kwargs


class FakeInteraction:
    def __init__(self):
        self.user = SimpleNamespace(id=123, roles=[])
        self.response = FakeResponse()

    async def original_response(self):
        return SimpleNamespace(edit=lambda **kwargs: None)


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
