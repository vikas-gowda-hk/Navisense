"""Starts the backend and the frontend together. Press Ctrl+C to stop both."""
import os
import shutil
import signal
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / "backend" / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

if not PYTHON.exists():
    sys.exit("Run this first:  python scripts/setup.py")
# npm starts child processes. A group of its own lets us stop all of them together.
group = {} if os.name == "nt" else {"start_new_session": True}
backend = subprocess.Popen([str(PYTHON), "-m", "uvicorn", "app.main:app", "--port", "8000"], cwd=ROOT / "backend", **group)
frontend = subprocess.Popen([shutil.which("npm") or "npm", "run", "dev"], cwd=ROOT / "frontend", **group)
time.sleep(4)
print("\nOpen  http://localhost:5173        API docs: http://localhost:8000/docs\n")
try:
    while backend.poll() is None and frontend.poll() is None:
        time.sleep(1)
    print("One part stopped. Read the message above.")
except KeyboardInterrupt:
    pass
finally:
    for process in (frontend, backend):
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
        else:
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGTERM)
