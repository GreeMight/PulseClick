"""Small, credential-free GitHub Releases client used by the desktop UI."""
from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from . import __version__


REPOSITORY = "GreeMight/PulseClick"
API_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
RELEASES_URL = f"https://github.com/{REPOSITORY}/releases"


@dataclass(frozen=True)
class ReleaseInfo:
    version: str
    tag: str
    url: str


def version_number(value: str) -> tuple[int, int, int, int]:
    """Parse stable release tags such as v2.5.0 without third-party packages."""
    match = re.fullmatch(r"\s*v?(\d+(?:\.\d+){0,3})(?:[-+][0-9A-Za-z.-]+)?\s*", str(value))
    if not match:
        return (0, 0, 0, 0)
    parts = [int(part) for part in match.group(1).split(".")]
    return tuple((parts + [0, 0, 0, 0])[:4])


def is_newer_version(candidate: str, current: str = __version__) -> bool:
    return version_number(candidate) > version_number(current)


def _validated_url(value: Any) -> str:
    url = str(value or "").strip()
    parsed = urlparse(url)
    expected_prefix = f"/{REPOSITORY}/releases/"
    if parsed.scheme != "https" or parsed.hostname != "github.com" or not parsed.path.startswith(expected_prefix):
        raise ValueError("Unexpected release URL")
    return url


def release_from_payload(payload: dict[str, Any]) -> ReleaseInfo:
    """Validate only the fields needed by the notification; ignore everything else."""
    if not isinstance(payload, dict):
        raise ValueError("Release response must be an object")
    if payload.get("draft") or payload.get("prerelease"):
        raise ValueError("Drafts and prereleases are not stable updates")
    tag = str(payload.get("tag_name") or "").strip()[:40]
    version = tag.lstrip("vV")
    if version_number(tag) == (0, 0, 0, 0):
        raise ValueError("Release has no numeric version")
    return ReleaseInfo(version=version, tag=tag, url=_validated_url(payload.get("html_url")))


def cached_release(version: str, tag: str, url: str) -> ReleaseInfo | None:
    try:
        return release_from_payload({"tag_name": tag or f"v{version}", "html_url": url})
    except (TypeError, ValueError):
        return None


def fetch_latest_release(timeout: float = 5.0) -> ReleaseInfo:
    request = Request(API_URL, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "PulseClick-Update-Checker",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    with urlopen(request, timeout=timeout) as response:
        if response.status != 200:
            raise ValueError(f"GitHub returned HTTP {response.status}")
        payload = json.loads(response.read(256 * 1024).decode("utf-8"))
    return release_from_payload(payload)
