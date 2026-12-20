"""Prepare a local database without overwriting existing credentials or data."""

import argparse
import secrets
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-only", action="store_true", help="Prepare .env without starting Docker.")
    args = parser.parse_args()

    env = ROOT / ".env"
    if not env.exists():
        template = (ROOT / ".env.example").read_text(encoding="utf-8")
        with env.open("x", encoding="utf-8") as stream:
            stream.write(template.replace("POSTGRES_PASSWORD=", "POSTGRES_PASSWORD=" + secrets.token_hex(24)))
        print("Created local database settings in .env.")
    else:
        print("Keeping the existing .env.")

    if args.env_only:
        return

    subprocess.run(["docker", "compose", "up", "-d", "--wait", "db"], cwd=ROOT, check=True)
    from .database import initialize

    initialize()
    print("StudySeat database ready. Existing bookings preserved.")


if __name__ == "__main__":
    main()
