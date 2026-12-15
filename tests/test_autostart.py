import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import autostart


def test_linux_service_uses_current_python_and_project_paths(tmp_path, monkeypatch):
    root = tmp_path / "Social Vault"
    root.mkdir()
    target = tmp_path / "systemd" / "socialvault.service"
    calls = []

    monkeypatch.setattr(autostart, "ROOT", root)
    monkeypatch.setattr(autostart, "MAIN", root / "main.py")
    monkeypatch.setattr(autostart, "PYTHON", Path("/opt/social vault/.venv/bin/python"))
    monkeypatch.setattr(autostart, "linux_service_file", lambda: target)

    def fake_run(command):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(autostart, "run", fake_run)
    autostart.install_linux()

    unit = target.read_text(encoding="utf-8")
    assert "WorkingDirectory=" + str(root).replace(" ", r"\x20") in unit
    assert 'ExecStart="/opt/social vault/.venv/bin/python"' in unit
    assert f'"{root / "main.py"}"' in unit
    assert calls == [
        ["systemctl", "--user", "daemon-reload"],
        ["systemctl", "--user", "enable", "--now", "socialvault.service"],
    ]


def test_linux_service_installation_reports_systemd_failure(tmp_path, monkeypatch):
    root = tmp_path / "SocialVault"
    root.mkdir()
    target = tmp_path / "systemd" / "socialvault.service"
    monkeypatch.setattr(autostart, "ROOT", root)
    monkeypatch.setattr(autostart, "MAIN", root / "main.py")
    monkeypatch.setattr(autostart, "PYTHON", Path(sys.executable))
    monkeypatch.setattr(autostart, "linux_service_file", lambda: target)

    def fake_run(command):
        if command[-3:] == ["enable", "--now", "socialvault.service"]:
            return subprocess.CompletedProcess(command, 1, "", "user systemd unavailable")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(autostart, "run", fake_run)
    import pytest
    with pytest.raises(RuntimeError, match="user systemd unavailable"):
        autostart.install_linux()



def test_autostart_preserves_virtualenv_python_symlink(tmp_path, monkeypatch):
    virtualenv_python = tmp_path / ".venv" / "bin" / "python"
    virtualenv_python.parent.mkdir(parents=True)
    monkeypatch.setattr(autostart.sys, "executable", str(virtualenv_python))
    assert autostart.current_python() == virtualenv_python
