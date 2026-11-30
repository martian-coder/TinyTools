"""Settings live in SayTab/.env (KEY=VALUE lines). Run this file to create it."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parent / ".env"


def load_env() -> None:
    """Load .env into os.environ (real env vars win). Creates it with a fresh secret on first run."""
    if not ENV_FILE.exists():
        ENV_FILE.write_text(
            "# SayTab settings\n"
            "ANTHROPIC_API_KEY=\n"
            "# Or use Google Gemini instead (AI Studio key, AQ.... or AIza...):\n"
            "GEMINI_API_KEY=\n"
            "GEMINI_MODEL=gemini-flash-latest\n"
            "# Skill ID from the Alexa developer console (amzn1.ask.skill....). Strongly recommended.\n"
            "ALEXA_SKILL_ID=\n"
            f"ENDPOINT_SECRET={secrets.token_urlsafe(18)}\n"
            "CLAUDE_MODEL=claude-opus-5-5\n"
            "PORT=5005\n"
            "# Optional: where cloudflared.exe is downloaded and where the Chrome profile lives\n"
            "# (defaults are under %LOCALAPPDATA%). Point them at another drive if C: is full.\n"
            "CLOUDFLARED_DIR=\n"
            "CHROME_PROFILE_DIR=\n",
            encoding="utf-8",
        )
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            if value.strip() and not os.environ.get(key.strip()):
                os.environ[key.strip()] = value.strip()


def set_value(key: str, value: str) -> None:
    load_env()
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if line.split("=", 1)[0].strip() == key:
            lines[i] = f"{key}={value}"
            break
    else:
        lines.append(f"{key}={value}")
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    import sys

    if len(sys.argv) == 4 and sys.argv[1] == "set":
        set_value(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 3 and sys.argv[1] == "set":  # value on stdin (keeps secrets off the command line)
        set_value(sys.argv[2], sys.stdin.readline().strip())
    else:
        load_env()
        key = sys.argv[1] if len(sys.argv) > 1 else "ENDPOINT_SECRET"
        print(os.environ.get(key, ""))
