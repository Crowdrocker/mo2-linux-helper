"""
WS Control Center — FastAPI backend
Serves the single-page control center and a JSON API for every module.
Run:  uvicorn server:app --host 0.0.0.0 --port 8787
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend import system_monitor, sound, games, modmanager, modules

BASE = Path(__file__).parent
STATIC = BASE / "static"

app = FastAPI(title="WS Control Center", version="2.0.0")
system_monitor.monitor.start()

# ── CORS ─────────────────────────────────────────────────────────────────────
# The desktop (Tauri) build serves the UI from the app's own asset protocol
# (tauri://localhost / http://tauri.localhost) and talks to this server over
# HTTP, so those origins must be allowed. Everything else is rejected — the
# server is a localhost-only control surface and must not be reachable from a
# random page in your browser.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^(tauri://localhost|https?://tauri\.localhost|https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?)$",
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


# ── Request models ──────────────────────────────────────────────────────────
class VolumeReq(BaseModel):
    value: float

class MuteReq(BaseModel):
    muted: bool

class ProfileReq(BaseModel):
    profile: str

class PlayReq(BaseModel):
    sound: str

class EffectReq(BaseModel):
    effect: str

class LaunchReq(BaseModel):
    id: str
    command: Optional[str] = None

class ModIdReq(BaseModel):
    id: int

class ReorderReq(BaseModel):
    id: int
    direction: str

class DeployMethodReq(BaseModel):
    method: str

class GameReq(BaseModel):
    name: str

class ObsReq(BaseModel):
    action: str
    value: Optional[str] = None

class OllamaReq(BaseModel):
    model: str
    message: str

class ActionReq(BaseModel):
    action: str
    value: Optional[str] = None
    repo: Optional[str] = None


# ── System ──────────────────────────────────────────────────────────────────
@app.get("/api/system")
def api_system():
    return system_monitor.monitor.snapshot()


@app.get("/api/system/processes")
def api_processes():
    return {"processes": system_monitor.monitor.processes()}


# ── Sound ───────────────────────────────────────────────────────────────────
@app.get("/api/sound")
def api_sound():
    return sound.status()


@app.post("/api/sound/volume")
def api_sound_volume(req: VolumeReq):
    return sound.set_volume(req.value)


@app.post("/api/sound/mute")
def api_sound_mute(req: MuteReq):
    return sound.set_mute(req.muted)


@app.post("/api/sound/profile")
def api_sound_profile(req: ProfileReq):
    return sound.set_profile(req.profile)


@app.post("/api/sound/effect")
def api_sound_effect(req: EffectReq):
    return sound.toggle_effect(req.effect)


@app.post("/api/sound/play")
def api_sound_play(req: PlayReq):
    return sound.play(req.sound)


# ── Games ───────────────────────────────────────────────────────────────────
@app.get("/api/games")
def api_games():
    return games.catalog()


@app.post("/api/games/launch")
def api_games_launch(req: LaunchReq):
    return games.launch(req.id, req.command)


# ── Mod manager ─────────────────────────────────────────────────────────────
@app.get("/api/mods")
def api_mods():
    return modmanager.get_state()


@app.post("/api/mods/toggle")
def api_mods_toggle(req: ModIdReq):
    return modmanager.toggle_mod(req.id)


@app.post("/api/mods/reorder")
def api_mods_reorder(req: ReorderReq):
    return modmanager.reorder(req.id, req.direction)


@app.post("/api/mods/deploy-method")
def api_mods_deploy_method(req: DeployMethodReq):
    return modmanager.set_deploy(req.method)


@app.post("/api/mods/deploy")
def api_mods_deploy():
    return modmanager.deploy_now()


@app.post("/api/mods/restore")
def api_mods_restore():
    return modmanager.restore()


@app.post("/api/mods/game")
def api_mods_game(req: GameReq):
    return modmanager.set_game(req.name)


# ── Developer & System modules ──────────────────────────────────────────────
@app.get("/api/modules")
def api_modules():
    return modules.all_status()


@app.get("/api/obs")
def api_obs():
    return modules.obs_status()


@app.post("/api/obs/action")
def api_obs_action(req: ObsReq):
    return modules.obs_action(req.action, req.value)


@app.get("/api/ollama")
def api_ollama():
    return modules.ollama_status()


@app.post("/api/ollama/chat")
def api_ollama_chat(req: OllamaReq):
    return modules.ollama_chat(req.model, req.message)


@app.get("/api/voice")
def api_voice():
    return modules.voice_status()


@app.post("/api/voice/action")
def api_voice_action(req: ActionReq):
    return modules.voice_action(req.action)


@app.get("/api/github")
def api_github():
    return modules.github_status()


@app.post("/api/github/action")
def api_github_action(req: ActionReq):
    return modules.github_action(req.action, req.repo)


@app.get("/api/systemmanager")
def api_systemmanager():
    return modules.system_manager()


@app.post("/api/systemmanager/action")
def api_systemmanager_action(req: ActionReq):
    return modules.system_action(req.action, req.value)


@app.get("/api/niri")
def api_niri():
    return modules.niri_status()


@app.post("/api/niri/action")
def api_niri_action(req: ActionReq):
    return modules.niri_action(req.action, req.value)


# ── App Center ──────────────────────────────────────────────────────────────
_APPS = [
    {"name": "Firefox", "category": "Internet", "icon": "🌐", "cmd": "firefox", "favorite": True},
    {"name": "Steam", "category": "Gaming", "icon": "🎮", "cmd": "steam", "favorite": True},
    {"name": "Discord", "category": "Internet", "icon": "💬", "cmd": "discord", "favorite": True},
    {"name": "Spotify", "category": "Media", "icon": "🎵", "cmd": "spotify", "favorite": True},
    {"name": "OBS Studio", "category": "Media", "icon": "🎥", "cmd": "obs", "favorite": True},
    {"name": "VS Code", "category": "Development", "icon": "📝", "cmd": "code", "favorite": False},
    {"name": "Terminal", "category": "System", "icon": "🖥️", "cmd": "foot", "favorite": True},
    {"name": "Files", "category": "System", "icon": "📁", "cmd": "nautilus", "favorite": False},
    {"name": "GIMP", "category": "Graphics", "icon": "🎨", "cmd": "gimp", "favorite": False},
    {"name": "Darktable", "category": "Graphics", "icon": "📷", "cmd": "darktable", "favorite": True},
    {"name": "Lutris", "category": "Gaming", "icon": "🕹️", "cmd": "lutris", "favorite": False},
    {"name": "Heroic", "category": "Gaming", "icon": "🦸", "cmd": "heroic", "favorite": False},
    {"name": "Mod Organizer 2", "category": "Gaming", "icon": "🧩", "cmd": "mo2", "favorite": True},
    {"name": "Ollama", "category": "Development", "icon": "🤖", "cmd": "ollama", "favorite": False},
    {"name": "Kdenlive", "category": "Media", "icon": "🎬", "cmd": "kdenlive", "favorite": False},
    {"name": "Blender", "category": "Graphics", "icon": "🧊", "cmd": "blender", "favorite": False},
    {"name": "Thunar", "category": "System", "icon": "🗂️", "cmd": "thunar", "favorite": False},
    {"name": "Calculator", "category": "Utilities", "icon": "🧮", "cmd": "gnome-calculator", "favorite": False},
]


@app.get("/api/apps")
def api_apps():
    installed = []
    for a in _APPS:
        a = dict(a)
        a["installed"] = shutil.which(a["cmd"]) is not None
        installed.append(a)
    return {"apps": installed, "favorites": [a for a in installed if a["favorite"]]}


@app.post("/api/apps/launch")
def api_apps_launch(req: ActionReq):
    app = next((a for a in _APPS if a["name"] == req.action), None)
    if not app:
        raise HTTPException(404, "app not found")
    try:
        subprocess.Popen([app["cmd"]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "launched": app["name"]}
    except Exception as e:
        return {"ok": False, "error": str(e), "simulated": True}


# ── Setup Wizard / Dependencies ─────────────────────────────────────────────
_DEPENDENCIES = [
    {"name": "Proton-GE", "cmd": "proton-ge", "nix": "proton-ge-bin", "desc": "Community Proton build with latest fixes"},
    {"name": "winetricks", "cmd": "winetricks", "nix": "winetricks", "desc": "Windows runtime installer"},
    {"name": "protontricks", "cmd": "protontricks", "nix": "protontricks", "desc": "Winetricks for Proton prefixes"},
    {"name": "wine-staging", "cmd": "wine", "nix": "wineWow64Packages.staging", "desc": "Staging Wine build"},
    {"name": "dotnet48", "cmd": "dotnet", "nix": "dotnet-sdk_8", "desc": ".NET Framework 4.8 runtime"},
    {"name": "gamemode", "cmd": "gamemoderun", "nix": "gamemode", "desc": "CPU/GPU governor for gaming"},
    {"name": "mangohud", "cmd": "mangohud", "nix": "mangohud", "desc": "Vulkan/OpenGL performance overlay"},
    {"name": "vkbasalt", "cmd": "vkbasalt", "nix": "vkbasalt", "desc": "Vulkan post-processing layer"},
    {"name": "steamcmd", "cmd": "steamcmd", "nix": "steamcmd", "desc": "Steam command-line client"},
]


def _install_hint(attr: str, name: str) -> str:
    """A copy-pasteable install command for the host's package manager."""
    if modules._is_nixos() or modules._has("nix"):
        return f"nix profile install nixpkgs#{attr}"
    if modules._has("xbps-install"):
        return f"sudo xbps-install -S {name.lower()}"
    if modules._has("pacman"):
        return f"sudo pacman -S {name.lower()}"
    if modules._has("dnf"):
        return f"sudo dnf install {name.lower()}"
    if modules._has("apt-get"):
        return f"sudo apt install {name.lower()}"
    return ""


@app.get("/api/dependencies")
def api_dependencies():
    out = []
    for d in _DEPENDENCIES:
        present = shutil.which(d["cmd"]) is not None
        out.append({
            **d,
            "status": "OK" if present else "MISSING",
            "install": _install_hint(d["nix"], d["name"]),
        })
    return {"dependencies": out, "ok": sum(1 for d in out if d["status"] == "OK"), "total": len(out)}


_SETUP_STEPS = [
    {"id": 1, "title": "Detect NixOS / Steam / Proton / MO2", "detail": "Scanning host for existing toolchain"},
    {"id": 2, "title": "Install protontricks", "detail": "pipx install protontricks"},
    {"id": 3, "title": "Install GE-Proton", "detail": "Download latest GE-Proton release"},
    {"id": 4, "title": "Install dotnet48", "detail": "winetricks dotnet48 into MO2 prefix"},
    {"id": 5, "title": "Validate Steam compatdata", "detail": "Check compatdata folder for target AppID"},
    {"id": 6, "title": "Create MO2 prefix", "detail": "Initialize Wine prefix if missing"},
]


@app.get("/api/setup")
def api_setup():
    return {"steps": _SETUP_STEPS, "install_path": str(Path.home() / "Games/mo2"), "dry_run": True}


@app.get("/api/health")
def api_health():
    return {"status": "ok", "version": "2.0.0"}


# ── Static frontend ─────────────────────────────────────────────────────────
@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8787)
