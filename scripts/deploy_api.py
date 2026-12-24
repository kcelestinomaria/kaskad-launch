"""Puts the API on Neon Functions, beside its database. See docs/hosting.md.

    python scripts/deploy_api.py [--branch NAME] [any other `neon functions deploy` option]

Reads PROXY_SECRET from .env.hosting, making that file with a new secret the first time.
"""

import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOSTING = ROOT / ".env.hosting"
SKIP = shutil.ignore_patterns("tests", "alembic", "alembic.ini", "Dockerfile", "__pycache__", ".*", "*.egg-info")

neon = shutil.which("neon") or sys.exit("Install the Neon command line first: npm install -g neon")
extra = sys.argv[1:]
if not (ROOT / ".neon").exists():
    sys.exit("Run `neon link` first.")
if not HOSTING.exists():
    HOSTING.write_text(f"PROXY_SECRET={secrets.token_urlsafe(32)}\n", "utf-8")
found = re.search(r"^PROXY_SECRET=(\S+)$", HOSTING.read_text("utf-8"), re.M)
secret = found[1] if found else sys.exit(".env.hosting has no PROXY_SECRET.")

with tempfile.TemporaryDirectory() as tmp:
    # The API and the two small data files it reads. The large snapshot only fills an empty database, so it stays behind.
    src = Path(tmp) / "api"
    shutil.copytree(ROOT / "apps/api", src, ignore=SKIP)
    shutil.copytree(ROOT / "data", src / "data", ignore=shutil.ignore_patterns("snapshot.jsonl.gz"))
    settings = {"KASKAD_TRUST_PROXY": "true", "KASKAD_NEON_TRIGGERS": "true", "KASKAD_CORS_ORIGINS": "https://kaskad.cc"}
    command = [neon, "functions", "deploy", "api", "--runtime", "python314", "--src", str(src), "--entrypoint", "app.main:app",
               "--env", f"KASKAD_PROXY_SECRET={secret}"]
    for key, value in settings.items():
        command += ["--config-var", f"{key}={value}"]
    # From the repository root, where .neon says which project and branch this is. The output is kept free of the secret.
    done = subprocess.run([*command, *extra, "-o", "json"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")

print((done.stderr + done.stdout).replace(secret, "[secret]"))
sys.exit(done.returncode)
