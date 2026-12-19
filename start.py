"""Az Okoshűtő indítószkriptje: backend, frontend és egy karbantartási állapotellenőrzés.

Használat a projekt gyökeréből, aktív virtuális környezettel:
    python start.py             backend + frontend + egyszeri karbantartási ellenőrzés
    python start.py --no-check  karbantartási ellenőrzés nélkül

Leállítás: Ctrl+C (mindkét folyamatot leállítja).
A szkript csak olvasó ellenőrzést futtat: adatbázis-cserét vagy -törlést soha nem indít.
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = [sys.executable, "-m", "uvicorn", "backend.main:app", "--port", "8000"]
FRONTEND = [sys.executable, "-m", "streamlit", "run", "frontend/app.py"]
CHECK = [sys.executable, "-m", "maintenance.controller", "check"]


def stop_all(processes: list[subprocess.Popen]) -> None:
    """Leállítja a még futó folyamatokat; ha 10 mp alatt nem állnak le, kilövi őket."""
    for process in processes:
        if process.poll() is None:
            process.terminate()
    for process in processes:
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()


def main() -> int:
    parser = argparse.ArgumentParser(description="Az Okoshűtő indítása")
    parser.add_argument("--no-check", action="store_true", help="karbantartási ellenőrzés nélkül")
    args = parser.parse_args()

    processes: list[subprocess.Popen] = []
    try:
        print("Backend indítása: http://127.0.0.1:8000/docs")
        processes.append(subprocess.Popen(BACKEND, cwd=ROOT))
        time.sleep(3)  # a backend induljon el, mielőtt a felület hívni kezdi

        print("Frontend indítása: http://localhost:8501")
        processes.append(subprocess.Popen(FRONTEND, cwd=ROOT))

        if not args.no_check:
            print("Karbantartási állapotellenőrzés (csak olvas, cserét nem indít)...")
            subprocess.run(CHECK, cwd=ROOT, check=False)

        print("Az alkalmazás fut. Leállítás: Ctrl+C")
        while all(process.poll() is None for process in processes):
            time.sleep(1)
        print("Az egyik folyamat leállt; a többit is leállítom.")
    except KeyboardInterrupt:
        print("\nLeállítás...")
    finally:
        stop_all(processes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
