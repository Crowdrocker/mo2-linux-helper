# Home Manager module for WS Control Center.
#
#   services.ws-control-center.enable = true;
#
# Installs the package for the current user, adds a desktop entry, and runs the
# dashboard as a systemd user service tied to the graphical session.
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
in
{
  options.services.ws-control-center = {
    enable = lib.mkEnableOption "the WS Control Center dashboard (home-manager)";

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
          Install the native Tauri window (`ws-control-center-desktop`) and a
          desktop entry that launches it. Independent of {option}`enable`.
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
      description = "Address the dashboard binds to.";
    };

    port = lib.mkOption {
      type = lib.types.port;
      default = 8787;
      description = "TCP port for the dashboard.";
    };

    autoStart = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "Start automatically with the graphical session.";
    };

    desktopEntry = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "Install an XDG desktop entry so the app appears in launchers.";
    };

    extraPackages = lib.mkOption {
      type = lib.types.listOf lib.types.package;
      default = [ ];
      example = lib.literalExpression "[ pkgs.obs-studio pkgs.ollama ]";
      description = "Extra packages on the service PATH for the optional modules.";
    };

    environment = lib.mkOption {
      type = lib.types.attrsOf lib.types.str;
      default = { };
      description = "Extra environment variables for the service.";
    };
  };

  config = lib.mkMerge [
    (lib.mkIf cfg.desktop.enable {
      home.packages = [ cfg.desktop.package ];
      xdg.desktopEntries.ws-control-center-desktop = {
        name = "WS Control Center";
        genericName = "Desktop Control Center";
        comment = "J.A.R.V.I.S.-style control suite for Niri, PipeWire, Steam and Mod Organizer 2";
        exec = "ws-control-center-desktop";
        icon = "${cfg.desktop.package}/share/icons/hicolor/256x256/apps/ws-control-center.png";
        terminal = false;
        categories = [
          "System"
          "Settings"
          "AudioVideo"
          "Game"
        ];
        settings.StartupWMClass = "ws-control-center-desktop";
      };
    })
    (lib.mkIf cfg.enable {
    home.packages = [ cfg.package ];

    xdg.desktopEntries = lib.mkIf cfg.desktopEntry {
      ws-control-center = {
        name = "WS Control Center";
        genericName = "Desktop Control Center";
        comment = "J.A.R.V.I.S.-style control suite for Niri, PipeWire, Steam and Mod Organizer 2";
        exec = "ws-control-center";
        icon = "${cfg.package}/share/icons/hicolor/256x256/apps/ws-control-center.png";
        terminal = false;
        categories = [
          "System"
          "Settings"
          "AudioVideo"
          "Game"
        ];
        settings.StartupWMClass = "ws-control-center";
      };
    };

    systemd.user.services.ws-control-center = {
      Unit = {
        Description = "WS Control Center — desktop control dashboard";
        After = [
          "graphical-session.target"
          "pipewire.service"
        ];
        PartOf = [ "graphical-session.target" ];
      };

      Install = lib.mkIf cfg.autoStart {
        WantedBy = [ "default.target" ];
      };

      Service = {
        Type = "simple";
        ExecStart = "${cfg.package}/bin/ws-control-center";
        Restart = "on-failure";
        RestartSec = 3;
        path = cfg.extraPackages;
        Environment = [
          "UVICORN_HOST=${cfg.host}"
          "UVICORN_PORT=${toString cfg.port}"
          "UVICORN_LOG_LEVEL=info"
        ]
        ++ lib.mapAttrsToList (k: v: "${k}=${v}") cfg.environment;
      };
    };
    })
  ];
}
