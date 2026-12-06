#!/usr/bin/env python3
"""Read-only audit of metatile attribute interpretation in the Emerald build.

Layouts with layout_version "frlg" (and only those) are decoded as FRLG:
metatile_attributes.bin is a u32 per metatile, behavior in bits 0-8.
Every other layout, including a missing layout_version, is Emerald: u16 per
metatile, behavior in METATILE_ATTR_BEHAVIOR_MASK.

The primary/secondary id split follows GetNumMetatilesInPrimary in
src/fieldmap.c. usesEmeraldCounts on the primary tileset forces
NUM_METATILES_IN_PRIMARY (512). Otherwise an FRLG layout uses
NUM_METATILES_IN_PRIMARY_FRLG (640) and an Emerald layout uses 512.
Attribute width does not follow usesEmeraldCounts; it follows isFrlg only.

Collision and elevation live in map.bin and are not format-dependent.
This script only reads the tree. It does not build or modify anything.
"""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path


METATILE_BYTES = 16
ATTR_BYTES = {"emerald": 2, "frlg": 4}

# Names a human should be able to spot on a Kanto or Johto primary tileset.
SANITY_BEHAVIORS = (
    "MB_TALL_GRASS",
    "MB_POND_WATER",
    "MB_JUMP_EAST",
    "MB_JUMP_WEST",
    "MB_JUMP_NORTH",
    "MB_JUMP_SOUTH",
    "MB_JUMP_NORTHEAST",
    "MB_JUMP_NORTHWEST",
    "MB_JUMP_SOUTHEAST",
    "MB_JUMP_SOUTHWEST",
)

HISTOGRAM_TILESETS = (
    "gTileset_General_Frlg",
    "gTileset_Johto_General_Hns",
)

DECODE_FUNCTIONS = {
    "ExtractMetatileAttribute",
    "GetNumMetatilesInPrimary",
    "GetNumTilesInPrimary",
}

CONSTANT_NAMES = (
    "NUM_METATILES_IN_PRIMARY",
    "NUM_METATILES_IN_PRIMARY_FRLG",
    "NUM_METATILES_TOTAL",
    "MAPGRID_METATILE_ID_MASK",
    "METATILE_ATTR_BEHAVIOR_MASK",
    "METATILE_ATTR_BEHAVIOR_MASK_FRLG",
)

C_KEYWORDS = {"if", "for", "while", "switch", "else"}


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def die(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(2)


def strip_comments(text: str) -> str:
    """Drop C and C++ comments. Newlines inside block comments are kept."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            i = min(n, i + 2)
            continue
        if ch == '"':
            out.append(ch)
            i += 1
            while i < n and text[i] != '"':
                out.append(text[i])
                if text[i] == "\\" and i + 1 < n:
                    i += 1
                    out.append(text[i])
                i += 1
            if i < n:
                out.append(text[i])
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def parse_int_token(token: str, names: dict) -> int:
    token = token.strip()
    while len(token) >= 2 and token[0] == "(" and token[-1] == ")":
        token = token[1:-1].strip()
    if token in names:
        return names[token]
    if re.fullmatch(r"0[xX][0-9A-Fa-f]+[uUlL]*", token) or re.fullmatch(r"\d+[uUlL]*", token):
        return int(re.sub(r"[uUlL]+$", "", token), 0)
    raise ValueError(token)


def split_top_level_commas(body: str) -> list:
    parts = []
    depth = 0
    start = 0
    for i, ch in enumerate(body):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(body[start:i])
            start = i + 1
    parts.append(body[start:])
    return parts


def parse_behaviors(path: Path) -> tuple:
    """Return (value_to_name, name_to_value) for MB_* symbols."""
    text = strip_comments(path.read_text(encoding="utf-8"))
    names = {
        "UCHAR_MAX": 255,
        "UINT8_MAX": 255,
        "USHRT_MAX": 0xFFFF,
        "UINT16_MAX": 0xFFFF,
    }
    value_to_name = {}
    name_to_value = {}

    def record(name: str, value: int) -> None:
        if not name.startswith("MB_"):
            names[name] = value
            return
        names[name] = value
        name_to_value[name] = value
        value_to_name.setdefault(value, name)

    pos = 0
    while pos < len(text):
        enum_at = text.find("enum", pos)
        define_at = text.find("#", pos)
        if enum_at < 0 and define_at < 0:
            break
        take_enum = enum_at >= 0 and (define_at < 0 or enum_at < define_at)
        if take_enum:
            if enum_at > 0 and (text[enum_at - 1].isalnum() or text[enum_at - 1] == "_"):
                pos = enum_at + 4
                continue
            after = enum_at + 4
            if after < len(text) and (text[after].isalnum() or text[after] == "_"):
                pos = after
                continue
            brace = text.find("{", after)
            if brace < 0:
                break
            semi = text.find(";", after)
            if semi >= 0 and semi < brace:
                pos = semi + 1
                continue
            depth = 0
            end = None
            for i in range(brace, len(text)):
                if text[i] == "{":
                    depth += 1
                elif text[i] == "}":
                    depth -= 1
                    if depth == 0:
                        end = i
                        break
            if end is None:
                die(f"{path}: unclosed enum")
            next_value = 0
            for part in split_top_level_commas(text[brace + 1 : end]):
                part = part.strip()
                if not part:
                    continue
                if "=" in part:
                    name, expr = part.split("=", 1)
                    name = name.strip()
                    try:
                        value = parse_int_token(expr.strip().split()[0], names)
                    except ValueError as exc:
                        die(f"{path}: cannot parse enum value for {name}: {exc}")
                else:
                    name = part.split()[0]
                    value = next_value
                if not re.fullmatch(r"[A-Za-z_]\w*", name):
                    die(f"{path}: bad enum enumerator {name!r}")
                record(name, value)
                next_value = value + 1
            pos = end + 1
            continue

        line_end = text.find("\n", define_at)
        if line_end < 0:
            line_end = len(text)
        line = text[define_at:line_end]
        match = re.match(r"#\s*define\s+(MB_\w+)\s+(\S+)", line)
        if match:
            name, token = match.group(1), match.group(2)
            try:
                value = parse_int_token(token, names)
            except ValueError as exc:
                die(f"{path}: cannot parse #define {name}: {exc}")
            record(name, value)
        pos = line_end + 1

    if "MB_NORMAL" not in name_to_value or "MB_INVALID" not in name_to_value:
        die(f"{path}: expected MB_NORMAL and MB_INVALID")
    for required in SANITY_BEHAVIORS:
        if required not in name_to_value:
            die(f"{path}: missing {required}")
    return value_to_name, name_to_value


def parse_constants(paths: list) -> dict:
    values = {}
    wanted = set(CONSTANT_NAMES)
    # Keep the value on the same line. A valueless include guard must not
    # swallow the next #define across the newline (\s matches newlines).
    define_re = re.compile(r"(?m)^[ \t]*#[ \t]*define[ \t]+([A-Za-z_]\w*)(?:[ \t]+(\S+))?")
    for path in paths:
        text = strip_comments(path.read_text(encoding="utf-8"))
        for match in define_re.finditer(text):
            name, token = match.group(1), match.group(2)
            if not token or name not in wanted or name in values:
                continue
            try:
                values[name] = parse_int_token(token, values)
            except ValueError as exc:
                die(f"{path}: cannot parse {name}: {exc}")
    missing = [name for name in CONSTANT_NAMES if name not in values]
    if missing:
        die("missing constants: " + ", ".join(missing))
    return values


def parse_tileset_headers(path: Path) -> dict:
    text = strip_comments(path.read_text(encoding="utf-8"))
    header_re = re.compile(r"const\s+struct\s+Tileset\s+([A-Za-z_]\w*)\s*=")
    field_re = re.compile(
        r"\.(metatiles|metatileAttributes|isSecondary|usesEmeraldCounts)\s*=\s*([^,\n/]+)"
    )
    tilesets = {}
    for match in header_re.finditer(text):
        name = match.group(1)
        brace = text.find("{", match.end())
        if brace < 0:
            continue
        depth = 0
        end = None
        for i in range(brace, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    end = i
                    break
        if end is None:
            die(f"{path}: unclosed tileset {name}")
        body = text[brace + 1 : end]
        info = {
            "name": name,
            "metatiles_symbol": None,
            "attributes_symbol": None,
            "is_secondary": False,
            "uses_emerald_counts": False,
        }
        for field in field_re.finditer(body):
            key, raw = field.group(1), field.group(2).strip()
            if key == "metatiles":
                info["metatiles_symbol"] = raw.split()[0]
            elif key == "metatileAttributes":
                info["attributes_symbol"] = raw.split()[0]
            elif key == "isSecondary":
                info["is_secondary"] = raw.split()[0] in {"TRUE", "true", "1"}
            elif key == "usesEmeraldCounts":
                info["uses_emerald_counts"] = raw.split()[0] in {"TRUE", "true", "1"}
        tilesets[name] = info
    if not tilesets:
        die(f"{path}: no tileset structs found")
    return tilesets


def parse_incbins(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"\b(gMetatiles_\w+|gMetatileAttributes_\w+)\s*\[\s*\]\s*=\s*"
        r"INCBIN(?:_U\d+)?\(\s*\"([^\"]+)\""
    )
    found = {}
    for match in pattern.finditer(text):
        found[match.group(1)] = match.group(2)
    if not found:
        die(f"{path}: no INCBIN metatile symbols found")
    return found


def layout_format(layout: dict) -> str | None:
    """Map layout_version to the attribute format. Empty means emerald."""
    version = layout.get("layout_version", "")
    if version is None:
        version = ""
    version = str(version).strip()
    if version in ("", "emerald"):
        return "emerald"
    if version == "frlg":
        return "frlg"
    return None


def layout_matches(layout: dict, prefix: str) -> bool:
    if not prefix:
        return True
    for key in ("id", "name", "blockdata_filepath"):
        value = layout.get(key) or ""
        if str(value).startswith(prefix):
            return True
    return False


def resolve_repo_path(root: Path, raw: str) -> Path:
    path = Path(raw)
    if path.is_absolute():
        return path
    return root / path


def infer_attribute_format(metatile_size: int, attr_size: int) -> tuple:
    """Return (format or None, metatile_count).

    metatiles.bin is 16 bytes per metatile. FRLG attributes are 4 bytes each
    and Emerald attributes are 2. Any other ratio is unknown.
    """
    if metatile_size < 0 or metatile_size % METATILE_BYTES != 0:
        return None, metatile_size // METATILE_BYTES if metatile_size > 0 else 0
    count = metatile_size // METATILE_BYTES
    if count == 0:
        return None, 0
    if attr_size == count * ATTR_BYTES["emerald"]:
        return "emerald", count
    if attr_size == count * ATTR_BYTES["frlg"]:
        return "frlg", count
    return None, count


class ResolvedTileset:
    def __init__(self, name: str):
        self.name = name
        self.is_secondary = False
        self.uses_emerald_counts = False
        self.metatiles_path = None
        self.attributes_path = None
        self.metatile_count = 0
        self.attr_size = 0
        self.attr_format = None
        self.error = None

    def describe_file_format(self) -> str:
        if self.error:
            return self.error
        if self.attr_format is None:
            return (
                f"unknown (metatiles {self.metatile_count}, "
                f"attributes {self.attr_size} bytes)"
            )
        width = ATTR_BYTES[self.attr_format]
        return f"{self.attr_format} ({self.metatile_count} metatiles, {width} bytes/attr)"


def resolve_tilesets(root: Path, headers: dict, incbins: dict) -> dict:
    resolved = {}
    for name, info in headers.items():
        tileset = ResolvedTileset(name)
        tileset.is_secondary = info["is_secondary"]
        tileset.uses_emerald_counts = info["uses_emerald_counts"]
        meta_symbol = info["metatiles_symbol"]
        attr_symbol = info["attributes_symbol"]
        if not meta_symbol or not attr_symbol:
            tileset.error = "headers.h struct is missing .metatiles or .metatileAttributes"
            resolved[name] = tileset
            continue
        if meta_symbol not in incbins:
            tileset.error = f"{meta_symbol} has no INCBIN path in metatiles.h"
            resolved[name] = tileset
            continue
        if attr_symbol not in incbins:
            tileset.error = f"{attr_symbol} has no INCBIN path in metatiles.h"
            resolved[name] = tileset
            continue
        meta_path = resolve_repo_path(root, incbins[meta_symbol])
        attr_path = resolve_repo_path(root, incbins[attr_symbol])
        tileset.metatiles_path = meta_path
        tileset.attributes_path = attr_path
        if not meta_path.is_file():
            tileset.error = f"missing {meta_path.relative_to(root)}"
            resolved[name] = tileset
            continue
        if not attr_path.is_file():
            tileset.error = f"missing {attr_path.relative_to(root)}"
            resolved[name] = tileset
            continue
        meta_size = meta_path.stat().st_size
        attr_size = attr_path.stat().st_size
        fmt, count = infer_attribute_format(meta_size, attr_size)
        tileset.metatile_count = count
        tileset.attr_size = attr_size
        tileset.attr_format = fmt
        resolved[name] = tileset
    return resolved


def effective_split(layout_fmt: str, tileset: ResolvedTileset, constants: dict) -> tuple:
    """Return (split, reason) matching GetNumMetatilesInPrimary."""
    if tileset.uses_emerald_counts:
        return constants["NUM_METATILES_IN_PRIMARY"], "usesEmeraldCounts"
    if layout_fmt == "frlg":
        return constants["NUM_METATILES_IN_PRIMARY_FRLG"], "frlg"
    return constants["NUM_METATILES_IN_PRIMARY"], "emerald"


def behavior_counts(tileset: ResolvedTileset, fmt: str, mask: int) -> Counter:
    """Decode every full metatile with the layout format's attribute width."""
    stride = ATTR_BYTES[fmt]
    data = tileset.attributes_path.read_bytes()
    count = min(tileset.metatile_count, len(data) // stride)
    counts = Counter()
    if fmt == "frlg":
        for (word,) in struct.iter_unpack("<I", data[: count * stride]):
            counts[word & mask] += 1
    else:
        for (word,) in struct.iter_unpack("<H", data[: count * stride]):
            counts[word & mask] += 1
    return counts


def scan_block_file(path: Path, split: int, primary_count: int, secondary_count: int, constants: dict) -> dict:
    data = path.read_bytes()
    if len(data) % 2:
        return {
            "error": f"odd size {len(data)}",
            "bad": 0,
            "total": 0,
            "examples": [],
        }
    id_mask = constants["MAPGRID_METATILE_ID_MASK"]
    num_total = constants["NUM_METATILES_TOTAL"]
    bad = 0
    examples = []
    total = 0
    for (cell,) in struct.iter_unpack("<H", data):
        total += 1
        metatile_id = cell & id_mask
        out = False
        if metatile_id >= num_total:
            out = True
        elif metatile_id < split:
            out = metatile_id >= primary_count
        else:
            out = (metatile_id - split) >= secondary_count
        if out:
            bad += 1
            if len(examples) < 8 and metatile_id not in examples:
                examples.append(metatile_id)
    return {"error": None, "bad": bad, "total": total, "examples": examples}


def function_name_before(text: str, brace_index: int) -> str:
    chunk = strip_comments(text[max(0, brace_index - 1200) : brace_index])
    match = re.search(r"([A-Za-z_]\w*)\s*\([^;{}]*\)\s*$", chunk, re.S)
    if not match:
        return ""
    name = match.group(1)
    if name in C_KEYWORDS:
        return ""
    return name


def scan_c_file(path: Path) -> tuple:
    """Return (function_names, IS_FRLG hits as (line, func, line_text))."""
    text = path.read_text(encoding="utf-8")
    functions = []
    hits = []
    stack = []
    depth = 0
    line = 1
    line_start = 0
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if ch == "\n":
            line += 1
            line_start = i + 1
            i += 1
            continue
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    line += 1
                    line_start = i + 1
                i += 1
            i = min(n, i + 2)
            continue
        if ch == '"':
            i += 1
            while i < n and text[i] != '"':
                if text[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                if text[i] == "\n":
                    line += 1
                    line_start = i + 1
                i += 1
            i += 1
            continue
        if ch == "'":
            i += 1
            while i < n and text[i] != "'":
                if text[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                if text[i] == "\n":
                    line += 1
                    line_start = i + 1
                i += 1
            i += 1
            continue
        if ch == "{":
            name = function_name_before(text, i) if depth == 0 else ""
            if name:
                functions.append(name)
            stack.append(name)
            depth += 1
            i += 1
            continue
        if ch == "}":
            if stack:
                stack.pop()
            depth = max(0, depth - 1)
            i += 1
            continue
        if ch == "_" or ch.isalpha():
            j = i + 1
            while j < n and (text[j].isalnum() or text[j] == "_"):
                j += 1
            if text[i:j] == "IS_FRLG":
                func = ""
                for candidate in reversed(stack):
                    if candidate:
                        func = candidate
                        break
                line_end = text.find("\n", line_start)
                if line_end < 0:
                    line_end = n
                hits.append((line, func, text[line_start:line_end].strip()))
            i = j
            continue
        i += 1
    return functions, hits


def is_decode_function(name: str) -> bool:
    if name in DECODE_FUNCTIONS:
        return True
    return name.startswith("GetAttributeByMetatileIdAndMapLayout")


def layout_label(layout: dict) -> str:
    return layout.get("id") or layout.get("name") or layout.get("blockdata_filepath") or "<unnamed>"


def format_examples(examples: list) -> str:
    if not examples:
        return ""
    shown = ", ".join(f"0x{value:03X}" for value in examples)
    return f" e.g. {shown}"


def print_engine_report(root: Path) -> None:
    print("[engine]")
    expected = [
        "ExtractMetatileAttribute",
        "GetAttributeByMetatileIdAndMapLayout",
        "GetAttributeByMetatileIdAndMapLayoutFrlg",
        "GetNumMetatilesInPrimary",
        "GetNumTilesInPrimary",
    ]
    decode_hits = []
    other_hits = []
    for relative in ("src/fieldmap.c", "src/metatile_behavior.c"):
        path = root / relative
        if not path.is_file():
            die(f"missing {relative}")
        functions, hits = scan_c_file(path)
        if relative == "src/fieldmap.c":
            missing = [name for name in expected if name not in functions]
            if missing:
                die(
                    "could not locate attribute-decoding functions in src/fieldmap.c: "
                    + ", ".join(missing)
                )
            print("  decode functions in src/fieldmap.c: " + ", ".join(expected))
        for line_no, func, line_text in hits:
            record = (relative, line_no, func, line_text)
            if func and is_decode_function(func):
                decode_hits.append(record)
            else:
                other_hits.append(record)
    if decode_hits:
        print("  IS_FRLG inside attribute-decoding functions:")
        for relative, line_no, func, line_text in decode_hits:
            print(f"    {relative}:{line_no}: {func}: {line_text}")
    else:
        print("  IS_FRLG inside ExtractMetatileAttribute,")
        print("  GetAttributeByMetatileIdAndMapLayout*, GetNumMetatilesInPrimary,")
        print("  GetNumTilesInPrimary: none")
        print("  Runtime attribute decode is build-independent.")
    if other_hits:
        print("  IS_FRLG outside those functions:")
        for relative, line_no, func, line_text in other_hits:
            where = func or "<file scope>"
            print(f"    {relative}:{line_no}: {where}: {line_text}")
    print()


def print_histogram(tileset: ResolvedTileset, counts: Counter, value_to_name: dict, name_to_value: dict) -> None:
    print(f"  {tileset.name}")
    print(f"    file: {tileset.describe_file_format()}")
    print(f"    decoded as frlg, {sum(counts.values())} metatiles, {len(counts)} distinct behaviors")
    ranked = sorted(counts.items(), key=lambda item: (-item[1], value_to_name.get(item[0], ""), item[0]))
    print("    top 10:")
    for value, count in ranked[:10]:
        name = value_to_name.get(value, f"UNDEFINED_0x{value:03X}")
        print(f"      {count:5d}  {name}  (0x{value:03X})")
    print("    sanity counts:")
    parts = []
    for name in SANITY_BEHAVIORS:
        value = name_to_value[name]
        parts.append(f"{name}={counts.get(value, 0)}")
    # Wrap the sanity line so it stays readable.
    line = "      "
    for index, part in enumerate(parts):
        piece = part if index == 0 else "  " + part
        if len(line) + len(piece) > 100 and line.strip():
            print(line)
            line = "      " + part
        else:
            line += piece
    if line.strip():
        print(line)


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit FRLG and Emerald metatile attributes used by layouts.json. "
            "Read-only. Exits non-zero when a format, range, or behavior check fails."
        )
    )
    parser.add_argument(
        "--layout-prefix",
        default="",
        help=(
            "Only check layouts whose id, name, or blockdata path starts with this prefix. "
            "The two FRLG behavior histograms are still printed."
        ),
    )
    args = parser.parse_args(argv)

    root = repo_root()
    layouts_path = root / "data" / "layouts" / "layouts.json"
    if not layouts_path.is_file():
        die(f"layouts.json not found under {root} (script must live in tools/indigo_audit)")

    constants = parse_constants(
        [root / "include" / "fieldmap.h", root / "include" / "global.fieldmap.h"]
    )
    value_to_name, name_to_value = parse_behaviors(root / "include" / "constants" / "metatile_behaviors.h")
    headers = parse_tileset_headers(root / "src" / "data" / "tilesets" / "headers.h")
    incbins = parse_incbins(root / "src" / "data" / "tilesets" / "metatiles.h")
    tilesets = resolve_tilesets(root, headers, incbins)

    document = json.loads(layouts_path.read_text(encoding="utf-8"))
    layouts = document.get("layouts", [])
    if not isinstance(layouts, list):
        die("layouts.json has no layouts array")

    print("tile_attr_audit")
    print(f"  root: {root}")
    print(
        "  splits: emerald={emerald} frlg={frlg} total={total} "
        "id_mask=0x{mask:X} behavior emerald=0x{bem:X} frlg=0x{bfr:X}".format(
            emerald=constants["NUM_METATILES_IN_PRIMARY"],
            frlg=constants["NUM_METATILES_IN_PRIMARY_FRLG"],
            total=constants["NUM_METATILES_TOTAL"],
            mask=constants["MAPGRID_METATILE_ID_MASK"],
            bem=constants["METATILE_ATTR_BEHAVIOR_MASK"],
            bfr=constants["METATILE_ATTR_BEHAVIOR_MASK_FRLG"],
        )
    )
    print(f"  defined behaviors: {len(name_to_value)} MB_* values in metatile_behaviors.h")
    if args.layout_prefix:
        print(f"  layout prefix: {args.layout_prefix}")
    print()

    skipped_missing = 0
    skipped_prefix = 0
    checked = []
    for layout in layouts:
        if not isinstance(layout, dict):
            continue
        block_raw = layout.get("blockdata_filepath") or ""
        if not block_raw or not resolve_repo_path(root, block_raw).is_file():
            skipped_missing += 1
            continue
        if not layout_matches(layout, args.layout_prefix):
            skipped_prefix += 1
            continue
        checked.append(layout)

    version_counts = Counter()
    emerald_count_layouts = 0
    format_issues = []
    split_issues = []
    range_issues = []
    range_cells = 0
    used_names = set()

    # Tileset -> set of layout formats that reference it.
    formats_used = defaultdict(set)

    for layout in checked:
        label = layout_label(layout)
        fmt = layout_format(layout)
        version_counts[fmt or f"unknown:{layout.get('layout_version')!r}"] += 1
        primary = tilesets.get(layout.get("primary_tileset") or "")
        secondary = tilesets.get(layout.get("secondary_tileset") or "")

        if fmt is None:
            format_issues.append(
                f"  format: {label} layout_version={layout.get('layout_version')!r} "
                "is not emerald or empty/frlg"
            )

        for role, tileset_name, tileset in (
            ("primary", layout.get("primary_tileset") or "", primary),
            ("secondary", layout.get("secondary_tileset") or "", secondary),
        ):
            if tileset is None:
                format_issues.append(
                    f"  format: {label} {role} tileset {tileset_name!r} "
                    "is not defined in src/data/tilesets/headers.h"
                )
                continue
            used_names.add(tileset.name)
            if tileset.error or tileset.attr_format is None:
                detail = tileset.error or tileset.describe_file_format()
                format_issues.append(
                    f"  format: {label} {role} {tileset.name} {detail}; layout expects {fmt or 'unknown'}"
                )
                continue
            if fmt is not None and tileset.attr_format != fmt:
                format_issues.append(
                    f"  format: {label} version={fmt} {role} {tileset.name} "
                    f"file={tileset.describe_file_format()} expected {fmt}"
                )
            if fmt is not None:
                formats_used[tileset.name].add(fmt)

        if primary is None or primary.error or fmt is None:
            continue
        if primary.metatiles_path is None:
            continue
        split, reason = effective_split(fmt, primary, constants)
        if primary.uses_emerald_counts:
            emerald_count_layouts += 1
        if primary.metatile_count > split:
            format_note = ""
            if reason == "usesEmeraldCounts" and fmt == "frlg":
                format_note = (
                    f"; layout_version frlg would be {constants['NUM_METATILES_IN_PRIMARY_FRLG']} "
                    "without usesEmeraldCounts"
                )
            split_issues.append(
                f"  split: {label} primary {primary.name} has {primary.metatile_count} metatiles, "
                f"exceeds split {split} ({reason}){format_note}"
            )

        if secondary is None or secondary.error or secondary.metatiles_path is None:
            continue
        border_raw = layout.get("border_filepath") or ""
        border_path = resolve_repo_path(root, border_raw) if border_raw else None
        block_path = resolve_repo_path(root, layout["blockdata_filepath"])
        map_scan = scan_block_file(
            block_path, split, primary.metatile_count, secondary.metatile_count, constants
        )
        if border_path is None or not border_path.is_file():
            range_issues.append(f"  range: {label} border.bin missing ({border_raw or 'no border_filepath'})")
            range_cells += map_scan["bad"]
            if map_scan["error"] or map_scan["bad"]:
                range_issues.append(
                    f"  range: {label} map.bin {map_scan['bad']}/{map_scan['total']}"
                    f"{format_examples(map_scan['examples'])} "
                    f"split={split} ({reason}) primary={primary.metatile_count} "
                    f"secondary={secondary.metatile_count}"
                )
            continue
        border_scan = scan_block_file(
            border_path, split, primary.metatile_count, secondary.metatile_count, constants
        )
        problems = []
        bad_here = 0
        for kind, scan in (("map.bin", map_scan), ("border.bin", border_scan)):
            if scan["error"]:
                problems.append(f"{kind} {scan['error']}")
            elif scan["bad"]:
                problems.append(
                    f"{kind} {scan['bad']}/{scan['total']}{format_examples(scan['examples'])}"
                )
                bad_here += scan["bad"]
        if problems:
            range_cells += bad_here
            range_issues.append(
                f"  range: {label} " + "; ".join(problems) +
                f" split={split} ({reason}) primary={primary.metatile_count} "
                f"secondary={secondary.metatile_count}"
            )

    behavior_issues = []
    undefined_metatiles = 0
    behavior_masks = {
        "emerald": constants["METATILE_ATTR_BEHAVIOR_MASK"],
        "frlg": constants["METATILE_ATTR_BEHAVIOR_MASK_FRLG"],
    }
    decoded_cache = {}

    def counts_for(tileset: ResolvedTileset, fmt: str) -> Counter:
        key = (tileset.name, fmt)
        if key not in decoded_cache:
            decoded_cache[key] = behavior_counts(tileset, fmt, behavior_masks[fmt])
        return decoded_cache[key]

    undefined_tilesets = []
    for name in sorted(formats_used):
        tileset = tilesets[name]
        if tileset.error or tileset.attributes_path is None:
            continue
        for fmt in sorted(formats_used[name]):
            # A format mismatch already records that the engine would stride
            # this file wrong. Still decode with the layout format, which is
            # what ExtractMetatileAttribute does, and report values it would
            # not find in metatile_behaviors.h.
            if tileset.metatile_count == 0:
                continue
            stride = ATTR_BYTES[fmt]
            if tileset.attr_size < stride:
                behavior_issues.append(
                    f"  undefined: {name} ({fmt} decode) attribute file has "
                    f"{tileset.attr_size} bytes, shorter than one {fmt} attribute"
                )
                undefined_tilesets.append(name)
                continue
            counts = counts_for(tileset, fmt)
            bad = [(value, count) for value, count in counts.items() if value not in value_to_name]
            if not bad:
                continue
            bad.sort(key=lambda item: (-item[1], item[0]))
            total_bad = sum(count for _, count in bad)
            undefined_metatiles += total_bad
            undefined_tilesets.append(name)
            rendered = ", ".join(f"0x{value:03X} x{count}" for value, count in bad)
            behavior_issues.append(
                f"  undefined: {name} ({fmt} decode, {sum(counts.values())} metatiles) {rendered}"
            )

    print("[format]")
    if format_issues:
        print("\n".join(format_issues))
    else:
        print("  none")
    print()
    print("[split]")
    if split_issues:
        print("\n".join(split_issues))
    else:
        print("  none")
    print()
    print("[range]")
    if range_issues:
        print("\n".join(range_issues))
    else:
        print("  none")
    print()
    print("[behavior]")
    if behavior_issues:
        print("\n".join(behavior_issues))
    else:
        print("  none")
    print()

    print("[histogram]")
    print("  FRLG-format behavior histogram, top 10 by count (labeled by MB_* name)")
    for name in HISTOGRAM_TILESETS:
        tileset = tilesets.get(name)
        if tileset is None or tileset.error or tileset.attributes_path is None:
            detail = "not found" if tileset is None else (tileset.error or "no attribute file")
            print(f"  {name}: {detail}")
            continue
        counts = counts_for(tileset, "frlg")
        print_histogram(tileset, counts, value_to_name, name_to_value)
    print()

    print_engine_report(root)

    format_by_tileset = Counter()
    for name in used_names:
        tileset = tilesets[name]
        format_by_tileset[tileset.attr_format or "unknown"] += 1

    # A tileset listed twice because two layouts use it is one issue.
    unique_undefined = sorted(set(undefined_tilesets))
    total_issues = (
        len(format_issues) + len(split_issues) + len(range_issues) + len(unique_undefined)
    )

    print("[summary]")
    print(f"  layouts checked: {len(checked)}")
    for key in sorted(version_counts, key=lambda item: str(item)):
        print(f"    {key}: {version_counts[key]}")
    print(f"  layouts skipped (no blockdata file): {skipped_missing}")
    if args.layout_prefix:
        print(f"  layouts skipped by --layout-prefix: {skipped_prefix}")
    print(f"  tilesets used: {len(used_names)}")
    for key in ("emerald", "frlg", "unknown"):
        if format_by_tileset[key] or key != "unknown":
            print(f"    {key}: {format_by_tileset[key]}")
    print(
        "  layouts whose primary sets usesEmeraldCounts "
        f"(split forced to {constants['NUM_METATILES_IN_PRIMARY']}): {emerald_count_layouts}"
    )
    print(f"  format mismatches: {len(format_issues)}")
    print(f"  primary exceeds split: {len(split_issues)}")
    print(f"  layouts with out-of-range cells: {len(range_issues)} ({range_cells} cells)")
    print(
        f"  tilesets with undefined behavior: {len(unique_undefined)} "
        f"({undefined_metatiles} metatiles)"
    )
    print(f"  total issues: {total_issues}")
    return 1 if total_issues else 0


if __name__ == "__main__":
    sys.exit(main())
