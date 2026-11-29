{
  description = "WS Control Center — J.A.R.V.I.S.-style Linux desktop control suite (Niri / PipeWire / Steam / MO2)";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  };

  outputs =
    { self, nixpkgs }:
    let
      systems = [
        "x86_64-linux"
        "aarch64-linux"
      ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f (import nixpkgs { inherit system; }));

      # Python/FastAPI backend + web UI (also the Tauri sidecar)
      mkServer = pkgs: pkgs.callPackage ./nix/package.nix { };
      # Native Tauri v2 desktop shell around the same backend
      mkDesktop = pkgs: pkgs.callPackage ./nix/tauri.nix { ws-control-center = mkServer pkgs; };
    in
    {
      # ---------------------------------------------------------------- packages
      packages = forAllSystems (pkgs: rec {
        ws-control-center = mkServer pkgs;
        ws-control-center-desktop = mkDesktop pkgs;
        default = ws-control-center-desktop;
      });

      # ------------------------------------------------------------------- apps
      apps = forAllSystems (pkgs: rec {
        ws-control-center-desktop = {
          type = "app";
          program = "${mkDesktop pkgs}/bin/ws-control-center-desktop";
          meta.description = "Launch the WS Control Center native window";
        };
        ws-control-center = {
          type = "app";
          program = "${mkServer pkgs}/bin/ws-control-center";
          meta.description = "Run the WS Control Center dashboard in a browser";
        };
        default = ws-control-center-desktop;
      });

      # --------------------------------------------------------------- devShell
      devShells = forAllSystems (pkgs: {
        default = pkgs.mkShell {
          name = "ws-control-center-dev";
          packages = [
            (pkgs.python3.withPackages (ps: [
              ps.fastapi
              ps.uvicorn
              ps.pydantic
            ]))
            pkgs.uvicorn
            pkgs.curl
            pkgs.jq
            pkgs.nixfmt-rfc-style
            # Tauri toolchain
            pkgs.cargo
            pkgs.rustc
            pkgs.rustfmt
            pkgs.clippy
            pkgs.cargo-tauri
            pkgs.pkg-config
            pkgs.wrapGAppsHook3
            pkgs.webkitgtk_4_1
            pkgs.gtk3
            pkgs.libsoup_3
            pkgs.openssl
            pkgs.librsvg
          ];
          shellHook = ''
            echo "◈ WS Control Center dev shell"
            echo "  web:      ./run.sh                  → http://localhost:8787"
            echo "  desktop:  cargo tauri dev           (from src-tauri/, needs dist/)"
            echo "  dist:     ./scripts/build-dist.sh"
            echo "  fmt:      nixfmt flake.nix nix/*.nix && cargo fmt"
          '';
        };
      });

      # --------------------------------------------------------------- overlay
      overlays.default = final: prev: {
        ws-control-center = final.callPackage ./nix/package.nix { };
        ws-control-center-desktop = final.callPackage ./nix/tauri.nix {
          ws-control-center = final.callPackage ./nix/package.nix { };
        };
      };

      # --------------------------------------------------------------- modules
      nixosModules.default = import ./nix/module.nix { inherit self; };
      nixosModules.ws-control-center = self.nixosModules.default;

      homeManagerModules.default = import ./nix/hm-module.nix { inherit self; };
      homeManagerModules.ws-control-center = self.homeManagerModules.default;

      # -------------------------------------------------------------- formatter
      formatter = forAllSystems (pkgs: pkgs.nixfmt-rfc-style);
    };
}
