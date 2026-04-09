#!/usr/bin/env python3
"""Universal runner — ensures all skill scripts execute inside .venv."""

import os
import platform
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
VENV_DIR = SKILL_DIR / ".venv"
REQUIREMENTS = SKILL_DIR / "requirements.txt"

KNOWN_SCRIPTS = [
    "ask_question.py",
    "notebook_manager.py",
    "auth_manager.py",
]


def get_venv_python() -> Path:
    if platform.system() == "Windows":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def ensure_venv() -> None:
    venv_python = get_venv_python()
    if venv_python.exists():
        return

    print("Creating virtual environment …")
    subprocess.check_call([sys.executable, "-m", "venv", str(VENV_DIR)])

    print("Installing dependencies …")
    subprocess.check_call(
        [str(venv_python), "-m", "pip", "install", "-q", "-r", str(REQUIREMENTS)]
    )

    print("Installing Chrome for Patchright …")
    subprocess.check_call([str(venv_python), "-m", "patchright", "install", "chrome"])

    print("Setup complete.")


def main() -> None:
    if len(sys.argv) < 2:
        print(f"Usage: python run.py <script> [args …]")
        print(f"Scripts: {', '.join(KNOWN_SCRIPTS)}")
        sys.exit(1)

    script_name = sys.argv[1]
    # Normalise: accept "script.py" or "scripts/script.py"
    if "/" in script_name:
        script_name = os.path.basename(script_name)

    script_path = SKILL_DIR / "scripts" / script_name
    if not script_path.exists():
        print(f"Error: script not found: {script_path}")
        sys.exit(1)

    ensure_venv()

    venv_python = get_venv_python()
    result = subprocess.run(
        [str(venv_python), str(script_path)] + sys.argv[2:],
        cwd=str(SKILL_DIR),
    )
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
