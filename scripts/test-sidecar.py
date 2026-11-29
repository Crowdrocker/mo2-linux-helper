#!/usr/bin/env python3
"""Mirror of src-tauri/src/backend.rs so the spawn/health logic can be tested
without a Rust toolchain. Same steps: pick a free port, launch the packaged
binary with UVICORN_HOST/PORT, poll /api/health over a raw socket, then stop."""
import os, socket, subprocess, sys, time

BIN = sys.argv[1] if len(sys.argv) > 1 else "ws-control-center"


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def healthy(port: int) -> bool:
    try:
        s = socket.create_connection(("127.0.0.1", port), timeout=0.4)
    except OSError:
        return False
    try:
        s.settimeout(0.8)
        s.sendall(b"GET /api/health HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
        buf = s.recv(256)
        return buf[:12] in (b"HTTP/1.1 200", b"HTTP/1.0 200")
    except OSError:
        return False
    finally:
        s.close()


port = free_port()
print(f"chose free port {port}")

env = dict(os.environ, UVICORN_HOST="127.0.0.1", UVICORN_PORT=str(port),
           UVICORN_LOG_LEVEL="warning", PYTHONUNBUFFERED="1")
proc = subprocess.Popen([BIN], env=env, stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

deadline = time.time() + 30
ok = False
while time.time() < deadline:
    if healthy(port):
        ok = True
        break
    time.sleep(0.15)

print("healthy:", ok, f"after {30 - max(0, deadline - time.time()):.1f}s")
if not ok:
    proc.kill()
    print(proc.stdout.read().decode()[:2000])
    sys.exit(1)

base = f"http://127.0.0.1:{port}"
print("base_url:", base)
print("OPEN", port)
proc.kill()
proc.wait()
print("child reaped, exit", proc.returncode)
