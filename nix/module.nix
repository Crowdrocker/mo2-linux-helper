# NixOS module for WS Control Center.
#
#   services.ws-control-center.enable = true;
#
# Installs the dashboard as a systemd *user* service that starts with your
# graphical session and listens on 127.0.0.1:8787 by default.
{ self }:
{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.services.ws-control-center;
  system = pkgs.stdenv.hostPlatform.system;
  defaultPackage = self.packages.${system}.ws-control-center;
  desktopPackage = self.packages.${system}.ws-control-center-desktop;

  bindHost = cfg.host;
  bindPort = toString cfg.port;
in
{
  options.services.ws-control-center = {
    enable = lib.mkEnableOption "the WS Control Center dashboard";

    package = lib.mkOption {
      type = lib.types.package;
      default = defaultPackage;
      defaultText = lib.literalExpression "self.packages.\${system}.ws-control-center";
      description = "The Python/FastAPI backend package used by the service.";
    };

    desktop = {
      enable = lib.mkOption {
        type = lib.types.bool;
        default = false;
        description = ''
          Also install the native Tauri window (`ws-control-center-desktop`)
          and its desktop entry. This is independent of {option}`enable`:
          the window starts its own backend, so you do not need the
          background service running.
        '';
      };

      package = lib.mkOption {
        type = lib.types.package;
        default = desktopPackage;
        defaultText = lib.literalExpression "self.packages.\${system}.ws-control-center-desktop";
        description = "The Tauri desktop package to install.";
      };
    };

    host = lib.mkOption {
      type = lib.types.str;
      default = "127.0.0.1";
      description = ''
        Address to bind the HTTP server to. Use "0.0.0.0" to reach the
        dashboard from other machines on your LAN (see {option}`openFirewall`).
      '';
    };

    port = lib.mkOption {
      type = lib.types.port;
      default = 8787;
      description = "TCP port for the dashboard.";
    };

    openFirewall = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = "Open {option}`port` in the NixOS firewall. Only useful with a non-loopback {option}`host`.";
    };

    autoStart = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "Start the service automatically with the graphical session.";
    };

    extraPackages = lib.mkOption {
      type = lib.types.listOf lib.types.package;
      default = [ ];
      example = lib.literalExpression "[ pkgs.obs-studio pkgs.ollama ]";
      description = ''
        Extra packages placed on the service's `PATH` so the optional modules
        (OBS WebSocket, Ollama, voice control, `gh`, `niri`) can find their
        binaries. The app degrades gracefully to a clearly-labelled simulated
        state when a tool is missing.
      '';
    };

    environment = lib.mkOption {
      type = lib.types.attrsOf lib.types.str;
      default = { };
      example = {
        OLLAMA_HOST = "127.0.0.1:11434";
      };
      description = "Extra environment variables for the service.";
    };
  };

  config = lib.mkMerge [
    (lib.mkIf cfg.desktop.enable {
      environment.systemPackages = [ cfg.desktop.package ];
    })
    (lib.mkIf cfg.enable {
    environment.systemPackages = [ cfg.package ];

    networking.firewall.allowedTCPPorts = lib.mkIf cfg.openFirewall [ cfg.port ];

    systemd.user.services.ws-control-center = {
      description = "WS Control Center — desktop control dashboard";
      documentation = [ "https://github.com/Crowdrocker" ];

      wantedBy = lib.mkIf cfg.autoStart [ "default.target" ];
      after = [
        "graphical-session.target"
        "pipewire.service"
        "wireplumber.service"
      ];
      partOf = [ "graphical-session.target" ];
      wants = [ "pipewire.service" ];

      environment = {
        UVICORN_HOST = bindHost;
        UVICORN_PORT = bindPort;
        UVICORN_LOG_LEVEL = "info";
      }
      // cfg.environment;

      path = cfg.extraPackages;

      serviceConfig = {
        Type = "simple";
        ExecStart = "${cfg.package}/bin/ws-control-center";
        Restart = "on-failure";
        RestartSec = 3;
        # Modest hardening — the app only needs to read /proc, /sys and
        # ~/.config, and to shell out to audio/game tooling.
        NoNewPrivileges = true;
        PrivateTmp = true;
        ProtectSystem = "full";
        ProtectHome = false;
      };
    };
    })
  ];
}
