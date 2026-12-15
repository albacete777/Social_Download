import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.services import health


def test_health_checks_process_and_network_connectivity(tmp_path, monkeypatch):
    monkeypatch.setattr(health.httpx, "get", lambda *args, **kwargs: SimpleNamespace(raise_for_status=lambda: None))
    checks = health.collect_health({
        "download_dir": str(tmp_path / "library"),
        "minimum_free_space_gb": 0,
        "web_enabled": False,
    })
    by_name = {item["name"]: item for item in checks}
    assert by_name["Proceso principal"]["ok"] is True
    assert by_name["Conectividad"]["ok"] is True
