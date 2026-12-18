"""Expand the Go60 keymap into Glove80 matrix order."""

import re
import sys
from pathlib import Path


def finger_row(row, left_columns, right_columns):
    return [f"POS_{hand}_C{column}R{row}"
            for hand, columns in (("LH", left_columns), ("RH", right_columns))
            for column in columns]


# Glove80 inserts its upper thumbs into row 5 and lower thumbs into row 6.
GLOVE80_ROWS = [
    finger_row(1, range(6, 1, -1), range(2, 7)),
    *(finger_row(row, range(6, 0, -1), range(1, 7)) for row in range(2, 5)),
    finger_row(5, range(6, 0, -1), ())
    + "POS_LH_T1 POS_LH_T2 POS_LH_T3 POS_RH_T3 POS_RH_T2 POS_RH_T1".split()
    + finger_row(5, (), range(1, 7)),
    finger_row(6, range(6, 1, -1), ())
    + "POS_LH_T4 POS_LH_T5 POS_LH_T6 POS_RH_T6 POS_RH_T5 POS_RH_T4".split()
    + finger_row(6, (), range(2, 7)),
]
GLOVE80_ORDER = [position for row in GLOVE80_ROWS for position in row]

# Optional conveniences only: anything not listed here is inert on Glove80.
GLOVE80_BASE_EXTRAS = {
    **{position: f"&kp F{i}" for i, position in enumerate(GLOVE80_ROWS[0], 1)},
    "POS_LH_T1": "&kp LSHFT",
    "POS_LH_T2": "&kp LCTRL",
    "POS_LH_T3": "&kp LALT",
    "POS_RH_T3": "&kp LGUI",
    "POS_RH_T2": "&kp RCTRL",
    "POS_RH_T1": "&kp RSHFT",
    "POS_LH_C5R6": "&kp HOME",  # Immediately left of the shared End key.
    "POS_RH_C5R6": "&kp PG_UP",
    "POS_RH_C6R6": "&kp PG_DN",
}

POSITION = re.compile(r"^#define (POS_\w+) (\d+)\n", re.MULTILINE)
POSITION_BLOCK = re.compile(r"^(?:#define POS_\w+ \d+\n)+", re.MULTILINE)
LAYER = re.compile(r"(\blayer_(\w+)\s*\{\s*bindings\s*=\s*<)([^>]+)(>;)")


def expand_glove80(source):
    go60 = {name: int(index) for name, index in POSITION.findall(source)}
    glove80 = set(GLOVE80_ORDER)
    if sorted(go60.values()) != list(range(60)) or len(glove80) != 80 or not go60.keys() <= glove80:
        raise ValueError("Unexpected Go60 or Glove80 matrix positions")
    if not GLOVE80_BASE_EXTRAS.keys() <= glove80 - go60.keys():
        raise ValueError("Glove80 extras must not override shared positions")

    def expand_layer(match):
        start, name, body, end = match.groups()
        bindings = [binding.strip() for binding in re.findall(r"&[^&]+", body)]
        if len(bindings) != len(go60):
            raise ValueError(f"Expected 60 bindings in {name}, found {len(bindings)}")
        by_position = {position: bindings[index] for position, index in go60.items()}
        if name == "Base":
            by_position.update(GLOVE80_BASE_EXTRAS)
        rows = ["\n                " + "  ".join(by_position.get(p, "&none") for p in row)
                for row in GLOVE80_ROWS]
        return start + "".join(rows) + "\n            " + end

    definitions = "".join(f"#define {position} {index}\n"
                          for index, position in enumerate(GLOVE80_ORDER))
    source, blocks = POSITION_BLOCK.subn(definitions, source)
    if blocks != 1 or source.count("#define GO60_TOUCHPADS 1") != 1:
        raise ValueError("Expected one position block and one Go60 touchpad flag")
    return LAYER.sub(expand_layer, source).replace("#define GO60_TOUCHPADS 1",
                                                   "#define GO60_TOUCHPADS 0")


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(expand_glove80(Path(sys.argv[1]).read_text()))
