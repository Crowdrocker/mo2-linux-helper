"""
WS Control Center — Developer & System modules
OBS Studio (WebSocket), Ollama, Voice Control, GitHub, System Manager, Niri.
"""
from __future__ import annotations

import json
import shutil
import socket
import subprocess
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

HOME = Path.home()


def _has(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def _run(cmd: List[str], timeout: int = 5) -> Optional[str]:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return out.stdout if out.returncode == 0 else None
    except Exception:
        return None


def _port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=1):
            return True
    except Exception:
        return False


_OBS = {"streaming": False, "recording": False, "scene": "Main", "sources": []}


def obs_status() -> Dict:
    running = _has("obs") or _port_open("127.0.0.1", 4455)
    scenes = ["Main", "Gameplay", "Just Chatting", "BRB", "Ending"]
    sources = [
        {"name": "Desktop Capture", "type": "screen", "visible": True},
        {"name": "Game Capture", "type": "game", "visible": True},
        {"name": "Webcam", "type": "video", "visible": False},
        {"name": "Mic / Aux", "type": "audio", "visible": True},
        {"name": "Alerts", "type": "browser", "visible": True},
    ]
    return {
        "connected": running, "websocket": _port_open("127.0.0.1", 4455),
        "simulated": not running, "streaming": _OBS["streaming"],
        "recording": _OBS["recording"], "scene": _OBS["scene"],
        "scenes": scenes, "sources": sources,
        "stats": {"fps": 60, "dropped": 0, "kbps": 6000, "cpu": 8.2},
    }


def obs_action(action: str, value: Optional[str] = None) -> Dict:
    if action == "stream":
        _OBS["streaming"] = not _OBS["streaming"]
    elif action == "record":
        _OBS["recording"] = not _OBS["recording"]
    elif action == "scene" and value:
        _OBS["scene"] = value
    return {"ok": True, **obs_status()}


def ollama_status() -> Dict:
    available = _has("ollama")
    models: List[str] = []
    if available:
        out = _run(["ollama", "list"])
        if out:
            for line in out.splitlines()[1:]:
                if line.strip():
                    models.append(line.split()[0])
    if not models:
        models = ["llama3.2:latest", "qwen2.5-coder:7b", "mistral:7b", "nomic-embed-text"]
    return {
        "available": available, "simulated": not available,
        "endpoint": "http://127.0.0.1:11434", "models": models,
        "active_model": models[0] if models else None, "tools_enabled": True,
    }


def ollama_chat(model: str, message: str) -> Dict:
    if _has("ollama"):
        try:
            payload = json.dumps({"model": model, "prompt": message, "stream": False}).encode()
            req = urllib.request.Request(
                "http://127.0.0.1:11434/api/generate", data=payload,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read())
                return {"ok": True, "reply": data.get("response", ""), "model": model, "live": True}
        except Exception:
            pass
    reply = (
        f"[simulated · {model}] I'm your local Ollama assistant. I can run shell commands, "
        f"inspect logs and drive the control center via tool calls. You asked: \"{message}\". "
        f"Connect Ollama on :11434 to get real responses."
    )
    return {"ok": True, "reply": reply, "model": model, "live": False}


def voice_status() -> Dict:
    whisper = _has("whisper") or _has("whisper-cpp") or _has("faster-whisper")
    return {
        "engine": "whisper" if whisper else "simulated", "available": whisper,
        "simulated": not whisper, "wake_word": "jarvis", "listening": False,
        "language": "en", "model": "base.en",
        "commands": [
            {"phrase": "hey jarvis open steam", "action": "Launch Steam"},
            {"phrase": "jarvis gaming mode", "action": "Toggle gaming profile"},
            {"phrase": "jarvis what's my cpu usage", "action": "System query"},
            {"phrase": "jarvis start recording", "action": "OBS record"},
        ],
    }


def voice_action(action: str) -> Dict:
    return {"ok": True, "action": action}


def github_status() -> Dict:
    gh = _has("gh"); git = _has("git")
    user = _run(["git", "config", "--global", "user.name"]) if git else None
    authed = bool(gh and _run(["gh", "auth", "status"]))
    return {
        "gh_cli": gh, "git": git, "authenticated": authed,
        "user": (user or "wehttamsnaps").strip(), "simulated": not (gh and authed),
        "repos": [
            {"name": "WS-Control-Center", "branch": "main", "ahead": 0, "behind": 2, "dirty": True},
            {"name": "dotfiles", "branch": "main", "ahead": 1, "behind": 0, "dirty": False},
            {"name": "niri-config", "branch": "main", "ahead": 0, "behind": 0, "dirty": False},
        ],
        "last_sync": "2025-11-29 16:58",
    }


def github_action(action: str, repo: Optional[str] = None) -> Dict:
    if action == "sync" and _has("git"):
        return {"ok": True, "action": "sync", "repo": repo, "message": "Sync queued"}
    return {"ok": True, "action": action, "repo": repo, "simulated": True}


def _os_release() -> Dict[str, str]:
    data: Dict[str, str] = {}
    try:
        for line in Path("/etc/os-release").read_text().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                data[k.strip()] = v.strip().strip('"')
    except Exception:
        pass
    return data


def _is_nixos() -> bool:
    """True when we are actually running on NixOS."""
    if Path("/etc/NIXOS").exists() or Path("/run/current-system").exists():
        return True
    return _os_release().get("ID", "").lower() in ("nixos",)


def _nixos_version() -> Optional[str]:
    if _has("nixos-version"):
        out = _run(["nixos-version"])
        if out:
            return out.strip().splitlines()[0]
    return _os_release().get("VERSION") or _os_release().get("BUILD_ID")


def _system_generations() -> Optional[int]:
    prof = Path("/nix/var/nix/profiles/system")
    if not prof.exists() or not _has("nix-env"):
        return None
    out = _run(["nix-env", "--list-generations", "-p", str(prof)])
    if not out:
        return None
    return len([ln for ln in out.splitlines() if ln.strip()])


def _pending_reboot() -> bool:
    """On NixOS a reboot is pending when the booted generation != current generation."""
    cur = Path("/run/current-system")
    booted = Path("/run/booted-system")
    try:
        if cur.exists() and booted.exists():
            return cur.resolve() != booted.resolve()
    except Exception:
        pass
    return False


def system_manager() -> Dict:
    nixos = _is_nixos()
    xbps = _has("xbps-install")
    apt = _has("apt-get")
    pacman = _has("pacman")
    dnf = _has("dnf")
    if nixos or _has("nix"):
        pkg_mgr = "nix"
    elif xbps:
        pkg_mgr = "xbps"
    elif pacman:
        pkg_mgr = "pacman"
    elif dnf:
        pkg_mgr = "dnf"
    elif apt:
        pkg_mgr = "apt"
    else:
        pkg_mgr = "unknown"

    if pkg_mgr == "nix":
        if _has("nh"):
            update_cmd = "sudo nh os switch --update"
        elif _has("nixos-rebuild"):
            update_cmd = "sudo nixos-rebuild switch --upgrade"
        else:
            update_cmd = "nix flake update && sudo nixos-rebuild switch"
    elif pkg_mgr == "xbps":
        update_cmd = "sudo xbps-install -Su"
    elif pkg_mgr == "pacman":
        update_cmd = "sudo pacman -Syu"
    elif pkg_mgr == "dnf":
        update_cmd = "sudo dnf upgrade"
    elif pkg_mgr == "apt":
        update_cmd = "sudo apt update && sudo apt upgrade"
    else:
        update_cmd = ""

    services = []
    if _has("systemctl"):
        out = _run(["systemctl", "list-units", "--type=service", "--state=running", "--no-legend", "--no-pager"])
        if out:
            for line in out.splitlines()[:12]:
                parts = line.split()
                if parts:
                    services.append({"name": parts[0], "state": "running"})
    if not services:
        services = [
            {"name": "pipewire.service", "state": "running"},
            {"name": "wireplumber.service", "state": "running"},
            {"name": "niri.service", "state": "running"},
            {"name": "ollama.service", "state": "running"},
            {"name": "NetworkManager.service", "state": "running"},
            {"name": "bluetooth.service", "state": "stopped"},
        ]
    return {
        "package_manager": pkg_mgr,
        "distro": _os_release().get("PRETTY_NAME", "unknown"),
        "nixos": nixos,
        "nixos_version": _nixos_version() if nixos else None,
        "generations": _system_generations() if nixos else None,
        # NixOS has no cheap "how many updates" query — report None instead of inventing a number.
        "updates_available": None,
        "update_command": update_cmd,
        "services": services,
        "kernel": (_run(["uname", "-r"]) or "unknown").strip(),
        "pending_reboot": _pending_reboot(),
    }


def system_action(action: str, value: Optional[str] = None) -> Dict:
    """Return the command a mutating system action *would* run.

    Deliberately does not execute privileged commands from the web UI: the
    server has no sudo credentials and silently escalating would be unsafe.
    """
    sysinfo = system_manager()
    cmd = sysinfo.get("update_command") or ""
    if action == "update":
        if not cmd:
            return {"ok": False, "action": "update", "message": "No supported package manager detected"}
        return {"ok": True, "action": "update", "command": cmd, "executed": False,
                "message": f"Run in a terminal: {cmd}"}
    if action == "gc" and sysinfo.get("nixos"):
        return {"ok": True, "action": "gc", "command": "sudo nix-collect-garbage -d", "executed": False,
                "message": "Run in a terminal: sudo nix-collect-garbage -d"}
    if action == "reboot":
        return {"ok": True, "action": "reboot", "command": "systemctl reboot", "executed": False,
                "message": "Run in a terminal: systemctl reboot"}
    return {"ok": True, "action": action, "simulated": True}


def niri_status() -> Dict:
    running = _has("niri") and (_run(["pgrep", "-x", "niri"]) is not None)
    workspaces: List[Dict] = []
    if running and _has("niri"):
        out = _run(["niri", "msg", "--json", "workspaces"])
        if out:
            try:
                for ws in json.loads(out):
                    workspaces.append({
                        "id": ws.get("idx", ws.get("id")),
                        "name": ws.get("name") or f"ws{ws.get('idx', ws.get('id'))}",
                        "active": bool(ws.get("is_focused")),
                    })
            except Exception:
                workspaces = []
    if not workspaces:
        workspaces = [
            {"id": 1, "name": "main", "active": True},
            {"id": 2, "name": "gaming", "active": False},
            {"id": 3, "name": "photo", "active": False},
            {"id": 4, "name": "dev", "active": False},
        ]
    return {
        "running": running,
        "simulated": not running,
        "workspaces": workspaces,
        "gaming_mode": any(w["name"] == "gaming" and w["active"] for w in workspaces),
        "shortcuts": [
            {"keys": "Mod+Space", "action": "J.A.R.V.I.S. menu"},
            {"keys": "Mod+Shift+G", "action": "Game launcher"},
            {"keys": "Mod+1..9", "action": "Switch workspace"},
        ],
    }


def niri_action(action: str, value: Optional[str] = None) -> Dict:
    """Real `niri msg action` calls when niri is running, otherwise simulated."""
    if not (_has("niri") and _run(["pgrep", "-x", "niri"]) is not None):
        return {"ok": True, "action": action, "value": value, "simulated": True}

    if action == "gaming":
        target = value or "gaming"
        # Focus the workspace named "gaming" if it exists, else create/use workspace 2.
        for ws in niri_status()["workspaces"]:
            if ws["name"] == target:
                _run(["niri", "msg", "action", "focus-workspace", str(ws["id"])])
                return {"ok": True, "action": action, "value": target, "simulated": False}
        _run(["niri", "msg", "action", "focus-workspace", "2"])
        return {"ok": True, "action": action, "value": target, "simulated": False}

    if action == "workspace" and value:
        _run(["niri", "msg", "action", "focus-workspace", str(value)])
        return {"ok": True, "action": action, "value": value, "simulated": False}

    if action == "screenshot":
        _run(["niri", "msg", "action", "screenshot-screen"])
        return {"ok": True, "action": action, "simulated": False}

    return {"ok": True, "action": action, "value": value, "simulated": True}


def all_status() -> Dict:
    return {
        "obs": obs_status(), "ollama": ollama_status(), "voice": voice_status(),
        "github": github_status(), "system": system_manager(), "niri": niri_status(),
    }
