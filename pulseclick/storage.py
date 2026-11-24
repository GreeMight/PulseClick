"""Atomic JSON profile persistence."""
from __future__ import annotations

import json
import os
from pathlib import Path

from .models import Action, FishingTarget, Profile, Settings


def default_profile_path() -> Path:
    override = os.environ.get("PULSECLICK_PROFILE_PATH")
    if override:
        return Path(override)
    root = Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    return root / "PulseClick" / "profile.json"


def load_profile(path: Path | None = None) -> Profile:
    profile_path = path or default_profile_path()
    try:
        data = json.loads(profile_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return Profile()
        raw_settings = data.get("settings", {})
        settings = Settings.from_dict(raw_settings if isinstance(raw_settings, dict) else {})
        raw_actions = data.get("actions", [])
        actions = [
            Action.from_dict(item, settings.reserved_key_codes)
            for item in raw_actions
            if isinstance(item, dict)
        ] if isinstance(raw_actions, list) else []
        raw_targets = data.get("fishing_targets", [])
        targets = [
            FishingTarget.from_dict(item) for item in raw_targets if isinstance(item, dict)
        ][:5] if isinstance(raw_targets, list) else []
        return Profile(actions=actions, settings=settings, fishing_targets=targets)
    except (OSError, ValueError, TypeError):
        return Profile()


def save_profile(profile: Profile, path: Path | None = None) -> Path:
    profile_path = path or default_profile_path()
    profile_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = profile_path.with_suffix(".tmp")
    temporary.write_text(json.dumps(profile.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(profile_path)
    return profile_path
