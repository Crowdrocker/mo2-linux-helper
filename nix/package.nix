{
  lib,
  python3,
  stdenv,
  makeWrapper,
  installShellFiles,
  # runtime tools the app shells out to when present (all optional)
  pipewire,
  wireplumber,
  procps,
  util-linux,
  git,
  curl,
  which,
}:

stdenv.mkDerivation (finalAttrs: {
  pname = "ws-control-center";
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
        || base == "result"
        || lib.hasSuffix ".pyc" base
        || lib.hasSuffix ".zip" base
      );
  };

  nativeBuildInputs = [
    makeWrapper
    installShellFiles
  ];

  # Nothing to compile — this is a Python app. We just copy the tree and
  # generate a launcher that points at a python3 with fastapi+uvicorn.
  dontBuild = true;
  dontConfigure = true;

  pythonEnv = python3.withPackages (ps: [
    ps.fastapi
    ps.uvicorn
    ps.pydantic
  ]);

  installPhase = ''
    runHook preInstall

    appdir="$out/share/ws-control-center"
    mkdir -p "$appdir"
    cp -r server.py backend static requirements.txt README.md "$appdir"/
    find "$appdir" -name '__pycache__' -type d -prune -exec rm -rf {} +

    mkdir -p "$out/bin"
    # uvicorn honours UVICORN_HOST / UVICORN_PORT / UVICORN_LOG_LEVEL, so the
    # wrapper stays argument-free and the NixOS/home-manager modules can
    # override the bind address purely through the environment.
    makeWrapper ${finalAttrs.pythonEnv}/bin/python3 "$out/bin/ws-control-center" \
      --add-flags "-m uvicorn server:app" \
      --chdir "$appdir" \
      --prefix PATH : ${
        lib.makeBinPath [
          pipewire
          wireplumber
          procps
          util-linux
          git
          curl
          which
        ]
      } \
      --set-default UVICORN_HOST 127.0.0.1 \
      --set-default UVICORN_PORT 8787 \
      --set-default UVICORN_LOG_LEVEL info \
      --set PYTHONUNBUFFERED 1

    # Desktop entry
    install -Dm644 ${../nix/ws-control-center.desktop} \
      "$out/share/applications/ws-control-center.desktop"

    # Icons (hicolor theme, several sizes so panels can pick)
    install -Dm644 ${../static/img}/ws-logo-256.png \
      "$out/share/icons/hicolor/256x256/apps/ws-control-center.png"
    install -Dm644 ${../static/img}/apple-touch-icon.png \
      "$out/share/icons/hicolor/180x180/apps/ws-control-center.png"
    install -Dm644 ${../static/img}/favicon.png \
      "$out/share/icons/hicolor/64x64/apps/ws-control-center.png"
    install -Dm644 ${../static/img}/ws-logo.png \
      "$out/share/icons/hicolor/512x512/apps/ws-control-center.png"

    runHook postInstall
  '';

  meta = {
    description = "WS Control Center — J.A.R.V.I.S.-style Linux desktop control suite";
    longDescription = ''
      A local web dashboard for a Niri/Wayland desktop: system telemetry,
      PipeWire sound profiles, a Steam/Lutris game center, a Mod Organizer 2
      helper for ~105 games, an app launcher, and developer/system modules
      (OBS, Ollama, voice control, GitHub dotfiles, NixOS system manager).
    '';
    homepage = "https://github.com/Crowdrocker";
    license = lib.licenses.mit;
    mainProgram = "ws-control-center";
    platforms = lib.platforms.linux;
  };
})
