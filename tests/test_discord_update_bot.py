import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.services.discord_update_bot import YtDlpUpdateBot


class FakeSharedClient:
    def __init__(self):
        self.listeners = []
        self.loop = None

    def add_listener(self, callback, name):
        self.listeners.append((callback, name))


def test_update_checker_reuses_control_bot_gateway_client(tmp_path):
    shared = FakeSharedClient()
    with patch("socialvault.services.discord_update_bot.discord.Client", side_effect=AssertionError("second client created")):
        updater = YtDlpUpdateBot(
            "token", 123, shared_client=shared, state_path=tmp_path / "state.json"
        )
    assert updater.client is shared
    assert updater.shared_client is True
    assert updater.start() is True
    assert updater.thread is None
    assert len(shared.listeners) == 1
    assert shared.listeners[0][1] == "on_ready"
    updater.close()
