"""
WS Control Center — MO2 Linux Helper / Mod Manager backend
Persists a mod list + load order, exposes the ~100 game support registry with fix
tags, and models deploy methods (symlink / hardlink / VFS).
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, List

STATE_DIR = Path.home() / ".config" / "ws-control-center"
MODS_FILE = STATE_DIR / "mods.json"
DEPLOY_FILE = STATE_DIR / "deploy.json"

_GAMES = [
    ("Skyrim Special Edition", "Bethesda", "Fix 5"), ("Skyrim", "Bethesda", "Fix 5"),
    ("Skyrim VR", "Bethesda", "Fix 5"), ("Fallout 4", "Bethesda", "Fix 3"),
    ("Fallout 4 VR", "Bethesda", "Fix 3"), ("Fallout 3", "Bethesda", "Fix 4"),
    ("Fallout 3 GOTY", "Bethesda", "Fix 4"), ("Fallout: New Vegas", "Bethesda", "Fix 4"),
    ("Fallout 76", "Bethesda", "Fix 24"), ("Fallout: New California (GOG)", "Bethesda", "Fix 4"),
    ("Oblivion", "Bethesda", "Fix 5"), ("Oblivion Remastered", "Bethesda", "Fix 5"),
    ("Morrowind", "Bethesda", "Fix 5"), ("Morrowind (OpenMW)", "OpenMW", "Fix 5"),
    ("Starfield", "Bethesda", "Fix 24"), ("Enderal", "Bethesda", "Fix 5"),
    ("Enderal SE", "Bethesda", "Fix 5"), ("Daggerfall Unity", "Unity", "Fix 1"),
    ("Cyberpunk 2077", "REDengine", "Fix 12"), ("Baldur's Gate 3", "Larian", "Fix 8"),
    ("Stardew Valley", "MonoGame", "Fix 2"), ("Resident Evil 2", "RE Engine", "Fix 7"),
    ("Resident Evil 3", "RE Engine", "Fix 7"), ("Resident Evil 4", "RE Engine", "Fix 7"),
    ("Resident Evil 7", "RE Engine", "Fix 7"), ("Resident Evil Village", "RE Engine", "Fix 7"),
    ("Resident Evil Requiem", "RE Engine", "Fix 7"), ("Devil May Cry 5", "RE Engine", "Fix 7"),
    ("Monster Hunter Rise", "RE Engine", "Fix 7"), ("Monster Hunter Wilds", "RE Engine", "Fix 7"),
    ("Monster Hunter: World", "MT Framework", "Fix 6"), ("Dragon's Dogma 2", "RE Engine", "Fix 7"),
    ("Street Fighter 6", "RE Engine", "Fix 7"), ("Elden Ring", "FromSoft", "Fix 9"),
    ("Elden Ring Nightreign", "FromSoft", "Fix 9"), ("Darktide", "Autodesk", "Fix 11"),
    ("7 Days to Die", "Unity", "Fix 2"), ("Abiotic Factor", "UE5", "Fix 15"),
    ("Blade and Sorcery", "Unity", "Fix 2"), ("Bloons TD6", "Unity", "Fix 2"),
    ("Clair Obscur: Expedition 33", "UE5", "Fix 15"), ("Crash Bandicoot 4", "UE4", "Fix 14"),
    ("Dragon Age: Origins", "Eclipse", "Fix 10"), ("DragonSword: Awakening", "UE5", "Fix 15"),
    ("Dyson Sphere Program", "Unity", "Fix 2"), ("Final Fantasy VII Rebirth", "UE4", "Fix 14"),
    ("Final Fantasy VII Remake Intergrade", "UE4", "Fix 14"), ("Final Fantasy XII: The Zodiac Age", "Custom", "Fix 10"),
    ("Gothic 1 Remake", "UE5", "Fix 15"), ("Green Hell", "Unity", "Fix 2"),
    ("Grounded", "UE4", "Fix 14"), ("Grounded 2", "UE5", "Fix 15"),
    ("Halo: Campaign Evolved", "UE5", "Fix 15"), ("Hogwarts Legacy", "UE4", "Fix 14"),
    ("Hollow Knight: Silksong", "Unity", "Fix 2"), ("ICARUS", "UE4", "Fix 14"),
    ("Infection Free Zone", "Unity", "Fix 2"), ("Inscryption", "Unity", "Fix 2"),
    ("Jagged Alliance 3", "Unity", "Fix 2"), ("Kingdom Come: Deliverance", "CryEngine", "Fix 13"),
    ("Kingdom Come: Deliverance II", "CryEngine", "Fix 13"), ("Kingdom Hearts 3", "UE4", "Fix 14"),
    ("Lethal Company", "Unity", "Fix 2"), ("Marvel Rivals", "UE5", "Fix 15"),
    ("MechWarrior 5: Mercenaries", "UE4", "Fix 14"), ("Mewgenics", "Custom", "Fix 10"),
    ("Mount & Blade II: Bannerlord", "Custom", "Fix 10"), ("My Summer Car", "Unity", "Fix 2"),
    ("NieR: Automata", "Custom", "Fix 10"), ("No Man's Sky", "Custom", "Fix 10"),
    ("Pacific Drive", "UE5", "Fix 15"), ("Palworld", "UE5", "Fix 15"),
    ("Payday 2", "Diesel", "Fix 10"), ("PEAK", "Unity", "Fix 2"),
    ("Planet Zoo", "Cobra", "Fix 10"), ("Pragmata", "RE Engine", "Fix 7"),
    ("Pseudoregalia", "Unity", "Fix 2"), ("R.E.P.O.", "Unity", "Fix 2"),
    ("Ready or Not", "UE4", "Fix 14"), ("Red Dead Redemption 2", "RAGE", "Fix 10"),
    ("RimWorld", "Unity", "Fix 2"), ("Risk of Rain 2", "Unity", "Fix 2"),
    ("RuneScape: Dragonwilds", "UE5", "Fix 15"), ("S.T.A.L.K.E.R. 2", "UE5", "Fix 15"),
    ("Schedule 1", "Unity", "Fix 2"), ("Slay the Spire 2", "Unity", "Fix 2"),
    ("Slime Rancher", "Unity", "Fix 2"), ("Spyro Reignited Trilogy", "UE4", "Fix 14"),
    ("Star Wars Jedi: Fallen Order", "UE4", "Fix 14"), ("StarRupture", "UE5", "Fix 15"),
    ("Stellar Blade", "UE4", "Fix 14"), ("Subnautica", "Unity", "Fix 2"),
    ("Subnautica 2", "UE5", "Fix 15"), ("Subnautica: Below Zero", "Unity", "Fix 2"),
    ("Supermarket Simulator", "Unity", "Fix 2"), ("Tainted Grail: The Fall of Avalon", "UE5", "Fix 15"),
    ("TCG Card Shop Simulator", "Unity", "Fix 2"), ("The Blood of Dawnwalker", "UE5", "Fix 15"),
    ("The First Berserker: Khazan", "UE4", "Fix 14"), ("The Last Caretaker", "UE5", "Fix 15"),
    ("The Sims 4", "Custom", "Fix 10"), ("The Witcher 3", "REDengine", "Fix 12"),
    ("Valheim", "Unity", "Fix 2"), ("Windrose", "Unity", "Fix 2"),
    ("X4: Foundations", "Custom", "Fix 10"),
]


def game_registry() -> List[Dict]:
    return [{"name": n, "engine": e, "fix": f, "supported": True} for (n, e, f) in _GAMES]


_SEED_MODS = [
    {"name": "Address Library for SKSE Plugins", "category": "Core", "version": "1.0.0", "enabled": True, "nexus_id": 32444, "size": 1200000},
    {"name": "SKSE64", "category": "Core", "version": "2.2.6", "enabled": True, "nexus_id": 30379, "size": 5600000},
    {"name": "SkyUI", "category": "UI", "version": "5.2SE", "enabled": True, "nexus_id": 12604, "size": 2100000},
    {"name": "Unofficial Skyrim Special Edition Patch", "category": "Patches", "version": "4.3.3", "enabled": True, "nexus_id": 266, "size": 48000000},
    {"name": "Static Mesh Improvement Mod", "category": "Models", "version": "2.08", "enabled": True, "nexus_id": 8655, "size": 120000000},
    {"name": "Cathedral Weathers and Seasons", "category": "Weather", "version": "1.42", "enabled": True, "nexus_id": 24791, "size": 86000000},
    {"name": "ENB Helper SE", "category": "Core", "version": "2.2", "enabled": True, "nexus_id": 23174, "size": 340000},
    {"name": "Rudy ENB", "category": "ENB", "version": "5.0", "enabled": False, "nexus_id": 4796, "size": 12000000},
    {"name": "Immersive Armors", "category": "Armor", "version": "8.1", "enabled": True, "nexus_id": 3479, "size": 320000000},
    {"name": "Apocalypse - Magic of Skyrim", "category": "Magic", "version": "9.45", "enabled": True, "nexus_id": 1090, "size": 64000000},
    {"name": "Ordinator - Perks of Skyrim", "category": "Gameplay", "version": "5.11", "enabled": True, "nexus_id": 1137, "size": 18000000},
    {"name": "Legacy of the Dragonborn", "category": "Quests", "version": "5.6", "enabled": False, "nexus_id": 11802, "size": 890000000},
    {"name": "SMIM Retexture Patch", "category": "Patches", "version": "1.0", "enabled": True, "nexus_id": 8655, "size": 4500000},
    {"name": "DynDOLOD Resources SE", "category": "LOD", "version": "3.0", "enabled": True, "nexus_id": 52897, "size": 210000000},
    {"name": "PapyrusUtil SE", "category": "Core", "version": "4.4", "enabled": True, "nexus_id": 13048, "size": 800000},
]


def _load_mods() -> Dict:
    if MODS_FILE.exists():
        try:
            return json.loads(MODS_FILE.read_text())
        except Exception:
            pass
    mods = [{**m, "id": i + 1, "priority": i, "order": i} for i, m in enumerate(_SEED_MODS)]
    state = {"active_game": "Skyrim Special Edition", "mods": mods}
    _save_mods(state)
    return state


def _save_mods(state: Dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    MODS_FILE.write_text(json.dumps(state, indent=2))


def _load_deploy() -> Dict:
    if DEPLOY_FILE.exists():
        try:
            return json.loads(DEPLOY_FILE.read_text())
        except Exception:
            pass
    return {"method": "symlink", "deployed": False, "last_deploy": None, "profile": "Default"}


def _save_deploy(state: Dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    DEPLOY_FILE.write_text(json.dumps(state, indent=2))


def get_state() -> Dict:
    state = _load_mods()
    deploy = _load_deploy()
    mods = state["mods"]
    return {
        "active_game": state.get("active_game", "Skyrim Special Edition"),
        "mods": mods,
        "stats": {
            "total": len(mods),
            "enabled": sum(1 for m in mods if m["enabled"]),
            "disabled": sum(1 for m in mods if not m["enabled"]),
            "size": sum(m.get("size", 0) for m in mods),
            "conflicts": 3,
        },
        "deploy": deploy,
        "games": game_registry(),
        "games_count": len(_GAMES),
    }


def toggle_mod(mod_id: int) -> Dict:
    state = _load_mods()
    for m in state["mods"]:
        if m["id"] == mod_id:
            m["enabled"] = not m["enabled"]
            _save_mods(state)
            return {"ok": True, "mod": m}
    return {"ok": False, "error": "mod not found"}


def reorder(mod_id: int, direction: str) -> Dict:
    state = _load_mods()
    mods = state["mods"]
    idx = next((i for i, m in enumerate(mods) if m["id"] == mod_id), None)
    if idx is None:
        return {"ok": False, "error": "mod not found"}
    if direction == "up" and idx > 0:
        mods[idx - 1], mods[idx] = mods[idx], mods[idx - 1]
    elif direction == "down" and idx < len(mods) - 1:
        mods[idx + 1], mods[idx] = mods[idx], mods[idx + 1]
    for i, m in enumerate(mods):
        m["order"] = i
        m["priority"] = i
    _save_mods(state)
    return {"ok": True, "mods": mods}


def set_deploy(method: str) -> Dict:
    if method not in ("symlink", "hardlink", "vfs"):
        return {"ok": False, "error": "invalid method"}
    deploy = _load_deploy()
    deploy["method"] = method
    _save_deploy(deploy)
    return {"ok": True, "deploy": deploy}


def deploy_now() -> Dict:
    deploy = _load_deploy()
    deploy["deployed"] = True
    deploy["last_deploy"] = time.strftime("%Y-%m-%d %H:%M:%S")
    _save_deploy(deploy)
    return {"ok": True, "deploy": deploy}


def restore() -> Dict:
    deploy = _load_deploy()
    deploy["deployed"] = False
    _save_deploy(deploy)
    return {"ok": True, "deploy": deploy}


def set_game(name: str) -> Dict:
    state = _load_mods()
    state["active_game"] = name
    _save_mods(state)
    return {"ok": True, "active_game": name}
