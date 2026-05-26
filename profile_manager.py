from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path


APP_DIR = Path(__file__).resolve().parent
PROFILE_FILE = APP_DIR / "profiles.json"
EXAMPLE_PROFILE_FILE = APP_DIR / "profiles.example.json"


DEFAULT_PROFILE = {
    "name": "",
    "host": "",
    "username": "",
    "sshPort": 22,
    "defaultLocalFolder": "",
    "defaultRemoteFolder": "",
    "tunnels": [],
}


DEFAULT_TUNNEL = {
    "label": "",
    "localPort": 8080,
    "remoteHost": "127.0.0.1",
    "remotePort": 3000,
    "browserUrl": "",
}


class ProfileLoadResult:
    def __init__(self, profiles: list[dict], warning: str | None = None) -> None:
        self.profiles = profiles
        self.warning = warning


def ensure_profiles_file() -> None:
    if PROFILE_FILE.exists():
        return
    if EXAMPLE_PROFILE_FILE.exists():
        shutil.copyfile(EXAMPLE_PROFILE_FILE, PROFILE_FILE)
        return
    PROFILE_FILE.write_text("[]\n", encoding="utf-8")


def load_profiles() -> ProfileLoadResult:
    ensure_profiles_file()
    try:
        raw = PROFILE_FILE.read_text(encoding="utf-8").strip()
        if not raw:
            return ProfileLoadResult([])
        data = json.loads(raw)
        if not isinstance(data, list):
            raise ValueError("profiles.json must contain a JSON list.")
        return ProfileLoadResult([normalize_profile(item) for item in data if isinstance(item, dict)])
    except Exception as exc:
        backup_path = backup_malformed_profiles()
        PROFILE_FILE.write_text("[]\n", encoding="utf-8")
        return ProfileLoadResult(
            [],
            f"profiles.json was malformed and has been reset. Backup saved to {backup_path}. Error: {exc}",
        )


def save_profiles(profiles: list[dict]) -> None:
    normalized = [normalize_profile(profile) for profile in profiles]
    PROFILE_FILE.write_text(json.dumps(normalized, indent=2) + "\n", encoding="utf-8")


def backup_malformed_profiles() -> Path:
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = PROFILE_FILE.with_name(f"profiles.backup-{timestamp}.json")
    if PROFILE_FILE.exists():
        shutil.copyfile(PROFILE_FILE, backup_path)
    return backup_path


def normalize_profile(profile: dict) -> dict:
    normalized = DEFAULT_PROFILE | profile
    normalized["sshPort"] = int_or_default(normalized.get("sshPort"), 22)
    tunnels = normalized.get("tunnels", [])
    if not isinstance(tunnels, list):
        tunnels = []
    normalized["tunnels"] = [normalize_tunnel(tunnel) for tunnel in tunnels if isinstance(tunnel, dict)]
    return normalized


def normalize_tunnel(tunnel: dict) -> dict:
    normalized = DEFAULT_TUNNEL | tunnel
    normalized["localPort"] = int_or_default(normalized.get("localPort"), 8080)
    normalized["remotePort"] = int_or_default(normalized.get("remotePort"), 3000)
    return normalized


def int_or_default(value: object, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def validate_profile(profile: dict) -> list[str]:
    errors = []
    if not str(profile.get("name", "")).strip():
        errors.append("Profile name cannot be blank.")
    if not str(profile.get("host", "")).strip():
        errors.append("Host cannot be blank.")
    if not str(profile.get("username", "")).strip():
        errors.append("Username cannot be blank.")
    if not is_int(profile.get("sshPort")):
        errors.append("SSH port must be a number.")
    for index, tunnel in enumerate(profile.get("tunnels", []), start=1):
        prefix = f"Tunnel {index}: "
        if not str(tunnel.get("remoteHost", "")).strip():
            errors.append(prefix + "remote host cannot be blank.")
        if not is_int(tunnel.get("localPort")):
            errors.append(prefix + "local port must be a number.")
        if not is_int(tunnel.get("remotePort")):
            errors.append(prefix + "remote port must be a number.")
    return errors


def is_int(value: object) -> bool:
    try:
        int(value)
        return True
    except (TypeError, ValueError):
        return False
