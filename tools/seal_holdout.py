"""One-time registration, before scoring. Never replaces an existing lock."""
import sys
from datetime import datetime, timezone
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from blindspot.protocol import BASE, LOCKS, digest, inventory

if __name__ == "__main__":
    lock, seal = LOCKS / "holdout.json", BASE / "seal.py"
    if lock.exists() or seal.exists():
        raise SystemExit("Release is already sealed. Cannot replace its membership or gold.")
    from blindspot.workflows import records
    document = {"inventory": inventory(records()), "sealed": datetime.now(timezone.utc).isoformat()}
    body = (json.dumps(document, indent=2, sort_keys=True) + "\n").encode()
    with lock.open("xb") as file:
        file.write(body)
    with seal.open("xb") as file:
        file.write(f'HOLDOUT_SHA = "{digest(body)}"\n'.encode())
    print("Locked 44 decisions before scoring", digest(body))
