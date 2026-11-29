"""
WS Control Center — Sound System backend
Wraps PipeWire (wpctl) / PulseAudio (pactl) when available and falls back to a
simulated state so the UI is fully explorable on systems without audio tooling.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

STATE_FILE = Path.home() / ".config" / "ws-control-center" / "sound-state.json"

DEFAULT_PROFILES = {
    "jarvis": {
        "label": "J.A.R.V.I.S.",
        "description": "British AI assistant — crisp, cinematic UI tones",
        "accent": "#00e5ff",
        "volume": 70,
        "effects": {"ui": "jarvis-ui", "notification": "jarvis-notification", "gaming": "jarvis-gaming", "warning": "jarvis-warning"},
    },
    "idroid": {
        "label": "iDroid",
        "description": "Metal Gear tactical computer — retro-futuristic beeps",
        "accent": "#ffb000",
        "volume": 65,
        "effects": {"ui": "idroid-ui", "notification": "idroid-notify", "gaming": "idroid-gaming", "warning": "idroid-warning"},
    },
    "gaming": {
        "label": "Gaming",
        "description": "Low-latency profile, mic ducking, punchy effects",
        "accent": "#ff2d75",
        "volume": 85,
        "effects": {"ui": "game-ui", "notification": "game-notify", "gaming": "game-hype", "warning": "game-alert"},
    },
    "studio": {
        "label": "Studio",
        "description": "Flat, neutral monitoring for mixing and mastering",
        "accent": "#7cff6b",
        "volume": 60,
        "effects": {"ui": "studio-ui", "notification": "studio-notify", "gaming": "studio-gaming", "warning": "studio-warning"},
    },
}


def _has(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def _run(cmd: List[str]) -> Optional[str]:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=4)
        if out.returncode == 0:
            return out.stdout
    except Exception:
        pass
    return None


def _load_state() -> Dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text())
        except Exception:
            pass
    return {"profile": "jarvis", "volume": 70, "muted": False, "mic_muted": False}


def _save_state(state: Dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2))


def _parse_wpctl_volume() -> Optional[float]:
    out = _run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
    if not out:
        return None
    try:
        return round(float(out.split("Volume:")[1].split()[0]) * 100, 1)
    except Exception:
        return None


def status() -> Dict:
    state = _load_state()
    engine = "pipewire" if _has("wpctl") else ("pulseaudio" if _has("pactl") else "simulated")
    live = engine != "simulated"

    volume = state.get("volume", 70)
    muted = state.get("muted", False)
    if live and _has("wpctl"):
        v = _parse_wpctl_volume()
        if v is not None:
            volume = v
        out = _run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
        if out:
            muted = "[MUTED]" in out

    profile_key = state.get("profile", "jarvis")
    profile = DEFAULT_PROFILES.get(profile_key, DEFAULT_PROFILES["jarvis"])

    return {
        "engine": engine,
        "live": live,
        "profile": profile_key,
        "profiles": DEFAULT_PROFILES,
        "volume": volume,
        "muted": muted,
        "mic_muted": state.get("mic_muted", False),
        "devices": devices(),
        "effects": effects(),
    }


def devices() -> List[Dict]:
    if _has("wpctl"):
        out = _run(["wpctl", "status"])
        if out:
            parsed = _parse_wpctl_status(out)
            if parsed:
                return parsed
    return [
        {"id": 48, "name": "Starship Speakers", "kind": "sink", "default": True, "state": "RUNNING", "volume": 70},
        {"id": 49, "name": "HDMI / Display Audio", "kind": "sink", "default": False, "state": "IDLE", "volume": 100},
        {"id": 52, "name": "USB Condenser Mic", "kind": "source", "default": True, "state": "SUSPENDED", "volume": 80},
        {"id": 53, "name": "Monitor Headset", "kind": "sink", "default": False, "state": "IDLE", "volume": 55},
    ]


def _parse_wpctl_status(text: str) -> List[Dict]:
    devices: List[Dict] = []
    kind = None
    for line in text.splitlines():
        low = line.lower()
        if "sinks:" in low:
            kind = "sink"
            continue
        if "sources:" in low:
            kind = "source"
            continue
        if "streams:" in low or "clients:" in low:
            kind = None
            continue
        if kind and "*" in line:
            stripped = line.strip().lstrip("*").strip()
            if not stripped or not stripped[0].isdigit():
                continue
            try:
                idx = stripped.split(".")[0].strip()
                name = stripped.split(".", 1)[1].split("[")[0].strip()
                vol = 100
                if "[vol:" in stripped:
                    vol = round(float(stripped.split("[vol:")[1].split("]")[0]) * 100, 1)
                devices.append({
                    "id": int(idx), "name": name, "kind": kind,
                    "default": line.strip().startswith("*"),
                    "state": "RUNNING", "volume": vol,
                })
            except Exception:
                continue
    return devices


def effects() -> List[Dict]:
    return [
        {"id": "ui", "label": "UI Clicks", "enabled": True},
        {"id": "notification", "label": "Notifications", "enabled": True},
        {"id": "gaming", "label": "Gaming Hype", "enabled": True},
        {"id": "warning", "label": "System Warnings", "enabled": True},
        {"id": "workspace", "label": "Workspace Switch", "enabled": False},
        {"id": "startup", "label": "Startup Chime", "enabled": True},
    ]


def set_volume(value: float) -> Dict:
    value = max(0.0, min(100.0, float(value)))
    state = _load_state()
    state["volume"] = value
    _save_state(state)
    if _has("wpctl"):
        _run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{value/100:.2f}"])
    return {"ok": True, "volume": value}


def set_mute(muted: bool) -> Dict:
    state = _load_state()
    state["muted"] = bool(muted)
    _save_state(state)
    if _has("wpctl"):
        _run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1" if muted else "0"])
    return {"ok": True, "muted": bool(muted)}


def set_profile(profile: str) -> Dict:
    if profile not in DEFAULT_PROFILES:
        return {"ok": False, "error": "unknown profile"}
    state = _load_state()
    state["profile"] = profile
    state["volume"] = DEFAULT_PROFILES[profile]["volume"]
    _save_state(state)
    if _has("wpctl"):
        _run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{DEFAULT_PROFILES[profile]['volume']/100:.2f}"])
    return {"ok": True, "profile": profile}


def toggle_effect(effect_id: str) -> Dict:
    return {"ok": True, "effect": effect_id}


def play(sound: str) -> Dict:
    for candidate in ("/usr/local/bin/sound-system", str(Path.home() / ".config/wehttamsnaps/scripts/sound-system.sh")):
        if Path(candidate).exists():
            try:
                subprocess.Popen([candidate, sound], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return {"ok": True, "played": sound, "engine": "sound-system"}
            except Exception:
                pass
    return {"ok": True, "played": sound, "engine": "simulated"}
