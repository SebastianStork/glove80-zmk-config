{
  description = "Shared TailorKey ZMK configuration for MoErgo Glove80 and Go60";

  inputs.zmk = {
    url = "github:moergo-sc/zmk";
    flake = false;
  };

  outputs =
    { zmk, ... }:
    let
      system = "x86_64-linux";
      # moergo's build pins its own nixpkgs; reuse it so the firmware matches
      # what their CI / cachix produces.
      pkgs = import "${zmk}/nix/pinned-nixpkgs.nix" { inherit system; };

      go60Keymap = ./config/go60.keymap;
      glove80Expander = ./config/expand-glove80.py;
      glove80Keymap = pkgs.runCommandNoCC "glove80.keymap" { } ''
        ${pkgs.python3}/bin/python3 ${glove80Expander} ${go60Keymap} "$out"
      '';

      firmware = import zmk { inherit pkgs; };

      glove80_left = firmware.zmk.override {
        board = "glove80_lh";
        keymap = glove80Keymap;
      };
      glove80_right = firmware.zmk.override {
        board = "glove80_rh";
        keymap = glove80Keymap;
      };

      go60_left = firmware.zmk.override {
        board = "go60_lh";
        keymap = go60Keymap;
      };
      go60_right = firmware.zmk.override {
        board = "go60_rh";
        keymap = go60Keymap;
      };
    in
    {
      packages.${system} = {
        glove80 = firmware.combine_uf2 glove80_left glove80_right "glove80";

        go60 = firmware.combine_uf2 go60_left go60_right "go60";

        keymap-preview = pkgs.runCommandNoCC "keymap-preview" { } ''
          mkdir -p "$out"
          ${pkgs.lib.getExe pkgs.python3} ${./config/render-keymap.py} ${glove80Expander} \
            ${glove80Keymap} ${go60Keymap} ${zmk}/app/boards/arm "$out/index.html"
        '';
      };
    };
}
