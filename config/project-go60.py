"""Project the shared keymap onto the pinned MoErgo Go60 matrix transform."""

import re
import sys
from pathlib import Path


# Four full finger rows, then the short finger row, then the lower thumb row.
# Go60's matrix orders the short finger row before the thumb keys.
GO60_ORDER = [
    f"POS_{hand}_C{column}R{row}"
    for row in range(2, 6)
    for hand, columns in (("LH", range(6, 0, -1)), ("RH", range(1, 7)))
    for column in columns
] + """
    POS_LH_C4R6 POS_LH_C3R6 POS_LH_C2R6 POS_RH_C2R6 POS_RH_C3R6 POS_RH_C4R6
    POS_LH_T4 POS_LH_T5 POS_LH_T6 POS_RH_T6 POS_RH_T5 POS_RH_T4
""".split()

POSITION = re.compile(r"^#define (POS_\w+) (\d+)\n", re.MULTILINE)
LAYER = re.compile(r"(\blayer_(\w+)\s*\{\s*bindings\s*=\s*<)([^>]+)(>;)")
COMBO = re.compile(r"^[ \t]*combo_\w+\s*\{[^{}]+\};\n", re.MULTILINE)


def project(source):
    glove80 = {name: int(index) for name, index in POSITION.findall(source)}
    go60 = {name: index for index, name in enumerate(GO60_ORDER)}
    if sorted(glove80.values()) != list(range(80)) or len(go60) != 60:
        raise ValueError("Unexpected key position count or indices")
    indices = [glove80[name] for name in GO60_ORDER]

    def project_layer(match):
        start, name, body, end = match.groups()
        bindings = [binding.strip() for binding in re.findall(r"&[^&]+", body)]
        if len(bindings) != len(glove80):
            raise ValueError(f"Expected 80 bindings in {name}, found {len(bindings)}")
        # Glove80 keeps its Home/End pair. Go60 uses the lone End slot for Meta.
        if name == "HRM_WinLinx":
            bindings[glove80["POS_LH_C4R6"]] = "&meta_acute LAYER_Magic DE_ACUTE"
        rows = ["\n                " + "  ".join(bindings[i] for i in indices[j:j + 12])
                for j in range(0, 60, 12)]
        return start + "".join(rows) + "\n            " + end

    def skip_missing_combo(match):
        combo = match[0]
        positions = re.search(r"\bkey-positions\s*=\s*<([^>]+)>", combo)[1].split()
        return combo if all(name in go60 for name in positions) else ""

    source = LAYER.sub(project_layer, source)
    source = COMBO.sub(skip_missing_combo, source)
    # Hold-tap trigger lists must contain only keys physically present on Go60.
    source = re.sub(
        r"(hold-trigger-key-positions\s*=\s*<)([^>]+)(>)",
        lambda m: m[1] + " ".join(p for p in m[2].split() if p in go60) + m[3],
        source,
    )
    source = POSITION.sub(
        lambda m: f"#define {m[1]} {go60[m[1]]}\n" if m[1] in go60 else "",
        source,
    )
    return source.replace("#define KB_TYPE          KB_TYPE_GLOVE_80",
                          "#define KB_TYPE          KB_TYPE_GO_60")


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(project(Path(sys.argv[1]).read_text()))
