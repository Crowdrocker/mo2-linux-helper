# Troubleshooting

WS Control Center is two processes wearing one window. The Tauri shell
(`ws-control-center-desktop`) starts, picks a free localhost port, launches the
Python backend (`ws-control-center`, a uvicorn server), waits for
`/api/health` to answer, and only then opens the webview. Almost every problem
you can hit is one of those two halves failing to meet.

Because of that, the first question is always the same: **is the backend
running?** The fastest way to answer it is to look at the log file.

```bash
cat "${XDG_STATE_HOME:-$HOME/.local/state}/ws-control-center/backend.log"
```

That file is truncated and rewritten on every launch, so it always describes the
*current* run. If it is missing entirely, the shell never got as far as spawning
the backend — jump to [Backend binary not found](#backend-binary-not-found).
If it is present but empty, the backend started and printed nothing (normal —
the shell sets `UVICORN_LOG_LEVEL=warning`), which means the backend is fine and
the problem is in the window. If it contains a Python traceback, that traceback
is your answer.

Two environment variables are worth knowing before you read further:

| Variable | Read by | Effect |
| --- | --- | --- |
| `WSCC_BACKEND_BIN` | Tauri shell | Absolute path to the backend executable. Set automatically by the Nix wrapper; set it by hand for a source build. |
| `WSCC_BACKEND_LOG` | Tauri shell | Overrides the log path above when you want the log somewhere easier to find. |

---

## Blank white window

<a id="blank-white-window"></a>

The window frame appears, the title bar says "WS Control Center", and the
content area is pure white and stays that way. This is the single most common
report and it has three distinct causes. Work through them in order.

**1. The frontend bundle was never built.** The webview loads `index.html` from
`dist/`, which is generated, not committed. If `dist/` is missing or stale the
webview has nothing to render. Rebuild it:

```bash
cd ws-control-center
bash scripts/build-dist.sh
ls dist            # expect index.html, css/, js/, img/
```

You should see seven files. If `dist/index.html` still contains `/static/`
paths, the rewrite step did not run and the page will load with no CSS and no
JavaScript — which looks exactly like a blank window.

**2. The API base was not injected.** When uvicorn serves the UI, the page and
the API share an origin and `API_BASE` is the empty string. Inside Tauri the page
loads from `tauri://localhost` and the API lives at `http://127.0.0.1:<port>`, so
the shell injects `window.__WS_API_BASE__` before any script runs. If that
injection is missing, every `fetch` goes to `tauri://localhost/api/...`, fails,
and the UI's error path leaves the panels empty. Open the webview inspector
(right-click → Inspect, or `Ctrl+Shift+I`) and check the console for
`Failed to fetch` or a CSP violation mentioning `connect-src`. Confirm the
injection by typing `window.__WS_API_BASE__` into the console — it should print
a URL, not `undefined`.

**3. WebKitGTK cannot render.** On some GPU/driver combinations — notably
proprietary NVIDIA drivers and a few older Intel iGPUs under Wayland — WebKit's
DMA-BUF renderer fails and the compositor is left with an unpainted surface.
Disable the two features that cause it:

```bash
WEBKIT_DISABLE_DMABUF_RENDERER=1 ws-control-center-desktop
# if that is not enough, also:
WEBKIT_DISABLE_COMPOSITING_MODE=1 ws-control-center-desktop
```

If one of those fixes it, make it permanent rather than typing it every time. On
NixOS the clean way is a session variable:

```nix
environment.sessionVariables = {
  WEBKIT_DISABLE_DMABUF_RENDERER = "1";
};
```

Or, more surgically, wrap only this app:

```nix
environment.systemPackages = [
  (pkgs.symlinkJoin {
    name = "ws-control-center-desktop-wrapped";
    paths = [ pkgs.ws-control-center-desktop ];
    buildInputs = [ pkgs.makeWrapper ];
    postBuild = ''
      wrapProgram $out/bin/ws-control-center-desktop \
        --set WEBKIT_DISABLE_DMABUF_RENDERER 1
    '';
  })
];
```

A fourth, rarer cause: the window opened before the backend was ready because
the machine is very slow on a cold Nix store. The shell waits 30 seconds for
`/api/health`; if your machine needs longer, the window will show the UI but
every panel will read `SIM`. That is the next section.

---

## Every panel says "SIM"

<a id="every-panel-says-sim"></a>

`SIM` is the UI's honest fallback. When a `fetch` to the backend fails, the
frontend renders a simulated dataset instead of an empty screen, and marks it.
So `SIM` everywhere means one thing: **the webview cannot reach the backend.**

Check, in this order:

1. **Is the backend process alive?** In another terminal:
   `pgrep -af ws-control-center`. You should see the Python process with
   `uvicorn server:app` in its command line. If it is not there, it crashed —
   read `backend.log`.
2. **Is it listening?** The port is chosen at runtime, so find it:
   `ss -ltnp | grep uvicorn`. Then `curl http://127.0.0.1:<port>/api/health`
   should return `{"status":"ok",...}`. If curl works but the UI still says
   `SIM`, the problem is CORS or CSP, not the backend.
3. **CORS.** The backend only accepts browser origins matching
   `tauri://localhost`, `http(s)://tauri.localhost`, and
   `localhost`/`127.0.0.1`/`[::1]` with any port. If you changed the Tauri
   `identifier` or are loading the UI from a custom scheme, the preflight will
   be rejected and you will see a CORS error in the console. The regex lives in
   `server.py` next to `CORSMiddleware`; extend it deliberately.
4. **CSP.** `tauri.conf.json` sets `connect-src 'self' ipc: http://ipc.localhost
   http://127.0.0.1:* http://localhost:* ws://127.0.0.1:*`. A backend on a
   non-localhost host is blocked by design. If you genuinely need one, add it to
   `connect-src` — but think about it first, because that directive is what stops
   a compromised page from phoning home.

A quick way to tell CORS/CSP apart from "backend dead": the browser console
prints a CORS message for the former and a `Refused to connect ... violates
Content Security Policy` message for the latter. Neither appears if the process
simply is not running.

---

## Backend binary not found

<a id="backend-binary-not-found"></a>

The shell exits immediately, or the window never appears, and the terminal
prints:

```
could not find the ws-control-center backend binary. Install the package, or set WSCC_BACKEND_BIN to its path.
```

The shell resolves the backend in three steps and stops at the first hit:

1. `$WSCC_BACKEND_BIN`, if set and pointing at a file.
2. `ws-control-center` somewhere on `PATH`.
3. `python3 -m uvicorn server:app` run from the directory containing the
   executable — the "I am running this straight out of a git checkout" case.

So the fix depends on how you installed:

| Situation | Fix |
| --- | --- |
| Nix package | The wrapper sets `WSCC_BACKEND_BIN` for you. If it is missing, the wrapper was stripped — reinstall, or `nix build .#ws-control-center-desktop` and run `result/bin/ws-control-center-desktop`. |
| Source build, `cargo tauri build` | Run from the repo root, or export `WSCC_BACKEND_BIN=$PWD/run.sh`. |
| Source build, running the binary elsewhere | `export WSCC_BACKEND_BIN=/abs/path/to/run.sh`. |
| AppImage | The AppImage bundles the Python sources but not a Python interpreter. Install `python3` + `python3-fastapi` + `python3-uvicorn`, or use the Nix/deb/rpm build. |

Verify the path you set is executable and actually starts:

```bash
"$WSCC_BACKEND_BIN" &        # should print "◈ WS Control Center → http://..."
curl http://127.0.0.1:8787/api/health
kill %1
```

Note the binary-name split, because it trips people up: `ws-control-center` is
the **Python backend launcher**; `ws-control-center-desktop` is the **Tauri
window**. They are deliberately different so that neither shadows the other on
`PATH`.

---

## Port conflicts and "address already in use"

The shell asks the kernel for a free port (`bind` to `127.0.0.1:0`) and passes
it to uvicorn as `UVICORN_PORT`, so two instances should never collide. If you
see `[Errno 98] address already in use` in `backend.log`, one of these is true:

- You launched the backend by hand on the fixed default `8787` *and* the desktop
  app also started one. Kill the manual one.
- A stale backend from a crashed shell is still holding a port. The shell kills
  its child in `Drop`, but `SIGKILL` on the shell itself skips that. Clean up:
  `pkill -f "uvicorn server:app"`.
- Something else on the machine is bound to the port the kernel handed out
  (rare, but possible with a tight ephemeral range). Just relaunch; you will get
  a different port.

The single-instance plugin normally prevents a second window entirely: launching
the app again focuses the existing window instead of starting a second backend.
If you *want* two instances, that is not supported — the second launch will
always defer to the first.

---

## The window opens, then closes instantly

A crash during `setup()` propagates out of `run()` and the process exits. Run it
from a terminal so you can see the message:

```bash
ws-control-center-desktop 2>&1 | tee /tmp/wscc.log
```

The three usual suspects are all backend-related and all covered above:
`NotFound` (no binary), `NoPort` (could not bind), and `Timeout` (backend never
answered `/api/health` within 30 s — the message names the log file). A
`Timeout` on a machine that is otherwise fine almost always means the backend
started but crashed on import; the traceback will be the last thing in
`backend.log`.

---

## WebKitGTK / GTK errors at startup

```
error while loading shared libraries: libwebkit2gtk-4.1.so.0
```

The webview runtime is missing. It is a hard dependency, not bundled:

| Distro | Package |
| --- | --- |
| Debian / Ubuntu | `libwebkit2gtk-4.1-0 libgtk-3-0` |
| Fedora | `webkit2gtk4.1 gtk3` |
| Arch | `webkit2gtk-4.1 gtk3` |
| openSUSE | `webkit2gtk3-soup2` is **wrong** — you need the 4.1/GTK3 build: `libwebkit2gtk-4_1-0` |

Ubuntu 22.04 ships WebKitGTK 4.0, not 4.1. Tauri v2 needs 4.1, so on 22.04 you
must either use the Nix package, the AppImage, or upgrade to 24.04. This is a
real, common wall and no amount of rebuilding fixes it.

If the app starts but fonts look wrong or menus are unthemed on NixOS, the
wrapper's `XDG_DATA_DIRS` prefix is what supplies GTK's schemas; a manual
`cargo run` without the wrapper will look unthemed. That is expected.

---

## Wayland and Niri

WS Control Center targets Wayland first — the System Manager and the Niri module
call `niri msg` directly. On a Niri session:

- **`niri msg` fails with "failed to connect to the niri socket".** The app was
  started from a context without `NIRI_SOCKET` in its environment (a systemd
  user unit, a desktop launcher that scrubbed the environment, or an SSH
  session). Launch it from a terminal inside the session, or export the socket
  path in the unit.
- **The Niri panel shows `SIM` while everything else is live.** `niri msg
  --json workspaces` returned non-zero. Run it by hand to see why; the module
  degrades to simulated data rather than erroring out.
- **Window does not tile or resize properly.** Set a floating rule for it, or
  leave it tiled — the layout is responsive down to 1040×700, which is the
  minimum the shell enforces.
- **Blurry text on a HiDPI display.** WebKitGTK under Niri sometimes ignores
  fractional scaling. `WINIT_X11_SCALE_FACTOR` does not apply on Wayland; use
  `GDK_SCALE=2` as a blunt instrument, or set a per-output scale in Niri.

On X11 the app works but the Niri module will correctly report that Niri is not
running.

---

## Sound module

`wpctl: command not found` means PipeWire's CLI is not installed. The sound
module shells out to `wpctl` for volume, mute and sink selection:

```bash
# NixOS
environment.systemPackages = [ pkgs.wireplumber ];
# Debian/Ubuntu
sudo apt install wireplumber
# Arch
sudo pacman -S wireplumber
```

If `wpctl` exists but the module shows no sinks, you are probably on PulseAudio
rather than PipeWire. The module does not fall back — it reports simulated
devices. Switching to PipeWire is the fix; see your distro's wiki.

Volume changes that appear to do nothing: check the *default* sink, not the
first sink in the list. `wpctl status` shows which one carries the asterisk.

---

## Games, Steam and MO2

**Steam library not detected.** The game center looks for
`~/.steam/steam/steamapps` and the paths listed in `libraryfolders.vdf`. Flatpak
Steam lives under
`~/.var/app/com.valvesoftware.Steam/.local/share/Steam` and is **not** scanned
by default. If you use Flatpak Steam, the game list will be short or empty.

**Proton games do not launch.** Launching goes through `steam -applaunch <id>`.
If `steam` is not on `PATH` (Flatpak again), the launch silently no-ops. Install
the native client or add a shim.

**MO2 says the game is unsupported.** The 105-game table is a static mapping of
game name → MO2 plugin id. A game that is not in the table cannot be managed;
that is a data limitation, not a bug. Patches adding entries are welcome.

**Deploy/restore does nothing.** MO2 deployment requires a real MO2 install with
a configured instance. The module writes to the instance's `modlist.txt` and
`plugins.txt`; if those files do not exist it reports success without changing
anything. Point it at an existing instance first.

---

## Ollama and voice control

`Ollama unreachable` means nothing is listening on `127.0.0.1:11434`. Start the
service (`systemctl --user start ollama`, or `ollama serve`) and pull at least
one model (`ollama pull llama3.2`). The module lists whatever models you have;
an empty list with a reachable server means you have pulled none.

Voice control needs a microphone the browser will expose. In the Tauri webview
the permission prompt is handled by WebKitGTK, and on some distros the
`MediaRecorder` API is unavailable in the embedded webview even though it works
in Firefox. If the mic button does nothing, check the console for
`navigator.mediaDevices is undefined` — that is a WebKitGTK limitation, not a
configuration error, and the honest answer is to use the browser build for voice.

---

## Clipboard, notifications and other web APIs

`navigator.clipboard` requires a secure context. `tauri://localhost` and
`http://localhost` both qualify; a bare `http://192.168.x.x:8787` does **not**,
which is why the copy-to-clipboard buttons on the Dependencies page work in the
desktop app and in localhost but fail when you open the UI over the LAN. The
buttons fall back to a "select the text manually" hint rather than pretending to
have copied.

---

## AppImage will not start

```
dlopen(): error loading libfuse.so.2
```

AppImages need FUSE 2. Either install it (`libfuse2` on Debian/Ubuntu,
`fuse2` on Arch) or run the AppImage with extraction, which needs no FUSE at all:

```bash
./WS-Control-Center_1.0.0_amd64.AppImage --appimage-extract
./squashfs-root/AppRun
```

Remember the Python caveat from
[Backend binary not found](#backend-binary-not-found): the AppImage carries the
Python sources but expects a system `python3` with FastAPI and uvicorn available.

---

## Nix build failures

**`error: attribute 'webkitgtk_4_1' missing`.** Your `nixpkgs` is older than the
attribute. The flake pins `nixos-unstable`; if you are overriding the input with
a stable release, 4.1 may not exist there. Use the flake's own input.

**Out of memory during the Rust build.** WebKit bindings plus 459 crates is a
heavy compile. Cap parallelism:

```bash
nix build .#ws-control-center-desktop --cores 2 --max-jobs 1
```

and make sure you have swap. A machine with 8 GB and no swap will OOM on the
`webkit2gtk-sys` crate.

**`cargoHash` mismatch after touching `Cargo.lock`.** Expected — the vendor hash
is derived from the lockfile. Recompute it with the hash Nix prints in the error,
or `nix-prefetch` the vendored sources, and update `nix/tauri.nix`.

**The build succeeds but the app cannot find the backend.** The `postFixup`
wrapper sets `WSCC_BACKEND_BIN` to the Python package's launcher. If you built
only `.#ws-control-center-desktop` without its dependency being realised, the
path exists but the target does not. Build the default package, which pulls both.

**`nix run` opens nothing.** `nix run` defaults to the *desktop* app now. If you
wanted the server, be explicit: `nix run .#ws-control-center`.

---

## Still stuck

Collect this and it will usually be enough to diagnose anything:

```bash
echo "--- versions ---"
uname -a
nixos-version 2>/dev/null || head -3 /etc/os-release
echo "--- session ---"
echo "XDG_SESSION_TYPE=$XDG_SESSION_TYPE  WAYLAND_DISPLAY=$WAYLAND_DISPLAY"
echo "--- processes ---"
pgrep -af "ws-control-center|uvicorn"
echo "--- listening ---"
ss -ltnp | grep -E "uvicorn|8787" || true
echo "--- log ---"
cat "${XDG_STATE_HOME:-$HOME/.local/state}/ws-control-center/backend.log" 2>/dev/null || echo "(no log)"
```

Open an issue at <https://github.com/Crowdrocker/ws-control-center/issues> with
that output and a one-line description of what you expected to happen.
