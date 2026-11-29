# NixOS

WS Control Center is a flake. Everything below assumes flakes are enabled:

```nix
# configuration.nix
nix.settings.experimental-features = [ "nix-command" "flakes" ];
```

---

## 1. Try it without installing

```bash
nix run github:Crowdrocker/ws-control-center
```

That opens the native Tauri window. For the browser server instead:

```bash
nix run github:Crowdrocker/ws-control-center#ws-control-center
# → http://127.0.0.1:8787
```

From a local checkout, `nix run .#` and `nix run .#ws-control-center` work the same way.

> The first `nix run` on a fresh machine builds WebKitGTK-dependent crates. Expect 5–15 minutes and
> roughly 2 GB of store growth. Subsequent runs are instant.

---

## 2. Install into your profile

```bash
# desktop window
nix profile install github:Crowdrocker/ws-control-center#ws-control-center-desktop

# browser server (optional, and also the desktop app's backend)
nix profile install github:Crowdrocker/ws-control-center#ws-control-center
```

Both install a `.desktop` entry and hicolor icons, so the app shows up in fuzzel, rofi, walker,
wofi, and any XDG-compliant launcher.

```bash
nix profile list | grep ws-control-center
nix profile remove ws-control-center-desktop
```

---

## 3. NixOS module

Add the flake as an input and import the module.

```nix
# flake.nix (your system flake)
{
  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    ws-control-center.url = "github:Crowdrocker/ws-control-center";
  };

  outputs = { self, nixpkgs, ws-control-center, ... }: {
    nixosConfigurations.yourhost = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        ws-control-center.nixosModules.default
        ./configuration.nix
      ];
    };
  };
}
```

```nix
# configuration.nix
{ pkgs, ... }: {
  services.ws-control-center = {
    # Native window in the app launcher (recommended)
    desktop.enable = true;

    # Optional: also run the browser server as a systemd user service
    enable = true;
    port = 8787;
    host = "127.0.0.1";

    # Put optional tooling on the service PATH so modules flip from SIM to LIVE
    extraPackages = with pkgs; [
      obs-studio
      ollama
      gh
      niri
      pipewire        # wpctl
      wireplumber
      steam
      lutris
      protontricks
      winetricks
      mangohud
      gamemode
    ];

    environment = {
      OLLAMA_HOST = "127.0.0.1:11434";
    };
  };
}
```

### Options

| Option | Type | Default | Meaning |
|---|---|---|---|
| `enable` | bool | `false` | Run the browser server as a systemd **user** service |
| `desktop.enable` | bool | `false` | Install the native Tauri window + desktop entry |
| `package` | package | flake's `ws-control-center` | Backend package for the service |
| `desktop.package` | package | flake's `ws-control-center-desktop` | Tauri package to install |
| `host` | str | `"127.0.0.1"` | Bind address for the service |
| `port` | port | `8787` | Bind port for the service |
| `openFirewall` | bool | `false` | Open `port` in the firewall |
| `autoStart` | bool | `true` | Start the service with the graphical session |
| `extraPackages` | [package] | `[]` | Extra binaries on the service `PATH` |
| `environment` | attrs | `{}` | Extra environment variables |

`desktop.enable` and `enable` are independent. The window starts its own backend on a random free
port, so you do **not** need `enable = true` to use the window. Set both only if you want the window
*and* a persistent browser endpoint.

### What the module sets up

```ini
[Unit]
Description=WS Control Center — desktop control dashboard
After=graphical-session.target pipewire.service wireplumber.service
PartOf=graphical-session.target
Wants=pipewire.service

[Service]
Type=simple
ExecStart=/nix/store/…-ws-control-center-1.0.0/bin/ws-control-center
Restart=on-failure
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=false

[Install]
WantedBy=default.target
```

`ProtectHome=false` is required: the app reads `~/.steam`, `~/.local/share/lutris` and
`~/.config/ws-control-center`.

---

## 4. Home Manager module

Usually the better fit for a single-user Niri desktop.

```nix
{
  inputs.ws-control-center.url = "github:Crowdrocker/ws-control-center";

  outputs = { self, nixpkgs, home-manager, ws-control-center, ... }: {
    homeConfigurations.matthew = home-manager.lib.homeManagerConfiguration {
      pkgs = nixpkgs.legacyPackages.x86_64-linux;
      modules = [
        ws-control-center.homeManagerModules.default
        {
          home.username = "matthew";
          home.homeDirectory = "/home/matthew";
          home.stateVersion = "25.05";

          services.ws-control-center = {
            desktop.enable = true;   # native window + desktop entry
            enable = true;           # optional background server
            autoStart = true;
            port = 8787;
            extraPackages = with pkgs; [ obs-studio ollama gh ];
          };
        }
      ];
    };
  };
}
```

Home-manager options mirror the NixOS module, plus `desktopEntry` (default `true`) which controls
whether `xdg.desktopEntries` is populated.

---

## 5. Dev shell

```bash
nix develop
```

Provides Python + fastapi/uvicorn, `cargo`, `rustc`, `cargo-tauri`, `rustfmt`, `clippy`,
`pkg-config`, `webkitgtk_4_1`, `gtk3`, `libsoup_3`, `openssl`, `librsvg`, `nixfmt`.

```bash
./run.sh                  # web UI on :8787
./scripts/build-dist.sh   # rebuild dist/
cd src-tauri && cargo tauri dev
```

---

## 6. Overlay

```nix
{
  nixpkgs.overlays = [ ws-control-center.overlays.default ];
  environment.systemPackages = with pkgs; [
    ws-control-center
    ws-control-center-desktop
  ];
}
```

---

## 7. Flake outputs

| Output | Contents |
|---|---|
| `packages.default` | `ws-control-center-desktop` |
| `packages.ws-control-center-desktop` | Tauri window |
| `packages.ws-control-center` | Python backend / web UI |
| `apps.default` | `nix run` → desktop |
| `apps.ws-control-center` | `nix run .#ws-control-center` → server |
| `devShells.default` | Full Rust + GTK + Python toolchain |
| `nixosModules.default` | `services.ws-control-center.*` |
| `homeManagerModules.default` | `services.ws-control-center.*` |
| `overlays.default` | `pkgs.ws-control-center{,-desktop}` |
| `formatter` | `nixfmt-rfc-style` |

---

## 8. NixOS-specific notes

### `nixos-rebuild` and the System Manager card

The System Manager module detects NixOS and shows:

- `package_manager = "nix"`
- `nixos_version` from `nixos-version`
- `generations` from `nix-env --list-generations -p /nix/var/nix/profiles/system`
- `pending_reboot` by comparing `/run/current-system` with `/run/booted-system`
- the exact update command for your setup:

| Detected | Command shown |
|---|---|
| `nh` on PATH | `sudo nh os switch --update` |
| `nixos-rebuild` | `sudo nixos-rebuild switch --upgrade` |
| flake only | `nix flake update && sudo nixos-rebuild switch` |

The app **never executes these**. It has no sudo credentials and silently escalating from a web UI
would be unsafe. It prints the command and offers a copy button.

`updates_available` is `null` on NixOS — there is no cheap, honest way to count pending updates, so
the UI says "check in terminal" rather than inventing a number.

### `nix-collect-garbage`

The GC button returns `sudo nix-collect-garbage -d`. Run it yourself.

### Wayland / Niri

Tauri uses WebKitGTK, which is Wayland-native. Under Niri it behaves like any other GTK app. If the
window appears blank, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md#blank-white-window).

### PipeWire

`wpctl` comes from `pkgs.pipewire`. It is on the service `PATH` automatically because
`nix/package.nix` wraps the backend with `pipewire` and `wireplumber`. For the *desktop* app, add
them to `extraPackages` if you want the sound module to be LIVE rather than SIM.

### Steam / Lutris libraries

The module does not set `ProtectHome`, so `~/.steam` and `~/.local/share/lutris` are readable. If
you use a custom library on another filesystem, add it to `ReadWritePaths` yourself.

---

## 9. Troubleshooting Nix builds

**`error: attribute 'webkitgtk_4_1' missing`** — your nixpkgs is too old. Tauri 2 needs
`nixos-unstable` or 24.05+.

**`error: cargoHash mismatch`** — `src-tauri/Cargo.lock` changed without regenerating the hash.
`cargoLock.lockFile` is used, so this should not happen; if it does, run
`cd src-tauri && cargo update` and commit the lock.

**Build is killed (OOM)** — `rustPlatform` builds Tauri with LTO. On a 4 GB machine, add swap or
build with `--option sandbox false` and `NIX_BUILD_CORES=1`.

**`wrapGAppsHook3` errors about `GSETTINGS_SCHEMA_DIR`** — you are on an old nixpkgs using
`wrapGAppsHook`. Update nixpkgs.

**Window opens but shows SIM everywhere** — the sidecar could not start. Check
`~/.local/state/ws-control-center/backend.log`.
