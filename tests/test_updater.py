import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import updater


def test_updater_refuses_untracked_local_files(tmp_path, monkeypatch):
    monkeypatch.setattr(updater, "ROOT", tmp_path)
    calls = []

    def fake_run(*args, cwd=None, check=True, text=True, capture_output=True):
        command = list(args)
        calls.append(tuple(command))
        if command[:3] == ["git", "branch", "--show-current"]:
            return subprocess.CompletedProcess(command, 0, stdout="main\\n", stderr="")
        if command[:3] == ["git", "rev-parse", "HEAD"]:
            return subprocess.CompletedProcess(command, 0, stdout="abc123\\n", stderr="")
        if command[:2] == ["git", "status"]:
            return subprocess.CompletedProcess(command, 0, stdout="?? private-not-ignored.txt\\n", stderr="")
        raise AssertionError(f"El actualizador no debería ejecutar: {command}")

    monkeypatch.setattr(updater, "run", fake_run)
    assert updater.main() == 2
    assert len(calls) == 3


def test_updater_rollback_removes_only_new_untracked_code_and_restores_local_config(tmp_path, monkeypatch):
    monkeypatch.setattr(updater, "ROOT", tmp_path)
    config = tmp_path / "config"
    config.mkdir()
    settings = config / "settings.json"
    settings.write_text("LOCAL CONFIG", encoding="utf-8")
    (tmp_path / ".env").write_text("TOKEN=private", encoding="utf-8")
    new_file = tmp_path / "introduced_by_update.py"

    def fake_subprocess_run(args, cwd=None, check=False, text=False, capture_output=False, **kwargs):
        command = list(args)
        stdout = ""
        stderr = ""
        code = 0

        if command[:3] == ["git", "branch", "--show-current"]:
            stdout = "main\n"
        elif command[:3] == ["git", "rev-parse", "HEAD"]:
            stdout = "old-commit\n"
        elif command[:2] == ["git", "status"]:
            stdout = " M config/settings.json\n"
        elif command[:2] == ["git", "restore"]:
            settings.write_text("TRACKED CONFIG", encoding="utf-8")
        elif command[:2] == ["git", "fetch"]:
            pass
        elif command[:3] == ["git", "checkout", "main"]:
            settings.write_text("UPDATED CONFIG", encoding="utf-8")
            new_file.write_text("new code", encoding="utf-8")
        elif command[:3] == ["git", "checkout", "-f"]:
            pass
        elif command[:3] == ["git", "reset", "--hard"]:
            pass
        elif command[:3] == ["git", "clean", "-fd"]:
            new_file.unlink(missing_ok=True)
        elif command[:3] == [sys.executable, "-m", "pip"]:
            if "freeze" in command:
                stdout = "yt-dlp==2026.1.1\n"
        elif command[:3] == [sys.executable, "-m", "compileall"]:
            pass
        elif command[:3] == [sys.executable, "-m", "pytest"]:
            code = 1
        else:
            raise AssertionError(f"Comando inesperado del actualizador: {command}")

        result = subprocess.CompletedProcess(command, code, stdout=stdout, stderr=stderr)
        if check and code:
            raise subprocess.CalledProcessError(code, command, output=stdout, stderr=stderr)
        return result

    monkeypatch.setattr(updater.subprocess, "run", fake_subprocess_run)
    result = updater.main()

    assert result == 1
    assert settings.read_text(encoding="utf-8") == "LOCAL CONFIG"
    assert (tmp_path / ".env").read_text(encoding="utf-8") == "TOKEN=private"
    assert not new_file.exists()
