import json
import time
from pathlib import Path


class RateLimitGuard:
    """Circuit breaker persistente para frenar la cola tras un HTTP 429."""

    def __init__(self, state_path="config/rate_limit_state.json", backoff=None):
        self.path = Path(state_path)
        self.backoff = backoff or [300, 900, 1800, 7200]
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _read(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _write(self, data):
        self.path.write_text(json.dumps(data, indent=2) + "\\n", encoding="utf-8")

    def register(self):
        data = self._read()
        failures = int(data.get("failures", 0)) + 1
        delay = self.backoff[min(failures - 1, len(self.backoff) - 1)]
        data.update({"failures": failures, "paused_until": time.time() + delay})
        self._write(data)
        return delay

    def remaining(self):
        data = self._read()
        remaining = max(0, int(float(data.get("paused_until", 0)) - time.time()))
        if remaining == 0 and data.get("failures"):
            data.update({"failures": 0, "paused_until": 0})
            self._write(data)
        return remaining
