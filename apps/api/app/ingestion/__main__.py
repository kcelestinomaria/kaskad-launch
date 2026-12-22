"""python -m app.ingestion [bootstrap | run [--force] [source ...] | reparse source ... | snapshot | due]

--force re-reads records whose source text has not changed, for use after an adapter changes."""

import logging
import sys

from app.core.db import SessionLocal

from . import snapshot
from .runner import due, reparse, run_all

logging.basicConfig(level=logging.INFO, format="%(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
command, *args = sys.argv[1:] or ["due"]
force = "--force" in args
args = [a for a in args if a != "--force"]
with SessionLocal() as db:
    if command == "bootstrap":
        snapshot.load_if_empty(db)
    elif command == "snapshot":
        snapshot.dump(db)
    elif command == "reparse":
        for id_ in args:
            print(id_, "read %d records, %d failed" % reparse(db, id_))
    else:
        runs = run_all(db, args if command == "run" and args else None if command == "run" else due(db), force)
        sys.exit(any(r.status == "failed" for r in runs))
