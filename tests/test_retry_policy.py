import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from socialvault.core.download_manager import _retry_delay_seconds


def test_retry_delay_progresses_to_two_hour_cap():
    assert [_retry_delay_seconds(i) for i in range(1, 10)] == [
        300, 900, 1800, 2700, 3600, 4500, 5400, 6300, 7200
    ]
    assert _retry_delay_seconds(10) == 7200
    assert _retry_delay_seconds(100) == 7200
