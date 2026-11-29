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
      mkPackage = pkgs: pkgs.callPackage ./nix/package.nix { };
    in
    {
      # ---------------------------------------------------------------- packages
      packages = forAllSystems (pkgs: rec {
        ws-control-center = mkPackage pkgs;
        default = ws-control-center;
      });

      # ------------------------------------------------------------------- apps
      apps = forAllSystems (pkgs: rec {
        ws-control-center = {
          type = "app";
          program = "${mkPackage pkgs}/bin/ws-control-center";
          meta.description = "Run the WS Control Center dashboard";
        };
        default = ws-control-center;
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
          ];
          shellHook = ''
            echo "◈ WS Control Center dev shell"
            echo "  run:  ./run.sh          (http://localhost:8787)"
            echo "  fmt:  nixfmt flake.nix nix/*.nix"
          '';
        };
      });

      # --------------------------------------------------------------- overlay
      overlays.default = final: prev: {
        ws-control-center = final.callPackage ./nix/package.nix { };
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
