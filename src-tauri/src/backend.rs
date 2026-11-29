//! Supervises the Python backend that powers the dashboard.
//!
//! The Tauri shell is a native window; the actual control logic lives in the
//! FastAPI server that already ships with this project. Rather than rewrite
//! ~1500 lines of Python in Rust, we launch it as a child process on a free
//! loopback port, wait until `/api/health` answers, and point the webview at
//! it. When the window closes the child is killed.

use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

#[derive(Debug, thiserror::Error)]
pub enum BackendError {
    #[error("could not find the ws-control-center backend binary. Install the package, or set WSCC_BACKEND_BIN to its path.")]
    NotFound,
    #[error("could not find a free TCP port on 127.0.0.1")]
    NoPort,
    #[error("failed to launch backend: {0}")]
    Spawn(#[from] std::io::Error),
    #[error("backend did not become healthy within {0}s (see WSCC_BACKEND_LOG)")]
    Timeout(u64),
}

pub struct Backend {
    child: Child,
    pub port: u16,
    pub base_url: String,
}

impl Backend {
    /// Locate the backend executable.
    ///
    /// Resolution order:
    ///   1. `WSCC_BACKEND_BIN` — explicit override, used by the Nix wrapper.
    ///   2. `ws-control-center` on `PATH` — the packaged launcher.
    ///   3. A `server.py` next to the executable — `cargo tauri dev` from a
    ///      source checkout, run through the ambient `python3`.
    fn resolve() -> Result<Command, BackendError> {
        if let Ok(bin) = std::env::var("WSCC_BACKEND_BIN") {
            if !bin.trim().is_empty() {
                return Ok(Command::new(bin));
            }
        }

        if let Some(path) = which("ws-control-center") {
            return Ok(Command::new(path));
        }

        if let Ok(exe) = std::env::current_exe() {
            for dir in exe.ancestors().skip(1).take(4) {
                let candidate = dir.join("server.py");
                if candidate.exists() {
                    let mut cmd = Command::new("python3");
                    cmd.arg("-m")
                        .arg("uvicorn")
                        .arg("server:app")
                        .current_dir(dir);
                    return Ok(cmd);
                }
            }
        }

        Err(BackendError::NotFound)
    }

    fn free_port() -> Result<u16, BackendError> {
        let listener = TcpListener::bind(("127.0.0.1", 0)).map_err(|_| BackendError::NoPort)?;
        let port = listener.local_addr().map_err(|_| BackendError::NoPort)?.port();
        drop(listener);
        Ok(port)
    }

    /// Spawn the backend and block until it answers `/api/health`.
    pub fn start(timeout: Duration) -> Result<Self, BackendError> {
        let port = Self::free_port()?;
        let mut cmd = Self::resolve()?;

        cmd.env("UVICORN_HOST", "127.0.0.1")
            .env("UVICORN_PORT", port.to_string())
            .env("UVICORN_LOG_LEVEL", "warning")
            .env("PYTHONUNBUFFERED", "1")
            .stdin(Stdio::null());

        // Keep the child's output for debugging instead of discarding it.
        if let Some(log) = log_path() {
            if let Ok(file) = std::fs::File::create(&log) {
                if let Ok(err) = file.try_clone() {
                    cmd.stdout(Stdio::from(file)).stderr(Stdio::from(err));
                }
            }
        }

        let child = cmd.spawn()?;
        let backend = Self {
            child,
            port,
            base_url: format!("http://127.0.0.1:{port}"),
        };

        let deadline = Instant::now() + timeout;
        while Instant::now() < deadline {
            if backend.healthy() {
                return Ok(backend);
            }
            std::thread::sleep(Duration::from_millis(150));
        }

        // Timed out — drop() reaps the child.
        Err(BackendError::Timeout(timeout.as_secs()))
    }

    /// Minimal HTTP/1.1 GET so we don't pull a whole HTTP client crate in.
    fn healthy(&self) -> bool {
        let Ok(mut stream) = TcpStream::connect_timeout(
            &format!("127.0.0.1:{}", self.port).parse().unwrap(),
            Duration::from_millis(400),
        ) else {
            return false;
        };
        let _ = stream.set_read_timeout(Some(Duration::from_millis(800)));
        let req = "GET /api/health HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n";
        if stream.write_all(req.as_bytes()).is_err() {
            return false;
        }
        let mut buf = [0u8; 256];
        match stream.read(&mut buf) {
            Ok(n) if n > 12 => {
                let head = String::from_utf8_lossy(&buf[..n]);
                head.starts_with("HTTP/1.1 200") || head.starts_with("HTTP/1.0 200")
            }
            _ => false,
        }
    }
}

impl Drop for Backend {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

fn log_path() -> Option<PathBuf> {
    let base = std::env::var_os("XDG_STATE_HOME")
        .map(PathBuf::from)
        .or_else(|| std::env::var_os("HOME").map(|h| PathBuf::from(h).join(".local/state")))?;
    let dir = base.join("ws-control-center");
    std::fs::create_dir_all(&dir).ok()?;
    Some(dir.join("backend.log"))
}

/// `which(1)` without the crate.
fn which(name: &str) -> Option<PathBuf> {
    let path = std::env::var_os("PATH")?;
    for dir in std::env::split_paths(&path) {
        let candidate = dir.join(name);
        if candidate.is_file() {
            return Some(candidate);
        }
    }
    None
}
