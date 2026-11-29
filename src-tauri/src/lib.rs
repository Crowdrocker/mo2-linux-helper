//! WS Control Center — Tauri shell.
//!
//! Creates one native window, starts the Python backend on a free loopback
//! port, injects that port into the page as `window.__WS_API_BASE__`, then
//! loads the bundled frontend from `dist/`.

mod backend;

use std::time::Duration;

use backend::Backend;
use tauri::{Manager, WebviewUrl, WebviewWindowBuilder};

/// Kept in managed state so the child process lives as long as the app.
struct BackendState(#[allow(dead_code)] Backend);

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let mut builder = tauri::Builder::default();

    // A control center should never run twice — the second launch focuses the
    // existing window instead of fighting over the port.
    #[cfg(not(any(target_os = "android", target_os = "ios")))]
    {
        builder = builder.plugin(tauri_plugin_single_instance::init(|app, _argv, _cwd| {
            if let Some(win) = app.get_webview_window("main") {
                let _ = win.show();
                let _ = win.unminimize();
                let _ = win.set_focus();
            }
        }));
    }

    builder
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_shell::init())
        .setup(|app| {
            let backend = Backend::start(Duration::from_secs(30))?;
            let base = backend.base_url.clone();
            app.manage(BackendState(backend));

            let init = format!(
                "window.__WS_API_BASE__ = {};",
                serde_json::to_string(&base).unwrap_or_else(|_| "\"\"".into())
            );

            WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                .title("WS Control Center")
                .inner_size(1440.0, 940.0)
                .min_inner_size(1040.0, 700.0)
                .resizable(true)
                .center()
                .initialization_script(&init)
                .build()?;

            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running WS Control Center");
}
