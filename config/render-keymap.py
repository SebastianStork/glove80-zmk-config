"""Render the two firmware keymaps against MoErgo's physical layout data."""

import html
import math
import re
import runpy
import sys
from pathlib import Path


LAYERS = {"HRM_WinLinx": "Base", "Cursor": "Cursor", "Symbol": "Symbol", "Mouse": "Mouse", "Magic": "Meta"}
MOUSE_BUTTONS = {"LCLK": "Left click", "MCLK": "Middle click", "RCLK": "Right click",
                 "MB4": "Mouse 4", "MB5": "Mouse 5"}
MOUSE_SPEEDS = {"LAYER_MouseSlow": "Slow", "LAYER_MouseFast": "Fast", "LAYER_MouseWarp": "Warp"}
GERMAN_KEYS = {
    "Y": "Z", "Z": "Y", "GRAVE": "^", "MINUS": "ß", "EQUAL": "´", "LBKT": "Ü",
    "RBKT": "+", "BSLH": "#", "SEMI": "Ö", "SQT": "Ä", "FSLH": "-", "NON_US_BSLH": "<",
    "COMMA": ",", "DOT": ".", "RET": "Enter", "BSPC": "Backspace", "DEL": "Delete",
    "PG_UP": "PgUp", "PG_DN": "PgDn", "LEFT": "←", "DOWN": "↓", "UP": "↑", "RIGHT": "→",
    "K_APP": "Menu",
    "LALT": "Alt", "RALT": "AltGr", "LGUI": "Super", "RGUI": "Super", "LCTRL": "Ctrl",
    "RCTRL": "Ctrl", "LSHFT": "Shift", "RSHFT": "Shift",
}
DE_SYMBOLS = dict(zip(
    "UE ACUTE HASH GRV LPRN RPRN SEMI COMMA AMPS LBRC LCBR RCBR RBRC QMRK DOT EXCL CIRCUM EQL UNDS DLR ASTR TILD LT PIPE MINUS GT SLSH DQT QUOT BSLS PLUS PERC COL AT".split(),
    "Ü ´ # ` ( ) ; , & [ { } ] ? . ! ^ = _ $ * ~ < | - > / \" ' \\ + % : @".split(),
    strict=True,
))
MODIFIERS = {"LC": "Ctrl", "RC": "Ctrl", "LS": "Shift", "RS": "Shift", "LA": "Alt",
             "RA": "AltGr", "LG": "Super", "RG": "Super"}
RGB = {"SPI": "Speed +", "SPD": "Speed −", "SAI": "Sat +", "SAD": "Sat −", "HUI": "Hue +",
       "HUD": "Hue −", "BRI": "Bright +", "BRD": "Bright −", "TOG": "RGB on/off",
       "EFF": "RGB effect", "STATUS": "RGB status"}


def key_label(key):
    chord = re.fullmatch(r"([A-Z]+)\((.*)\)", key)
    if chord and chord[1] in MODIFIERS:
        return f"{MODIFIERS[chord[1]]}+{key_label(chord[2])}"
    if key.startswith("DE_") and key[3:] in DE_SYMBOLS:
        return DE_SYMBOLS[key[3:]]
    if re.fullmatch(r"N[0-9]", key):
        return key[1]
    return GERMAN_KEYS.get(key, key.title() if len(key) > 2 and not key.startswith("F") else key)


def layer_label(name):
    name = name.removeprefix("LAYER_")
    return LAYERS.get(name, name)


def legend(binding):
    """Return the primary legend and an optional hold or double-tap action."""
    behavior, *args = binding.removeprefix("&").split()
    if behavior == "kp":
        return key_label(args[0]), ""
    if behavior.startswith("HRM_") or behavior == "thumb_mt_TKZ":
        return key_label(args[1]), f"Hold: {key_label(args[0])}"
    if behavior in {"space_v3_TKZ", "thumb_v2_TKZ", "meta_acute"}:
        return key_label(args[1]), f"Hold: {layer_label(args[0])}"
    if behavior == "magic":
        return "RGB status", f"Hold: {layer_label(args[0])}"
    if behavior == "lower":
        return "Lower", "2×: lock"
    if behavior == "to":
        return f"To {layer_label(args[0])}", ""
    if behavior == "mo":
        return MOUSE_SPEEDS.get(args[0], layer_label(args[0])), "Hold"
    if behavior == "mkp":
        return MOUSE_BUTTONS.get(args[0], args[0]), ""
    if behavior in {"mmv", "msc"}:
        prefix = "Move" if behavior == "mmv" else "Scroll"
        direction = args[0].removeprefix("MOVE_").removeprefix("SCRL_")
        return f"{prefix} {key_label(direction)}", ""
    if behavior == "sk":
        return f"Sticky {key_label(args[0])}", ""
    if behavior in {"bt_0", "bt_1", "bt_2", "bt_3"}:
        return f"BT {int(behavior[-1]) + 1}", ""
    if behavior == "bt":
        return {"BT_CLR": "Clear BT", "BT_CLR_ALL": "Clear all BT"}.get(args[0], args[0]), ""
    if behavior == "rgb_ug":
        return RGB.get(args[0].removeprefix("RGB_"), args[0]), ""
    if behavior == "out":
        return args[0].removeprefix("OUT_"), ""
    if behavior.startswith("cur_"):
        return behavior.removeprefix("cur_").removesuffix("_v1_TKZ").replace("_", " ").capitalize(), ""
    return {"none": "", "trans": "▽", "bootloader": "Bootloader", "sys_reset": "Restart",
            "symb_dotdot_v1_TKZ": ".."}.get(behavior, binding), ""


def physical_keys(path):
    raw = re.findall(r"<&key_physical_attrs\s+([^>]+)>", path.read_text())
    return [tuple(int(cell.strip("()")) for cell in entry.split()) for entry in raw]


def corners(key):
    w, h, x, y, angle, rx, ry = key
    angle = math.radians(angle / 100)
    c, s = math.cos(angle), math.sin(angle)
    for dx in (x - rx, x + w - rx):
        for dy in (y - ry, y + h - ry):
            yield rx + dx * c - dy * s, ry + dx * s + dy * c


def draw_key(key, binding, position):
    w, h, x, y, angle, rx, ry = key
    primary, secondary = legend(binding)
    cx, cy = x + w / 2, y + h / 2
    active = "active" if primary else "inactive"
    transform = f' transform="rotate({angle / 100} {rx} {ry})"' if angle else ""
    summary = f"{position}: {primary}"
    if secondary:
        summary += f" · {secondary}"
    size = min(30, 150 / max(len(primary), 1))
    svg = (
        f'<g class="{active}"{transform}><title>{html.escape(summary)} '
        f'({html.escape(binding)})</title><rect x="{x + 3}" y="{y + 3}" '
        f'width="{w - 6}" height="{h - 6}" rx="9"/>'
        f'<text class="tap" x="{cx}" y="{cy - 10 if secondary else cy}" '
        f'font-size="{size:g}">{html.escape(primary)}</text>'
    )
    if secondary:
        size = min(15, 150 / len(secondary))
        svg += (f'<text class="hold" x="{cx}" y="{cy + 18}" '
                f'font-size="{size:g}">{html.escape(secondary)}</text>')
    return svg + "</g>"


def render(board_data, layer_pattern, position_pattern):
    boards = {}
    for board, source, geometry in board_data:
        positions = [name.removeprefix("POS_") for name, _ in
                     sorted(position_pattern.findall(source), key=lambda item: int(item[1]))]
        layers = {name: [b.strip() for b in re.findall(r"&[^&]+", body)]
                  for _, name, body, _ in layer_pattern.findall(source)}
        if len(positions) != len(geometry):
            raise ValueError(f"{board}: physical key count does not match keymap position count")
        boards[board] = positions, layers, geometry
    xs, ys = zip(*(point for _, _, keys in boards.values() for key in keys for point in corners(key)))
    bounds = f"{min(xs) - 8:g} {min(ys) - 8:g} {max(xs) - min(xs) + 16:g} {max(ys) - min(ys) + 16:g}"
    sections = []
    for name, label in LAYERS.items():
        figures = []
        for board, (positions, layers, keys) in boards.items():
            bindings = layers[name]
            shapes = "".join(draw_key(key, binding, pos) for key, binding, pos in
                             zip(keys, bindings, positions, strict=True))
            figures.append(f'<figure><figcaption>{board}</figcaption><svg viewBox="{bounds}" '
                           f'role="img" aria-label="{board} {label} layer">{shapes}</svg></figure>')
        sections.append(f'<section><h2>{label}</h2><div class="boards">{"".join(figures)}</div></section>')
    return PAGE + "\n".join(sections) + "\n</body>\n"


PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Glove80 &amp; Go60 keymaps</title>
<style>
  body { margin: 24px auto; padding: 0 16px; max-width: 1800px; font: 16px system-ui, sans-serif; color: #172635; }
  section { break-inside: avoid; margin-block: 24px; }
  h2 { margin: 0 0 8px; }
  .boards { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
  figure { margin: 0; border: 1px solid #c9d2dc; border-radius: 8px; padding: 10px; }
  figcaption { font-weight: 700; }
  svg { display: block; width: 100%; }
  rect { fill: #f0f5fa; stroke: #879aaf; stroke-width: 2; }
  .inactive rect { fill: #fff; stroke: #c9d2dc; }
  text { text-anchor: middle; dominant-baseline: central; font-weight: 650; fill: #172635; }
  .hold { fill: #345b8b; }
  @media screen and (max-width: 950px) { .boards { grid-template-columns: 1fr; } }
  @page { size: landscape; }
</style>
<body>
<h1>Glove80 &amp; Go60 keymaps</h1>
<p>German QWERTZ legends · Hold actions are shown beneath taps · Hover a key for its ZMK binding.</p>
"""


if __name__ == "__main__":
    _, parser, shared_keymap, go60_keymap, boards_dir, output = sys.argv
    tools = runpy.run_path(parser)
    board_data = [
        (label, Path(keymap).read_text(), physical_keys(
            Path(boards_dir) / board / f"{board}-layouts.dtsi"))
        for label, board, keymap in [("Glove80", "glove80", shared_keymap), ("Go60", "go60", go60_keymap)]
    ]
    Path(output).write_text(render(board_data, tools["LAYER"], tools["POSITION"]), encoding="utf-8")
