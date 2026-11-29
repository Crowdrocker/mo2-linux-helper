# Non-flake entry point.
#
#   nix-build            # -> ./result/bin/ws-control-center
#   nix-env -f . -i      # install into your profile
#
# Flake users should prefer `nix run .#` / `nix profile install .#`.
{
  pkgs ? import <nixpkgs> { },
}:
pkgs.callPackage ./nix/package.nix { }
