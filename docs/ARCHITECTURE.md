# Architecture

WS Control Center ships as **two programs that talk over loopback HTTP**:

```
┌─────────────────────────────────────────────┐
│  ws-control-center-desktop  (Rust / Tauri)  │
│                                             │
│  ┌───────────────────────────────────────┐  │
│  │  WebView (WebKitGTK / WKWebView /     │  │
│  │  WebView2)                            │  │
│  │  loads index.html from dist/          │  │
│  │  window.__WS_API_BASE__ =             │  │
│  │      http://127.0.0.1:<random port>   │  │
│  └──────────────────┬────────────────────┘  │
│                     │ fetch()               │
└─────────────────────┼───────────────────────┘
                      │
        ┌─────────────▼──────────────┐
        │  ws-control-center (Python)│
        │  uvicorn + FastAPI         │
        │  bound to 127.0.0.1:<port> │
        │  reads /proc, /sys, wpctl  │
        └────────────────────────────┘
```

The native shell is deliberately thin. All the actual work — sampling `/proc`, parsing Steam
manifests, persisting mod state, calling `wpctl` — lives in the Python backend, which is the same
process the browser build uses. That means **one implementation, two front doors**, and the desktop
app inherits every fix made to the web app.

## Why a sidecar instead of a pure-Rust rewrite

Rewriting ~1 500 lines of `/proc` parsing, ACF/VDF parsing, SQLite access and PipeWire shell-outs in
Rust would be a large, risky change with no user-visible benefit. The sidecar pattern is what Tauri
is designed for, and it keeps the backend independently testable (`curl`, `pytest`, plain `uvicorn`)
and independently runnable (headless server, SSH tunnel, browser on another machine).

## Startup sequence

1. `Backend::resolve()` finds the backend executable, in order:
   - `$WSCC_BACKEND_BIN` (set by the Nix wrapper)
   - `ws-control-center` on `PATH` (the packaged launcher)
   - `python3 -m uvicorn server:app` from a source checkout (`cargo tauri dev`)
2. `Backend::free_port()` binds `127.0.0.1:0`, reads the kernel-assigned port, and releases it.
3. The child is spawned with `UVICORN_HOST=127.0.0.1`, `UVICORN_PORT=<port>`,
   `UVICORN_LOG_LEVEL=warning`. Its stdout/stderr go to
   `$XDG_STATE_HOME/ws-control-center/backend.log` (default `~/.local/state/...`).
4. The shell polls `GET /api/health` over a raw socket every 150 ms for up to 30 s.
5. On success, the window is created with an initialisation script that sets
   `window.__WS_API_BASE__`, then loads `index.html`.
6. On timeout the child is killed and the app exits with an error.

The window is created **programmatically** rather than from `tauri.conf.json` (`"windows": []`)
precisely so the port is known before the first script runs. There is no race where the page loads
before it knows where the API is.

## Shutdown

`Backend` implements `Drop`: closing the last window drops the managed state, which kills and reaps
the child. No orphaned `uvicorn` processes.

## Ports and CORS

The backend binds loopback only. Because the webview's origin is `tauri://localhost` (Linux/macOS)
or `http://tauri.localhost` (Windows), the API is cross-origin from the page's point of view, so
`server.py` installs a `CORSMiddleware` with a strict regex:

```
^(tauri://localhost|https?://tauri\.localhost|https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?)$
```

A random web page cannot read the API, even if it guesses the port. There are no credentials or
cookies involved, so `allow_credentials=False`.

## Content Security Policy

`tauri.conf.json` pins a CSP that allows exactly what the UI needs:

| Directive | Allows |
|---|---|
| `script-src` | `'self'` only — no inline scripts, no CDN |
| `style-src` | `'self'`, inline styles (the UI sets `style=` attributes), Google Fonts CSS |
| `font-src` | `'self'`, `data:`, `fonts.gstatic.com` |
| `img-src` | `'self'`, `data:`, `blob:`, the three Steam CDN hosts |
| `connect-src` | `'self'`, `ipc:`, `http://127.0.0.1:*`, `http://localhost:*` |

The Google Fonts entries are the only external dependency. If you are offline the UI falls back to
the system sans/mono stack declared in `style.css` — nothing breaks.

## Frontend bundle

`static/` is the source of truth. `scripts/build-dist.sh` copies it to `dist/` and rewrites
`/static/...` to root-relative paths, because uvicorn serves assets under `/static/` while Tauri
serves the whole bundle at the root. `dist/` is generated and git-ignored; it is rebuilt by
`beforeBuildCommand` and by `preBuild` in `nix/tauri.nix`.

## State on disk

| Path | Written by | Contents |
|---|---|---|
| `~/.config/ws-control-center/sound-state.json` | `backend/sound.py` | profile, volume, mute, effect toggles |
| `~/.config/ws-control-center/mods.json` | `backend/modmanager.py` | mod list, enabled flags, order |
| `~/.config/ws-control-center/deploy.json` | `backend/modmanager.py` | deploy method, last deploy, profile |
| `~/.local/state/ws-control-center/backend.log` | Tauri shell | child process output |

Nothing else is touched. Your existing J.A.R.V.I.S. / MO2 / Steam configs are read, never rewritten.

## Environment variables

| Variable | Read by | Meaning |
|---|---|---|
| `WSCC_BACKEND_BIN` | Rust shell | Path to the backend executable |
| `UVICORN_HOST` | backend | Bind address (default `0.0.0.0` for `run.sh`, `127.0.0.1` for the shell) |
| `UVICORN_PORT` | backend | Bind port (default `8787`) |
| `UVICORN_LOG_LEVEL` | backend | uvicorn verbosity |
| `PORT` | `run.sh` | Fallback port when `UVICORN_PORT` is unset |
| `OLLAMA_HOST` | `backend/modules.py` | Ollama endpoint, default `127.0.0.1:11434` |

## Module detection and graceful degradation

Every module probes for its tool with `shutil.which()` at request time. If the tool is missing, the
module returns a **simulated** payload and the UI shows a violet `SIM` pill. This is why the app is
fully explorable on a machine with no PipeWire, no OBS and no Ollama. See the "what is real" table in
the README for the exact split.

## Adding a module

1. Write a `*_status()` / `*_action()` pair in `backend/modules.py` (or a new `backend/<name>.py`).
2. Add a Pydantic request model and two routes in `server.py`.
3. Add a `<section class="view" data-view="...">` in `static/index.html`, a `VIEW_META` entry and a
   `case` in `loadView()` in `static/js/app.js`.
4. Re-run `scripts/build-dist.sh` so the desktop bundle picks it up.
