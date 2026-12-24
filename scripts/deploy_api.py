"""Puts the API on Neon Functions, beside its database. See docs/hosting.md.

    python scripts/deploy_api.py [--branch NAME] [any other `neon functions deploy` option]

Reads PROXY_SECRET from .env.hosting, making that file with a new secret the first time. RESEND_API_KEY and WAITLIST_TO in
the same file say how waitlist entries are emailed and to whom.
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
hosting = dict(re.findall(r"^(\w+)=(\S+)$", HOSTING.read_text("utf-8"), re.M))
if "PROXY_SECRET" not in hosting:
    sys.exit(".env.hosting has no PROXY_SECRET.")
private = {f"KASKAD_{k}": hosting[k] for k in ("PROXY_SECRET", "RESEND_API_KEY", "WAITLIST_TO") if k in hosting}

with tempfile.TemporaryDirectory() as tmp:
    # The API and the two small data files it reads. The large snapshot only fills an empty database, so it stays behind.
    src = Path(tmp) / "api"
    shutil.copytree(ROOT / "apps/api", src, ignore=SKIP)
    shutil.copytree(ROOT / "data", src / "data", ignore=shutil.ignore_patterns("snapshot.jsonl.gz"))
    settings = {"KASKAD_TRUST_PROXY": "true", "KASKAD_NEON_TRIGGERS": "true", "KASKAD_CORS_ORIGINS": "https://kaskad.cc"}
    command = [neon, "functions", "deploy", "api", "--runtime", "python314", "--src", str(src), "--entrypoint", "app.main:app"]
    for key, value in private.items():
        command += ["--env", f"{key}={value}"]
    for key, value in settings.items():
        command += ["--config-var", f"{key}={value}"]
    # From the repository root, where .neon says which project and branch this is. The output is kept free of the secrets.
    done = subprocess.run([*command, *extra, "-o", "json"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")

said = done.stderr + done.stdout
for value in private.values():
    said = said.replace(value, "[secret]")
print(said)
sys.exit(done.returncode)
