from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRESERVED = ("config/settings.json", "config/channels.txt", ".env")
TRACKED_CONFIG = ("config/settings.json", "config/channels.txt")


def run(*args, check=True):
    return subprocess.run(args, cwd=ROOT, check=check, text=True, capture_output=True)


def restore_files(backup: Path):
    for relative in PRESERVED:
        source = backup / relative
        target = ROOT / relative
        if source.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        elif relative == ".env" and target.exists():
            target.unlink()


def main() -> int:
    python = sys.executable
    old_branch = run("git", "branch", "--show-current").stdout.strip()
    old_commit = run("git", "rev-parse", "HEAD").stdout.strip()

    dirty = run("git", "status", "--porcelain", "--untracked-files=all").stdout.splitlines()
    allowed = {f" M {path}" for path in TRACKED_CONFIG}
    unexpected = [line for line in dirty if line not in allowed]
    if unexpected:
        print("Actualización cancelada: hay cambios locales fuera de la configuración:")
        print("\n".join(unexpected))
        return 2

    with tempfile.TemporaryDirectory(prefix="socialvault-update-") as temp:
        backup = Path(temp)
        for relative in PRESERVED:
            source = ROOT / relative
            if source.exists():
                target = backup / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
        frozen = run(python, "-m", "pip", "freeze").stdout
        (backup / "requirements.freeze").write_text(frozen, encoding="utf-8")

        try:
            # Temporarily restore tracked config to HEAD so switching branches is safe.
            run("git", "restore", "--worktree", "--", *TRACKED_CONFIG, check=False)
            run("git", "fetch", "origin", "main")
            run("git", "checkout", "main")
            run("git", "reset", "--hard", "FETCH_HEAD")
            run(python, "-m", "pip", "install", "-r", "requirements.txt")
            run(python, "-m", "compileall", "-q", "main.py", "setup.py", "scripts", "src")
            restore_files(backup)
            tests = subprocess.run([python, "-m", "pytest", "-q"], cwd=ROOT)
            if tests.returncode:
                raise RuntimeError("La suite de pruebas no ha superado la actualización.")
            print("Actualización completada y pruebas superadas.")
            return 0
        except Exception as exc:
            print(f"Actualización fallida: {exc}")
            if old_branch:
                run("git", "checkout", "-f", old_branch, check=False)
            reset = run("git", "reset", "--hard", old_commit, check=False)
            # Files introduced by the failed update become untracked after reset.
            # The pre-update dirty-tree check guarantees there were no user
            # untracked files to preserve; ignored local data is not removed.
            clean = run("git", "clean", "-fd", check=False)
            restore_files(backup)
            rollback_requirements = backup / "requirements.freeze"
            rollback = subprocess.run(
                [python, "-m", "pip", "install", "-r", str(rollback_requirements)],
                cwd=ROOT, capture_output=True, text=True,
            )
            if rollback.returncode:
                print("ATENCIÓN: el código se restauró, pero no se pudieron reinstalar todas las dependencias anteriores.")
                print(rollback.stderr[-3000:])
                return 3
            if reset.returncode or clean.returncode:
                print("ATENCIÓN: no se pudo limpiar por completo el código de la actualización fallida.")
                print("Revisa el repositorio manualmente antes de volver a iniciar SocialVault.")
                return 4
            print("Se ha restaurado el commit, las dependencias y el árbol de trabajo anteriores.")
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
