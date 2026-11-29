{
  lib,
  rustPlatform,
  pkg-config,
  wrapGAppsHook3,
  makeWrapper,
  # GTK / WebKit stack required by Tauri on Linux
  webkitgtk_4_1,
  gtk3,
  libsoup_3,
  openssl,
  glib,
  cairo,
  pango,
  gdk-pixbuf,
  atk,
  harfbuzz,
  librsvg,
  dbus,
  # the Python backend, shipped as the sidecar
  ws-control-center,
}:

rustPlatform.buildRustPackage {
  pname = "ws-control-center-desktop";
  version = "1.0.0";

  src = lib.cleanSourceWith {
    src = ../.;
    filter =
      path: type:
      let
        base = baseNameOf path;
      in
      !(
        base == "__pycache__"
        || base == ".screenshots"
        || base == "target"
        || base == "result"
        || base == "dist"
        || lib.hasSuffix ".pyc" base
        || lib.hasSuffix ".zip" base
      );
  };

  cargoRoot = "src-tauri";
  buildAndTestSubdir = "src-tauri";
  cargoLock.lockFile = ../src-tauri/Cargo.lock;

  nativeBuildInputs = [
    pkg-config
    wrapGAppsHook3
    makeWrapper
  ];

  buildInputs = [
    webkitgtk_4_1
    gtk3
    libsoup_3
    openssl
    glib
    cairo
    pango
    gdk-pixbuf
    atk
    harfbuzz
    librsvg
    dbus
  ];

  # `tauri-build` reads tauri.conf.json and expects `frontendDist` (../dist)
  # to already exist when the crate is compiled.
  preBuild = ''
    bash ../scripts/build-dist.sh
  '';

  doCheck = false;

  postInstall = ''
    mkdir -p "$out/share/applications"
    cat > "$out/share/applications/ws-control-center-desktop.desktop" <<'EOF'
    [Desktop Entry]
    Type=Application
    Name=WS Control Center
    GenericName=Desktop Control Center
    Comment=J.A.R.V.I.S.-style control suite for Niri, PipeWire, Steam and Mod Organizer 2
    Exec=ws-control-center-desktop
    TryExec=ws-control-center-desktop
    Icon=ws-control-center
    Terminal=false
    Categories=System;Settings;AudioVideo;Game;
    Keywords=control;center;jarvis;niri;pipewire;steam;mods;mo2;ollama;
    StartupNotify=true
    StartupWMClass=ws-control-center-desktop
    EOF

    install -Dm644 ${../src-tauri/icons}/32x32.png \
      "$out/share/icons/hicolor/32x32/apps/ws-control-center.png"
    install -Dm644 ${../static/img}/favicon.png \
      "$out/share/icons/hicolor/64x64/apps/ws-control-center.png"
    install -Dm644 ${../src-tauri/icons}/128x128.png \
      "$out/share/icons/hicolor/128x128/apps/ws-control-center.png"
    install -Dm644 ${../static/img}/ws-logo-256.png \
      "$out/share/icons/hicolor/256x256/apps/ws-control-center.png"
    install -Dm644 ${../static/img}/ws-logo.png \
      "$out/share/icons/hicolor/512x512/apps/ws-control-center.png"
  '';

  # Point the shell at the packaged Python backend and make sure the GTK
  # runtime environment (GSETTINGS_SCHEMA_DIR, GDK_PIXBUF_MODULE_FILE, …)
  # is present — without wrapGAppsHook3 the webview fails to start.
  postFixup = ''
    wrapProgram "$out/bin/ws-control-center-desktop" \
      --set-default WSCC_BACKEND_BIN "${ws-control-center}/bin/ws-control-center" \
      --prefix XDG_DATA_DIRS : "$out/share:${gtk3}/share/gsettings-schemas/${gtk3.name}" \
      --prefix LD_LIBRARY_PATH : "${lib.makeLibraryPath [ webkitgtk_4_1 gtk3 libsoup_3 ]}"
  '';

  meta = {
    description = "WS Control Center — native desktop shell (Tauri)";
    longDescription = ''
      A Tauri v2 window around the WS Control Center dashboard. The shell
      launches the packaged Python backend on a free loopback port and loads
      the bundled frontend from the app's asset protocol.
    '';
    homepage = "https://github.com/Crowdrocker";
    license = lib.licenses.mit;
    mainProgram = "ws-control-center-desktop";
    platforms = lib.platforms.linux;
  };
}
