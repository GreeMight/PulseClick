"""Atomically replace the user-approved desktop PulseClick executable."""
from hashlib import sha256
import os
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent.parent
source = ROOT / "dist" / "PulseClick.exe"
target = Path.home() / "Desktop" / "PulseClick.exe"
temporary = target.with_name(target.name + ".new")


def digest(path: Path) -> str:
    hasher = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


try:
    shutil.copyfile(source, temporary)
    source_hash = digest(source)
    if digest(temporary) != source_hash:
        raise RuntimeError("Copied EXE hash does not match the build.")
    os.replace(temporary, target)
    if digest(target) != source_hash:
        raise RuntimeError("Desktop EXE hash does not match the build.")
    print(f"Desktop: {target}")
    print(f"Size: {target.stat().st_size}")
    print(f"SHA-256: {source_hash}")
finally:
    temporary.unlink(missing_ok=True)
