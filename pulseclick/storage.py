"""Crash-safe JSON profile persistence with a last-known-good backup."""
from __future__ import annotations

import json
import os
from pathlib import Path
from uuid import uuid4

from .models import Action, BattleConfig, FishingTarget, Profile, Settings


def default_profile_path() -> Path:
    override = os.environ.get("PULSECLICK_PROFILE_PATH")
    if override:
        return Path(override)
    root = Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    return root / "PulseClick" / "profile.json"


def backup_profile_path(profile_path: Path) -> Path:
    return profile_path.with_suffix(".bak")


def _profile_from_data(data) -> Profile:
    if not isinstance(data, dict):
        raise ValueError("Profile root must be an object")
    raw_settings = data.get("settings", {})
    settings = Settings.from_dict(raw_settings if isinstance(raw_settings, dict) else {})
    raw_actions = data.get("actions", [])
    actions = [
        Action.from_dict(item, settings.reserved_key_codes)
        for item in raw_actions
        if isinstance(item, dict)
    ] if isinstance(raw_actions, list) else []
    raw_targets = data.get("fishing_targets", [])
    targets: list[FishingTarget] = []
    group_counts: dict[str, int] = {}
    if isinstance(raw_targets, list):
        for item in raw_targets:
            if not isinstance(item, dict):
                continue
            target = FishingTarget.from_dict(item)
            group_count = group_counts.get(target.group_id, 0)
            if target.group_id not in group_counts:
                if len(group_counts) >= 5:
                    continue
                group_counts[target.group_id] = 0
                group_count = 0
            if group_count >= 5:
                continue
            group_counts[target.group_id] = group_count + 1
            targets.append(target)
    raw_battle = data.get("battle_config", {})
    battle_config = BattleConfig.from_dict(raw_battle if isinstance(raw_battle, dict) else {})
    return Profile(
        actions=actions, settings=settings, fishing_targets=targets,
        battle_config=battle_config,
    )


def load_profile(path: Path | None = None) -> Profile:
    """Load the main profile, falling back to the last valid saved revision."""
    profile_path = path or default_profile_path()
    for candidate in (profile_path, backup_profile_path(profile_path)):
        try:
            data = json.loads(candidate.read_text(encoding="utf-8"))
            return _profile_from_data(data)
        except (OSError, ValueError, TypeError):
            continue
    return Profile()


def _atomic_write(path: Path, payload: bytes) -> None:
    """Replace a file atomically; unique names also make concurrent saves safe."""
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        with temporary.open("wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def save_profile(profile: Profile, path: Path | None = None) -> Path:
    profile_path = path or default_profile_path()
    profile_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(profile.to_dict(), ensure_ascii=False, indent=2).encode("utf-8")

    # Preserve only valid JSON as the recovery copy. A damaged current profile
    # must never overwrite a useful backup during the next autosave.
    try:
        previous = profile_path.read_bytes()
        previous_data = json.loads(previous.decode("utf-8"))
        _profile_from_data(previous_data)
    except (OSError, ValueError, TypeError, UnicodeError):
        pass
    else:
        try:
            _atomic_write(backup_profile_path(profile_path), previous)
        except OSError:
            # Backup failure must not prevent the primary atomic save from
            # reporting its own actionable error to the caller.
            pass

    _atomic_write(profile_path, payload)
    return profile_path
