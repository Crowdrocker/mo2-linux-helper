# WS Control Center — v3.0

A unified **NixOS / Niri (Wayland)** desktop control suite for **WehttamSnaps** — the evolution of the
J.A.R.V.I.S. / iDroid Rofi toolset into a single, live, cyberpunk-styled control center.

It ships in two shapes from one codebase:

- **`ws-control-center-desktop`** — a native **Tauri v2** window (Rust + WebKitGTK). This is the
  default. It looks and behaves like a real application: one window, its own icon, a launcher entry,
  no browser tab, no address bar.
- **`ws-control-center`** — the original FastAPI server, still fully supported for browser access,
  LAN/remote use, headless boxes and anyone who wants a URL instead of a window.

Both run the same Python backend and the same frontend bundle. The desktop app is a thin Rust shell
that starts the backend as a child process on a free localhost port, waits for it to answer
`/api/health`, then opens a webview pointed at it. Nothing about the features changed — only the
container around them.

![WS Control Center](static/img/ws-logo-256.png)

---

## Install on NixOS

The repo is a **flake**. `nix run` now gives you the **desktop app**, not a web server.

### 1. Run it once, no install

```bash
git clone https://github.com/Crowdrocker/ws-control-center.git
cd ws-control-center
nix run .#                     # native window
nix run .#ws-control-center     # or the browser server on :8787
```

`nix run` writes a `flake.lock` on first use; commit it so your builds are reproducible.

### 2. Install into your profile

```bash
nix profile install .#ws-control-center-desktop
ws-control-center-desktop      # native window
```

A `.desktop` entry and hicolor icons are installed with the package, so it shows up in fuzzel /
rofi / walker / any XDG launcher. The wrapper also pins `WSCC_BACKEND_BIN` so the shell always
finds its Python half.

### 3. NixOS module (system-wide)

```nix
# configuration.nix
{
  inputs.ws-control-center.url = "github:Crowdrocker/ws-control-center";

  outputs = { self, nixpkgs, ws-control-center, ... }: {
    nixosConfigurations.yourhost = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        ws-control-center.nixosModules.default
        {
          services.ws-control-center = {
            desktop.enable = true;     # install the Tauri app + launcher entry
            enable = true;             # also run the background server
            port = 8787;
            host = "127.0.0.1";
            extraPackages = with pkgs; [ obs-studio ollama gh ];
            environment.OLLAMA_HOST = "127.0.0.1:11434";
          };
        }
      ];
    };
  };
}
```

`desktop.enable` and `enable` are independent: you can install the app without a background server,
or run the server without the GUI.

### 4. Home Manager module (per-user, recommended for Niri)

```nix
{
  imports = [ ws-control-center.homeManagerModules.default ];

  services.ws-control-center = {
    desktop.enable = true;   # home.packages + xdg.desktopEntries
    enable = true;
    autoStart = true;        # systemd user service for the server
    port = 8787;
  };
}
```

### 5. Non-flake / classic Nix

```bash
nix-build                  # → ./result/bin/ws-control-center (server)
nix-env -f . -i
```

### 6. Without Nix at all

```bash
pip install fastapi uvicorn
./run.sh                   # or: python3 -m uvicorn server:app --host 0.0.0.0 --port 8787
```

For the desktop app on a non-Nix distro, see **[docs/INSTALL.md](docs/INSTALL.md)** — it covers Arch,
Debian/Ubuntu, Fedora, AppImage, Windows, macOS and building from source.

### Nix flake outputs

| Output | Purpose |
|---|---|
| `packages.default` / `.ws-control-center-desktop` | The Tauri desktop app |
| `packages.ws-control-center` | The Python/FastAPI server |
| `apps.default` | `nix run` → desktop app |
| `apps.ws-control-center` | `nix run .#ws-control-center` → server |
| `devShells.default` | Python + Rust + `cargo-tauri` + GTK/WebKit headers |
| `nixosModules.default` | `services.ws-control-center.*` (server + `desktop.*`) |
| `homeManagerModules.default` | same, for home-manager |
| `overlays.default` | `pkgs.ws-control-center`, `pkgs.ws-control-center-desktop` |
| `formatter` | `nixfmt-rfc-style` |

---

## Documentation

| Doc | What it covers |
|---|---|
| **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** | How the Tauri shell and the Python sidecar fit together: startup sequence, port discovery, health polling, CORS, CSP, state on disk, how to add a module |
| **[docs/INSTALL.md](docs/INSTALL.md)** | Install instructions for NixOS, Arch, Debian/Ubuntu, Fedora, AppImage, Windows, macOS, and building from source |
| **[docs/NIXOS.md](docs/NIXOS.md)** | Flake usage, the NixOS and home-manager modules in depth, dev shell, overlay, NixOS-specific behaviour |
| **[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)** | Blank window, `SIM` everywhere, backend-not-found, port conflicts, WebKitGTK, Wayland/Niri, PipeWire, Steam/MO2, Ollama, AppImage/FUSE, Nix build failures |

---

## How the desktop app works

Short version: **the Rust side is a supervisor, not a rewrite.** The entire feature set stayed in
Python; Tauri only owns the window and the backend's lifecycle.

1. `ws-control-center-desktop` starts.
2. It binds `127.0.0.1:0` to get a free port, then releases it.
3. It resolves the backend: `$WSCC_BACKEND_BIN` → `ws-control-center` on `PATH` → `python3 -m
   uvicorn server:app` next to the executable.
4. It spawns the backend with `UVICORN_HOST=127.0.0.1`, `UVICORN_PORT=<port>`, logging to
   `~/.local/state/ws-control-center/backend.log`.
5. It polls `GET /api/health` over a raw socket until it sees `HTTP/1.1 200`, up to 30 seconds.
6. It creates the webview, injecting `window.__WS_API_BASE__ = "http://127.0.0.1:<port>"` before any
   page script runs, so the frontend knows where the API lives.
7. On exit, `Drop` kills and reaps the child.

Two details make this work and are worth knowing if you modify anything:

- **CORS.** The webview's origin is `tauri://localhost`, which is cross-origin to
  `http://127.0.0.1:<port>`. `server.py` installs `CORSMiddleware` with an origin regex that allows
  the Tauri schemes plus localhost/127.0.0.1/`[::1]` on any port, and nothing else.
- **Bundle paths.** uvicorn serves the UI at `/static/...`; Tauri serves the same files at the root.
  `scripts/build-dist.sh` copies `static/` → `dist/` and rewrites those prefixes, and that script is
  the `beforeBuildCommand`, so `dist/` is always regenerated rather than committed.

A strict CSP in `tauri.conf.json` allows scripts only from `'self'` and network connections only to
localhost — the app cannot silently reach the internet, and neither can anything injected into it.

---

## What's inside

### Main dashboard
- Live CPU gauge + per-core bars, memory, swap, network rates, thermals, uptime, storage mounts
- 60-second CPU history chart (canvas, no chart library)
- Top processes by CPU, quick actions (gaming mode, stream, record, mute, deploy, update)
- 2-second polling against `/api/system`, 5-second process refresh

### Sound System (PipeWire)
- Four profiles: **J.A.R.V.I.S.**, **iDroid**, **Gaming**, **Studio** — each with accent colour,
  default volume, and effect set
- Master volume slider, mute, mic toggle, test chime / startup sound
- Device list (sinks + sources) and toggleable effects (UI clicks, notifications, gaming hype,
  warnings, workspace switch, startup chime)
- Uses `wpctl` / `pactl` when present; otherwise simulated. State persists to
  `~/.config/ws-control-center/sound-state.json`

### Game Center
- Merges **Steam** (ACF manifests + `libraryfolders.vdf`), **Lutris** (`pga.db` SQLite), and manual
  entries from `~/.config/wehttamsnaps/games.conf`
- Cover art from Steam CDN, source filter, live search, one-click launch via `xdg-open steam://…`
- Proton/runtime entries are filtered out

### MO2 Linux Helper / Mod Manager
- Mod list with enable/disable toggles, load-order reordering, size + category tags
- Deploy methods: **symlink**, **hardlink**, **USVFS virtual filesystem**
- Deploy / restore-backup / LOOT-sort actions, conflict count, persisted state
- **105-game support registry** (Bethesda, RE Engine, REDengine, Larian, Unity, Unreal, etc.) each
  tagged with its fix (`Fix 5`, `Fix 12`, `Fix 24`, …) and click-to-activate
- Dedicated **Game Fixes** page with per-game *Apply* buttons

### App Center
- 18 curated apps with category filters, favorites row, install indicator (green = on PATH)
- One-click launch through `/api/apps/launch`

### Developer & System modules
| Module | Behaviour |
|---|---|
| **OBS Studio** | WebSocket status on `:4455`, stream/record toggles, scene switcher, source list |
| **Ollama** | Real call to `localhost:11434/api/generate` with in-UI chat; simulated reply if offline |
| **Voice Control** | Whisper detection, wake word `jarvis`, phrase → action table |
| **GitHub** | `gh` / `git` detection, auth state, repo ahead/behind/dirty, dotfiles sync |
| **System Manager** | **NixOS-aware**: detects `nix` / `nixos-rebuild` / `nh`, reports `nixos-version`, generation count, booted-vs-current generation reboot flag, and the exact update command (`sudo nixos-rebuild switch --upgrade`, `nh os switch --update`, or `nix flake update && sudo nixos-rebuild switch`). Falls back to xbps / pacman / dnf / apt |
| **Niri** | Real `niri msg --json workspaces` when the compositor is running; gaming-mode focus, workspace switching and screenshots via `niri msg action` |

### Sidebar utility pages
Setup Wizard (animated terminal + progress + dry-run), Dependencies (OK / MISSING with copyable
install commands), Game Fixes, NXM Links, Non-Steam Shortcut builder, Flatpak Config, Portable
Instances, Native Plugins (SKSE/F4SE/NVSE/CET/REFramework/SMAPI…), Backend Scripts, Settings.

---

## Project layout

```
ws-control-center/
├── flake.nix                    # packages / apps / devShell / modules / overlay
├── default.nix                  # classic nix-build entry point
├── nix/
│   ├── package.nix              # Python server derivation + wrapper
│   ├── tauri.nix                # Tauri desktop derivation (Rust + GTK/WebKit)
│   ├── module.nix               # NixOS module (server + desktop.*)
│   ├── hm-module.nix            # home-manager module
│   └── ws-control-center.desktop
├── src-tauri/                   # Tauri v2 shell
│   ├── Cargo.toml               # [[bin]] ws-control-center-desktop
│   ├── Cargo.lock               # committed, 459 packages
│   ├── build.rs
│   ├── tauri.conf.json          # window, CSP, bundle targets, deb/rpm deps
│   ├── capabilities/default.json
│   ├── icons/                   # 16 sizes + .ico + .icns, from the WS logo
│   └── src/
│       ├── main.rs
│       ├── lib.rs               # setup(): spawn backend, inject API base, build window
│       └── backend.rs           # sidecar supervisor: resolve, free port, health poll, Drop
├── server.py                    # FastAPI app, all routes, CORS, App/Deps/Setup data
├── backend/
│   ├── system_monitor.py        # /proc + /sys sampler thread (no deps)
│   ├── sound.py                 # PipeWire wrapper + profiles + persistence
│   ├── games.py                 # Steam ACF / Lutris / manual scanners
│   ├── modmanager.py            # 105-game registry, mod list, deploy state
│   └── modules.py               # OBS, Ollama, Voice, GitHub, System (NixOS), Niri
├── static/                      # source frontend
│   ├── index.html               # SPA shell + all 16 views
│   ├── css/style.css            # J.A.R.V.I.S. design system
│   ├── js/app.js                # API wiring, charts, wizard, interactions
│   └── img/                     # logo, favicon, apple-touch-icon
├── dist/                        # generated by scripts/build-dist.sh (not committed)
├── scripts/
│   ├── build-dist.sh            # static/ → dist/ + /static/ prefix rewrite
│   └── test-sidecar.py          # Python mirror of the Rust spawn/health logic
├── docs/                        # ARCHITECTURE, INSTALL, NIXOS, TROUBLESHOOTING
├── run.sh
└── README.md
```

---

## API reference

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/system` | Full telemetry snapshot |
| GET | `/api/system/processes` | Top processes |
| GET | `/api/sound` | Engine, profile, devices, effects |
| POST | `/api/sound/volume` `{value}` | Set master volume |
| POST | `/api/sound/mute` `{muted}` | Mute / unmute |
| POST | `/api/sound/profile` `{profile}` | Activate profile |
| POST | `/api/sound/effect` `{effect}` | Toggle effect |
| POST | `/api/sound/play` `{sound}` | Play a sound |
| GET | `/api/games` | Merged library |
| POST | `/api/games/launch` `{id, command?}` | Launch game |
| GET | `/api/mods` | Mod list, stats, deploy, registry |
| POST | `/api/mods/toggle` `{id}` | Enable/disable |
| POST | `/api/mods/reorder` `{id, direction}` | Move in load order |
| POST | `/api/mods/deploy-method` `{method}` | symlink / hardlink / vfs |
| POST | `/api/mods/deploy` · `/restore` | Deploy or restore |
| POST | `/api/mods/game` `{name}` | Set active game |
| GET | `/api/modules` | All six module statuses |
| POST | `/api/obs/action` `{action, value?}` | stream / record / scene |
| POST | `/api/ollama/chat` `{model, message}` | Local model chat |
| POST | `/api/voice/action` `{action}` | Voice control |
| POST | `/api/github/action` `{action, repo?}` | GitHub sync |
| POST | `/api/systemmanager/action` `{action}` | `update` / `gc` / `reboot` → returns the command |
| POST | `/api/niri/action` `{action, value?}` | Real `niri msg action` calls |
| GET | `/api/apps` · POST `/api/apps/launch` | App Center |
| GET | `/api/dependencies` · `/api/setup` · `/api/health` | Utilities |

---

## Status: what is real, and what is not

Short answer: **the dashboard is real, the plumbing is real, several of the "action" buttons are
not yet wired to the underlying tool.** Everything below is verified by reading the code, not by
optimism.

### Genuinely live

| Feature | How it works |
|---|---|
| CPU / per-core / load / memory / swap | `/proc/stat`, `/proc/meminfo`, 1 s sampler thread |
| Disk, network rates, uptime | `/proc/diskstats`, `/proc/net/dev`, `/proc/uptime` |
| Temperatures | `/sys/class/hwmon/*/temp*_input` (empty list if no hwmon exposed) |
| Process list | `/proc/<pid>/{stat,status}` walk, normalised CPU% |
| Host info | `/etc/os-release`, `/proc/cpuinfo`, `uname` |
| Sound state + profiles + effects | Persisted JSON in `~/.config/ws-control-center/`; `wpctl`/`pactl` invoked when present |
| Steam library scan | `libraryfolders.vdf` + `appmanifest_*.acf` parsing |
| Lutris library scan | `~/.local/share/lutris/pga.db` via `sqlite3` |
| Mod list, toggles, load order, deploy method | Persisted JSON, real reordering logic |
| App Center launch | `subprocess.Popen` of the real command |
| Dependency detection | `shutil.which` per tool, real OK/MISSING |
| Ollama chat | Real HTTP POST to `127.0.0.1:11434/api/generate` |
| System Manager | Real `nixos-version`, generation count, service list, booted-vs-current generation |
| Niri workspaces / actions | Real `niri msg --json workspaces` and `niri msg action …` |
| OBS status | Real TCP probe of port 4455 |
| Desktop window + backend lifecycle | Real Tauri v2 shell; spawn, health poll, port injection, kill on exit |

### Simulated or stub — be aware

| Feature | Reality |
|---|---|
| OBS stream/record/scene **actions** | Status probe is real; the toggles only mutate local state (no `obs-websocket` client) |
| Voice Control | Detection only. No Whisper process is started, no microphone is opened |
| GitHub dotfiles sync | `gh`/`git` are detected and repo state is read; **sync does not push** |
| System update / GC / reboot | Returns the correct command for your distro but **never executes it** (the web server has no sudo) |
| Mod deploy / restore | Updates `deploy.json` and reports success — it does **not** create symlinks/hardlinks or run USVFS |
| LOOT sort | Not implemented; button is cosmetic |
| Game "Apply Fix" | Records the fix tag; no protontricks/winetricks commands are run |
| Setup Wizard | Animated output driven by a scripted timeline; installs nothing |
| Dependencies "Install" | Copyable command + toast; does not invoke a package manager |
| NXM Links, Non-Steam Shortcut, Flatpak Config, Portable Instances, Native Plugins, Backend Scripts | Static demo data / form scaffolding — no backend effect |
| Steam launch | Real `xdg-open steam://rungameid/…`; non-Steam entries need a `command` |
| `updates_available` | `null` on NixOS (there is no cheap honest count) — the UI says "check in terminal" |

The **SIM** pill in the UI is accurate: it appears exactly when the backing binary is absent.

---

## Relationship to the existing scripts

The original files remain the source of truth for behaviour and were ported, not replaced:

- `game-launcher` (Python) → `backend/games.py`
- `game-launcher.sh` → Steam scanning logic in `backend/games.py`
- `jarvis-manager.sh` → sound profiles + effects in `backend/sound.py`
- `sound-system` / `jarvis` (Nix wrappers) → invoked when present, simulated otherwise
- `jarvis-menu` → the sidebar navigation model
- `jarvis-ai.sh` / `jarvis-ai-aliases.sh` → listed on the Backend Scripts page; Ollama chat is the
  local-model successor to the Gemini helpers

State written by the new app lives in `~/.config/ws-control-center/` (`mods.json`, `deploy.json`,
`sound-state.json`) and never touches your existing configs. The desktop shell's own log lives in
`~/.local/state/ws-control-center/backend.log`.

---

## Notes on "simulated" state

Any module showing a violet **SIM** pill means the underlying binary was not found on `PATH`
(`wpctl`, `obs`, `ollama`, `niri`, `gh`, `whisper`). The UI still works and persists state locally
so you can configure everything before installing the real tool. On your NixOS + Niri machine these
flip to **LIVE** automatically — and if you use the NixOS module, `extraPackages` is the clean way to
guarantee they are on the service's `PATH`.

Built for Matthew / WehttamSnaps · J.A.R.V.I.S. v3.0
