"""
WS Control Center — Game Center backend
Scans Steam libraries (ACF manifests), Lutris DBs and a manual list, mirroring the
logic from the existing game-launcher but exposing it over HTTP for the web UI.
"""
from __future__ import annotations

import os
import re
import sqlite3
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

HOME = Path.home()
XDG_DATA = Path(os.environ.get("XDG_DATA_HOME", str(HOME / ".local/share")))
XDG_CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", str(HOME / ".config")))

GAMES_CONF = XDG_CONFIG / "wehttamsnaps" / "games.conf"

STEAM_COVER_URL = "https://steamcdn-a.akamaihd.net/steam/apps/{appid}/library_600x900_2x.jpg"
STEAM_HEADER_URL = "https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/header.jpg"

EXCLUDE_RE = re.compile(
    r"(?i)\b(proton|steam[\s_]runtime|steamworks|steam[\s_]linux|"
    r"directx|vcredist|dotnet|microsoft[\s_]|redistributable|"
    r"creation[\s_]kit|sdk|dedicated[\s_]server)\b"
)


def _find_steam_roots() -> List[Path]:
    candidates: List[Path] = [
        XDG_DATA / "Steam",
        HOME / ".steam/steam",
        HOME / ".var/app/com.valvesoftware.Steam/.local/share/Steam",
    ]
    for vdf in [
        HOME / ".local/share/Steam/steamapps/libraryfolders.vdf",
        HOME / ".steam/steam/steamapps/libraryfolders.vdf",
    ]:
        if vdf.exists():
            try:
                txt = vdf.read_text(errors="ignore")
                for m in re.finditer(r'"path"\s*"([^"]+)"', txt):
                    candidates.append(Path(m.group(1).replace("\\\\", "/")))
            except Exception:
                pass
    candidates.append(Path("/run/media/wehttamsnaps/LINUXDRIVE/SteamLibrary"))

    seen, out = set(), []
    for c in candidates:
        sa = c / "steamapps"
        try:
            r = sa.resolve()
        except Exception:
            continue
        if r in seen or not sa.exists():
            continue
        seen.add(r)
        out.append(sa)
    return out


def _parse_acf(path: Path):
    try:
        txt = path.read_text(errors="ignore")
        m_id = re.search(r'"appid"\s*"(\d+)"', txt)
        m_name = re.search(r'"name"\s*"([^"]+)"', txt)
        m_size = re.search(r'"SizeOnDisk"\s*"(\d+)"', txt)
        m_last = re.search(r'"LastPlayed"\s*"(\d+)"', txt)
        return (
            int(m_id.group(1)) if m_id else None,
            m_name.group(1) if m_name else None,
            int(m_size.group(1)) if m_size else 0,
            int(m_last.group(1)) if m_last else 0,
        )
    except Exception:
        return None, None, 0, 0


def scan_steam() -> List[Dict]:
    games, seen = [], set()
    for sa in _find_steam_roots():
        for acf in sa.glob("appmanifest_*.acf"):
            appid, name, size, last = _parse_acf(acf)
            if not appid or not name or appid in seen:
                continue
            if EXCLUDE_RE.search(name):
                continue
            seen.add(appid)
            games.append({
                "id": appid, "name": name, "source": "steam",
                "size": size, "last_played": last,
                "cover": STEAM_COVER_URL.format(appid=appid),
                "header": STEAM_HEADER_URL.format(appid=appid),
                "launch": f"steam://rungameid/{appid}",
                "installed": True,
            })
    return sorted(games, key=lambda g: g["name"].lower())


def scan_lutris() -> List[Dict]:
    dbs = [
        XDG_DATA / "lutris/pga.db",
        XDG_DATA / "lutris/lutris.db",
        HOME / ".var/app/net.lutris.Lutris/data/lutris/pga.db",
    ]
    db = next((p for p in dbs if p.exists()), None)
    if not db:
        return []
    games = []
    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        try:
            cur.execute("SELECT id,name,slug,runner FROM games WHERE installed=1")
        except sqlite3.OperationalError:
            cur.execute("SELECT id,name,slug,runner FROM games")
        for row in cur.fetchall():
            games.append({
                "id": f"lutris-{row['id']}", "name": row["name"], "source": "lutris",
                "runner": row["runner"] or "", "cover": None, "header": None,
                "launch": f"lutris:rungameid/{row['id']}", "installed": True, "size": 0,
            })
        conn.close()
    except Exception:
        pass
    return games


def scan_manual() -> List[Dict]:
    if not GAMES_CONF.exists():
        return []
    games = []
    for raw in GAMES_CONF.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 2:
            continue
        name, appid_s = parts[0], parts[1]
        try:
            appid = int(appid_s)
        except ValueError:
            continue
        if appid <= 0:
            continue
        games.append({
            "id": appid, "name": name, "source": "manual", "size": 0,
            "cover": STEAM_COVER_URL.format(appid=appid),
            "header": STEAM_HEADER_URL.format(appid=appid),
            "launch": f"steam://rungameid/{appid}", "installed": True,
        })
    return games


def catalog() -> Dict:
    steam = scan_steam()
    lutris = scan_lutris()
    manual = scan_manual()
    steam_ids = {g["id"] for g in steam}
    merged = steam + lutris + [g for g in manual if g["id"] not in steam_ids]
    seen, out = set(), []
    for g in merged:
        key = (g["source"], g["id"])
        if key not in seen:
            seen.add(key)
            out.append(g)
    out.sort(key=lambda g: g["name"].lower())
    return {
        "games": out,
        "counts": {"steam": len(steam), "lutris": len(lutris), "manual": len(manual), "total": len(out)},
        "steam_roots": [str(p) for p in _find_steam_roots()],
    }


def launch(game_id: str, command: Optional[str] = None) -> Dict:
    cmd = command or (f"steam://rungameid/{game_id}" if str(game_id).isdigit() else "")
    if not cmd:
        return {"ok": False, "error": "no launch command"}
    try:
        subprocess.Popen(["xdg-open", cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "launched": cmd}
    except Exception as e:
        return {"ok": False, "error": str(e)}
