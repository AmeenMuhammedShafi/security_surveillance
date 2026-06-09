"""
run.py — convenience launcher

Usage:
    python run.py backend       # start FastAPI backend
    python run.py cam1          # start cam1 authentication camera
    python run.py cam2          # start cam2 occupancy camera
    python run.py enroll        # run enrollment CLI
    python run.py frontend      # print frontend start instructions
"""

import sys
import os
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    cmd = sys.argv[1].lower()

    if cmd == "backend":
        os.chdir(ROOT)
        os.makedirs("data", exist_ok=True)
        subprocess.run([
            sys.executable, "-m", "uvicorn",
            "backend.main:app",
            "--reload",
            "--host", "0.0.0.0",
            "--port", "8000",
        ])

    elif cmd == "cam1":
        os.chdir(ROOT)
        subprocess.run([sys.executable, "-m", "cam1_client.main"])

    elif cmd == "cam2":
        os.chdir(ROOT)
        subprocess.run([sys.executable, "-m", "cam2_client.main"])

    elif cmd == "enroll":
        os.chdir(ROOT)
        subprocess.run([sys.executable, "-m", "cam1_client.enrollment_cli"])

    elif cmd == "frontend":
        print("\nTo start the frontend:")
        print("  cd frontend")
        print("  npm install")
        print("  npm run dev")
        print("\nOpens at http://localhost:5173\n")

    else:
        print(f"Unknown command: {cmd}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
