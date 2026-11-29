# Install

Two things can be installed, and they are independent:

| Target | Binary | What you get |
|---|---|---|
| **Desktop app** | `ws-control-center-desktop` | A native window (Tauri v2). Starts its own backend. |
| **Server / web UI** | `ws-control-center` | FastAPI server you open in any browser. Also the desktop app's backend. |

Installing the desktop app alone is enough for normal use. Installing the server alone gives you a
headless dashboard you can reach from a browser or an SSH tunnel.

---

## NixOS / Nix

See **[NIXOS.md](NIXOS.md)** for the full guide (flake, module, home-manager, devshell, GC,
`nh`, remote builders). The short version:

```bash
nix run github:Crowdrocker/ws-control-center            # desktop window
nix run github:Crowdrocker/ws-control-center#ws-control-center   # browser server
```

---

## Arch / Manjaro / EndeavourOS

The desktop app needs WebKitGTK 4.1 and GTK 3:

```bash
sudo pacman -S --needed base-devel webkit2gtk-4.1 gtk3 libsoup3 openssl \
                          librsvg pkgconf python python-pip
```

Then either build from source (below) or install the server only:

```bash
python -m venv ~/.local/share/wscc && ~/.local/share/wscc/bin/pip install fastapi uvicorn
```

---

## Debian / Ubuntu / Pop!_OS

```bash
sudo apt update
sudo apt install -y build-essential pkg-config libwebkit2gtk-4.1-dev libgtk-3-dev \
                    libsoup-3.0-dev libssl-dev librsvg2-dev python3 python3-venv \
                    curl file
```

On Ubuntu 22.04 the package is `libwebkit2gtk-4.0-dev`; Tauri 2 wants 4.1, so prefer 24.04+ or use
the AppImage.

---

## Fedora

```bash
sudo dnf install -y @development-tools webkit2gtk4.1-devel gtk3-devel libsoup3-devel \
                    openssl-devel librsvg2-devel pkgconf-pkg-config python3 python3-pip
```

---

## Any distro — AppImage

Download `WS Control Center_1.0.0_amd64.AppImage`, then:

```bash
chmod +x "WS Control Center_1.0.0_amd64.AppImage"
./"WS Control Center_1.0.0_amd64.AppImage"
```

The AppImage bundles the webview? **No** — Tauri AppImages still use the system WebKitGTK. If it
fails to start, install `webkit2gtk-4.1` / `libwebkit2gtk-4.1-0` for your distro.

---

## Build from source

### 1. Prerequisites

- Rust 1.77+ (`rustup` recommended)
- Node is **not** required — the frontend is plain HTML/CSS/JS, no bundler
- The GTK/WebKit dev packages listed above
- Python 3.10+ with `fastapi` and `uvicorn`

### 2. Get the code

```bash
git clone https://github.com/Crowdrocker/ws-control-center.git
cd ws-control-center
```

### 3. Build the frontend bundle

```bash
./scripts/build-dist.sh          # static/ -> dist/
```

### 4. Build the desktop app

```bash
cd src-tauri
cargo install tauri-cli --version "^2" --locked   # once
cargo tauri build
```

Artifacts land in `src-tauri/target/release/bundle/`:

```
deb/WS Control Center_1.0.0_amd64.deb
rpm/WS Control Center-1.0.0-1.x86_64.rpm
appimage/WS Control Center_1.0.0_amd64.AppImage
```

The raw binary is `src-tauri/target/release/ws-control-center-desktop`.

### 5. Make the backend discoverable

The shell looks for `ws-control-center` on `PATH`. Either install the Python package:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install fastapi uvicorn
```

…and point the shell at it:

```bash
export WSCC_BACKEND_BIN="$PWD/run.sh"
./src-tauri/target/release/ws-control-center-desktop
```

### 6. Development mode (hot reload)

```bash
./scripts/build-dist.sh
cd src-tauri && cargo tauri dev
```

`cargo tauri dev` rebuilds the Rust side on change. The frontend is loaded from `dist/`, so re-run
`build-dist.sh` (or use `npx serve static` with `devUrl`) after editing `static/`.

---

## Windows

Tauri uses WebView2, which ships with Windows 10/11. Build with:

```powershell
rustup default stable
cd src-tauri
cargo tauri build
```

You still need the Python backend. Install Python 3.11+, then:

```powershell
pip install fastapi uvicorn
$env:WSCC_BACKEND_BIN = "C:\path\to\ws-control-center\run.sh"   # or a .bat wrapper
```

Note: the sound, game-scan and system-manager modules are Linux-specific. On Windows they report
`SIM` and the dashboard's telemetry falls back to simulated values. The UI is fully explorable.

## macOS

```bash
brew install python@3.12
xcode-select --install
cd src-tauri && cargo tauri build
```

Same caveat as Windows: the Linux-only modules degrade to `SIM`.

---

## Verifying the install

```bash
# desktop
ws-control-center-desktop

# server
ws-control-center            # then open http://127.0.0.1:8787
curl -s http://127.0.0.1:8787/api/health
# {"status":"ok","version":"2.0.0"}
```

If the window opens but every panel says `SIM`, the backend is not running — see
[TROUBLESHOOTING.md](TROUBLESHOOTING.md).
