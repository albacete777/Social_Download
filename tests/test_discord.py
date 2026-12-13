import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.services.discord import DiscordNotifier

def test_discord_disabled():
    assert DiscordNotifier(enabled=False, webhook="").send("hello") is False
