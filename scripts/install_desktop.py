"""Back up the desktop build and atomically install the verified dist build."""
from __future__ import annotations

from datetime import datetime
import hashlib
import os
from pathlib import Path
import shutil
from uuid import uuid4


ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "dist" / "PulseClick.exe"
TARGET = Path.home() / "Desktop" / "PulseClick.exe"
BACKUPS = ROOT / "backups"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if not SOURCE.is_file():
    raise SystemExit(f"Verified build is missing: {SOURCE}")
if not TARGET.is_file():
    raise SystemExit(f"Desktop build is missing: {TARGET}")

BACKUPS.mkdir(exist_ok=True)
old_hash = sha256(TARGET)
backup = BACKUPS / f"PulseClick-backup-{datetime.now():%Y%m%d-%H%M%S}.exe"
shutil.copy2(TARGET, backup)
if sha256(backup) != old_hash:
    raise SystemExit("Backup hash does not match the previous desktop build")

source_hash = sha256(SOURCE)
temporary = TARGET.with_name(f".{TARGET.name}.{uuid4().hex}.tmp")
try:
    shutil.copy2(SOURCE, temporary)
    if sha256(temporary) != source_hash:
        raise SystemExit("Staged desktop copy failed hash verification")
    os.replace(temporary, TARGET)
finally:
    temporary.unlink(missing_ok=True)

installed_hash = sha256(TARGET)
if installed_hash != source_hash:
    raise SystemExit("Installed desktop build failed final hash verification")

print(f"Backup: {backup}")
print(f"Installed: {TARGET}")
print(f"Size: {TARGET.stat().st_size} bytes")
print(f"SHA-256: {installed_hash}")
