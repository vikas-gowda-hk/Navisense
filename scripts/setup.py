"""One-time setup on Windows, macOS or Linux.

    python scripts/setup.py               uses Docker for the database
    python scripts/setup.py --no-docker   you already have PostgreSQL with PostGIS; set DATABASE_URL in .env first
"""
import argparse
import os
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV = ROOT / "backend" / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*command: object, cwd: Path = ROOT) -> None:
    print("\n>", " ".join(map(str, command)))
    subprocess.run([str(c) for c in command], cwd=cwd, check=True)


def need(program: str, where: str) -> str:
    found = shutil.which(program)
    if not found:
        sys.exit(f"{program} was not found. Install it from {where}, open a new terminal and try again.")
    return found


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-docker", action="store_true")
    parser.add_argument("--skip-roads", action="store_true", help="do not download real road shapes")
    args = parser.parse_args()
    if sys.version_info < (3, 12):
        sys.exit("Python 3.12 or newer is needed.")
    npm = need("npm", "https://nodejs.org (version 22 LTS or newer)")

    env = ROOT / ".env"
    if not env.exists():
        text = (ROOT / ".env.example").read_text(encoding="utf-8")
        env.write_text(text.replace("SECRET_KEY=change-me", f"SECRET_KEY={secrets.token_hex(32)}"), encoding="utf-8")
        print("Created .env with a new secret key.")

    if not args.no_docker:
        docker = need("docker", "https://www.docker.com/products/docker-desktop")
        run(docker, "compose", "up", "-d", "db")

    if not PYTHON.exists():
        run(sys.executable, "-m", "venv", VENV)
    run(PYTHON, "-m", "pip", "install", "--quiet", "--upgrade", "pip")
    run(PYTHON, "-m", "pip", "install", "--quiet", "-r", ROOT / "backend" / "requirements.txt")

    print("\nWaiting for the database...")
    probe = "from app.core.db import engine; engine.connect().close()"
    for _ in range(45):
        if subprocess.run([str(PYTHON), "-c", probe], cwd=ROOT / "backend", capture_output=True).returncode == 0:
            break
        time.sleep(2)
    else:
        sys.exit("The database did not answer. Is Docker Desktop running? Try: docker compose logs db")

    run(PYTHON, "-m", "alembic", "upgrade", "head", cwd=ROOT / "backend")
    if not args.skip_roads:
        print("\nDownloading real road shapes (about two minutes, only once)...")
        subprocess.run([str(PYTHON), str(ROOT / "scripts" / "fetch_road_geometry.py")], cwd=ROOT)  # optional step: may fail
    run(PYTHON, "-m", "database.seed_db")
    run(npm, "install", "--no-fund", "--no-audit", cwd=ROOT / "frontend")
    print("\nReady. Start Navisense with:  python scripts/start.py")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(f"\nThis step failed: {' '.join(map(str, error.cmd))}\nSee docs/setup.md, section 'If something goes wrong'.")
