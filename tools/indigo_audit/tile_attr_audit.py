#!/usr/bin/env python3
"""Read-only audit of metatile attributes for one build's active maps.

Layouts with layout_version "frlg" (and only those) are decoded as FRLG:
metatile_attributes.bin is a u32 per metatile, behavior in bits 0-8.
Every other layout, including a missing layout_version, is Emerald: u16 per
metatile, behavior in METATILE_ATTR_BEHAVIOR_MASK.

The primary/secondary id split follows GetNumMetatilesInPrimary in
src/fieldmap.c. usesEmeraldCounts on the primary tileset forces
NUM_METATILES_IN_PRIMARY (512). Otherwise an FRLG layout uses
NUM_METATILES_IN_PRIMARY_FRLG (640) and an Emerald layout uses 512.
Attribute width does not follow usesEmeraldCounts; it follows isFrlg only.

Which layouts are checked depends on --build. emerald (the default) drops
maps in the Sinnoh groups listed in tools/mapjson/emerald_excluded_groups.json.
firered keeps maps whose region is REGION_KANTO. A layout is active when an
active map's "layout" field names it. Inactive layouts are reported as info.

A behavior is undefined when it has no MB_* name, or when it is greater than
or equal to NUM_METATILE_BEHAVIORS (that would index past sTileBitAttributes).
Only undefined behaviors on metatiles that an active map.bin or border.bin
cell references are errors.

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
    "MB_HEADBUTT_TREE",
    "MB_WATER_NORTH_ARROW_WARP",
    "MB_BRIDGE_OVER_ICE",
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
    "MAPGRID_COLLISION_MASK",
    "METATILE_ATTR_BEHAVIOR_MASK",
    "METATILE_ATTR_BEHAVIOR_MASK_FRLG",
)

# Pond / ocean / deep water and the other tiles the engine treats as water.
# Water doors and arrow warps are left out; those are warps, not this check.
WATER_BEHAVIOR_NAMES = (
    "MB_POND_WATER",
    "MB_INTERIOR_DEEP_WATER",
    "MB_DEEP_WATER",
    "MB_WATERFALL",
    "MB_SOOTOPOLIS_DEEP_WATER",
    "MB_OCEAN_WATER",
    "MB_PUDDLE",
    "MB_SHALLOW_WATER",
    "MB_NO_SURFACING",
    "MB_UNUSED_SOOTOPOLIS_DEEP_WATER",
    "MB_UNUSED_SOOTOPOLIS_DEEP_WATER_2",
    "MB_SEAWEED",
    "MB_SEAWEED_NO_SURFACING",
    "MB_FAST_WATER",
    "MB_CYCLING_ROAD_WATER",
    "MB_EASTWARD_CURRENT",
    "MB_WESTWARD_CURRENT",
    "MB_NORTHWARD_CURRENT",
    "MB_SOUTHWARD_CURRENT",
)

BUILDS = ("emerald", "firered")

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
    """Return (value_to_name, name_to_value, NUM_METATILE_BEHAVIORS)."""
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
    num_behaviors = names.get("NUM_METATILE_BEHAVIORS")
    if not isinstance(num_behaviors, int):
        die(f"{path}: missing NUM_METATILE_BEHAVIORS")
    return value_to_name, name_to_value, num_behaviors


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


def load_behavior_table(tileset: ResolvedTileset, fmt: str, mask: int) -> list:
    """Decode every full metatile with the layout format's attribute width."""
    stride = ATTR_BYTES[fmt]
    data = tileset.attributes_path.read_bytes()
    count = min(tileset.metatile_count, len(data) // stride)
    if fmt == "frlg":
        return [word & mask for (word,) in struct.iter_unpack("<I", data[: count * stride])]
    return [word & mask for (word,) in struct.iter_unpack("<H", data[: count * stride])]


def behavior_counts(tileset: ResolvedTileset, fmt: str, mask: int) -> Counter:
    return Counter(load_behavior_table(tileset, fmt, mask))


def behavior_is_defined(value: int, value_to_name: dict, num_behaviors: int) -> bool:
    """False when the value is unnamed or would read past sTileBitAttributes."""
    return value < num_behaviors and value in value_to_name


def behavior_label(value: int, value_to_name: dict, num_behaviors: int) -> str:
    if behavior_is_defined(value, value_to_name, num_behaviors):
        return value_to_name[value]
    return f"UNDEFINED_0x{value:03X}"


def scan_block_file(
    path: Path,
    split: int,
    primary_count: int,
    secondary_count: int,
    constants: dict,
    primary_behaviors: list | None = None,
    secondary_behaviors: list | None = None,
    defined=None,
    water_values: set | None = None,
    count_collision: bool = False,
) -> dict:
    """Range-check cells. Optionally record undefined behaviors and collision.

    defined(behavior) -> bool. water_values is the set of water behavior ids.
    Collision bits are MAPGRID_COLLISION_MASK (bits 10-11) on each map.bin cell.
    """
    empty = {
        "error": None,
        "bad": 0,
        "total": 0,
        "examples": [],
        "undefined": Counter(),
        "referenced": {"primary": set(), "secondary": set()},
        "impassable": 0,
        "water_impassable": 0,
    }
    data = path.read_bytes()
    if len(data) % 2:
        empty["error"] = f"odd size {len(data)}"
        return empty
    id_mask = constants["MAPGRID_METATILE_ID_MASK"]
    collision_mask = constants["MAPGRID_COLLISION_MASK"]
    num_total = constants["NUM_METATILES_TOTAL"]
    bad = 0
    examples = []
    total = 0
    undefined = Counter()
    referenced = {"primary": set(), "secondary": set()}
    impassable = 0
    water_impassable = 0
    tables = {"primary": primary_behaviors, "secondary": secondary_behaviors}
    for (cell,) in struct.iter_unpack("<H", data):
        total += 1
        metatile_id = cell & id_mask
        collision = cell & collision_mask
        if count_collision and collision:
            impassable += 1
        out = False
        role = None
        local = None
        if metatile_id >= num_total:
            out = True
        elif metatile_id < split:
            local = metatile_id
            role = "primary"
            out = local >= primary_count
        else:
            local = metatile_id - split
            role = "secondary"
            out = local >= secondary_count
        if out:
            bad += 1
            if len(examples) < 8 and metatile_id not in examples:
                examples.append(metatile_id)
            continue
        table = tables.get(role) if role else None
        if table is None or local is None:
            continue
        referenced[role].add(local)
        if local >= len(table):
            continue
        behavior = table[local]
        if defined is not None and not defined(behavior):
            undefined[(role, local, behavior)] += 1
        if count_collision and collision and water_values and behavior in water_values:
            water_impassable += 1
    return {
        "error": None,
        "bad": bad,
        "total": total,
        "examples": examples,
        "undefined": undefined,
        "referenced": referenced,
        "impassable": impassable,
        "water_impassable": water_impassable,
    }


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


def print_histogram(
    tileset: ResolvedTileset,
    counts: Counter,
    value_to_name: dict,
    name_to_value: dict,
    num_behaviors: int,
) -> None:
    print(f"  {tileset.name}")
    print(f"    file: {tileset.describe_file_format()}")
    print(f"    decoded as frlg, {sum(counts.values())} metatiles, {len(counts)} distinct behaviors")
    ranked = sorted(
        counts.items(),
        key=lambda item: (-item[1], behavior_label(item[0], value_to_name, num_behaviors), item[0]),
    )
    print("    top 10:")
    for value, count in ranked[:10]:
        name = behavior_label(value, value_to_name, num_behaviors)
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


class MapRecord:
    def __init__(self, folder, map_id, name, layout_id, region, group, is_active):
        self.folder = folder
        self.map_id = map_id
        self.name = name
        self.layout_id = layout_id
        self.region = region
        self.group = group
        self.is_active = is_active


def load_group_index(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    index = {}
    if not isinstance(data, dict):
        die(f"{path}: expected an object")
    for key, value in data.items():
        if key == "group_order" or not isinstance(value, list):
            continue
        for name in value:
            index[str(name)] = key
    if not index:
        die(f"{path}: no map groups")
    return index


def load_excluded_groups(path: Path) -> set:
    if not path.is_file():
        die(f"missing {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    groups = data.get("excluded_groups") if isinstance(data, dict) else None
    if not isinstance(groups, list) or not groups:
        die(f"{path}: expected excluded_groups")
    return {str(name) for name in groups}


def map_is_active(build: str, group, region, excluded: set) -> bool:
    """emerald drops Sinnoh groups. firered keeps REGION_KANTO maps."""
    if build == "emerald":
        return group not in excluded
    return region == "REGION_KANTO"


def load_map_records(root: Path, build: str, excluded: set) -> list:
    groups = load_group_index(root / "data" / "maps" / "map_groups.json")
    maps_dir = root / "data" / "maps"
    paths = sorted(p for p in maps_dir.glob("*/map.json") if p.is_file())
    if not paths:
        die(f"no map.json files under {maps_dir}")
    records = []
    for path in paths:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            die(f"{path}: {exc}")
        if not isinstance(doc, dict):
            die(f"{path}: expected an object")
        folder = path.parent.name
        name = str(doc.get("name") or folder)
        group = groups.get(folder)
        if group is None:
            group = groups.get(name)
        region = doc.get("region")
        region = str(region) if region else None
        layout_id = doc.get("layout") or ""
        records.append(
            MapRecord(
                folder=folder,
                map_id=str(doc.get("id") or name),
                name=name,
                layout_id=str(layout_id) if layout_id else "",
                region=region,
                group=group,
                is_active=map_is_active(build, group, region, excluded),
            )
        )
    return records


def inactive_reason(build: str, maps: list) -> str:
    if not maps:
        return "unused by any map"
    names = ", ".join(record.name for record in maps)
    if build == "emerald":
        groups = sorted({record.group or "<no group>" for record in maps})
        return f"Sinnoh-excluded ({', '.join(groups)}; {names})"
    regions = sorted({record.region or "<none>" for record in maps})
    return f"wrong region ({', '.join(regions)}; {names})"


def reason_bucket(reason: str) -> str:
    if reason.startswith("unused"):
        return "unused by any map"
    if reason.startswith("Sinnoh-excluded"):
        return "Sinnoh-excluded"
    if reason.startswith("wrong region"):
        return "wrong region"
    return reason


def render_behavior_errors(hits: dict, num_behaviors: int) -> list:
    """One error line per referenced metatile with an undefined behavior."""
    lines = []
    for tileset_name, fmt, local, behavior in sorted(hits):
        merged = {}
        for detail in hits[(tileset_name, fmt, local, behavior)]:
            slot = merged.setdefault(
                detail["layout"],
                {"maps": detail["maps"], "role": detail["role"], "map.bin": 0, "border.bin": 0},
            )
            slot[detail["file"]] += detail["count"]
            if detail["role"] not in slot["role"].split("/"):
                slot["role"] = slot["role"] + "/" + detail["role"]
        total = 0
        parts = []
        for layout_name in sorted(merged):
            slot = merged[layout_name]
            total += slot["map.bin"] + slot["border.bin"]
            bits = []
            if slot["map.bin"]:
                bits.append(f"map.bin {slot['map.bin']}")
            if slot["border.bin"]:
                bits.append(f"border.bin {slot['border.bin']}")
            parts.append(
                f"{layout_name} ({', '.join(bits)}; {slot['role']}; maps: {slot['maps']})"
            )
        past = ""
        if behavior >= num_behaviors:
            past = f" (>= NUM_METATILE_BEHAVIORS 0x{num_behaviors:03X})"
        lines.append(
            f"  error: {tileset_name} ({fmt}) metatile 0x{local:03X} "
            f"behavior 0x{behavior:03X}{past}: {total} cells; " + "; ".join(parts)
        )
    return lines


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit metatile attributes for the active maps of one build. "
            "Read-only. Exits non-zero only when an active layout has a "
            "format mismatch, an out-of-range cell, or a referenced undefined behavior."
        )
    )
    parser.add_argument(
        "--build",
        choices=BUILDS,
        default="emerald",
        help=(
            "Which maps are active. emerald (default) drops groups in "
            "tools/mapjson/emerald_excluded_groups.json. firered keeps maps "
            "whose region is REGION_KANTO."
        ),
    )
    parser.add_argument(
        "--layout-prefix",
        default="",
        help=(
            "Only report format, range, behavior, and collision results for layouts "
            "whose id, name, or blockdata path starts with this prefix. "
            "Reference tracking still covers every active layout. "
            "The two FRLG behavior histograms are still printed."
        ),
    )
    args = parser.parse_args(argv)
    build = args.build

    root = repo_root()
    layouts_path = root / "data" / "layouts" / "layouts.json"
    if not layouts_path.is_file():
        die(f"layouts.json not found under {root} (script must live in tools/indigo_audit)")

    constants = parse_constants(
        [root / "include" / "fieldmap.h", root / "include" / "global.fieldmap.h"]
    )
    value_to_name, name_to_value, num_behaviors = parse_behaviors(
        root / "include" / "constants" / "metatile_behaviors.h"
    )
    for behavior_name in WATER_BEHAVIOR_NAMES:
        if behavior_name not in name_to_value:
            die(f"metatile_behaviors.h missing {behavior_name}")
    water_values = {name_to_value[behavior_name] for behavior_name in WATER_BEHAVIOR_NAMES}
    headers = parse_tileset_headers(root / "src" / "data" / "tilesets" / "headers.h")
    incbins = parse_incbins(root / "src" / "data" / "tilesets" / "metatiles.h")
    tilesets = resolve_tilesets(root, headers, incbins)
    excluded = load_excluded_groups(root / "tools" / "mapjson" / "emerald_excluded_groups.json")
    map_records = load_map_records(root, build, excluded)

    document = json.loads(layouts_path.read_text(encoding="utf-8"))
    layouts = document.get("layouts", [])
    if not isinstance(layouts, list):
        die("layouts.json has no layouts array")

    maps_for = defaultdict(list)
    for record in map_records:
        if record.layout_id:
            maps_for[record.layout_id].append(record)
    known_layout_ids = {
        layout.get("id") for layout in layouts if isinstance(layout, dict) and layout.get("id")
    }

    behavior_masks = {
        "emerald": constants["METATILE_ATTR_BEHAVIOR_MASK"],
        "frlg": constants["METATILE_ATTR_BEHAVIOR_MASK_FRLG"],
    }
    table_cache = {}

    def table_for(tileset: ResolvedTileset, fmt: str) -> list:
        key = (tileset.name, fmt)
        if key not in table_cache:
            table_cache[key] = load_behavior_table(tileset, fmt, behavior_masks[fmt])
        return table_cache[key]

    def is_defined(value: int) -> bool:
        return behavior_is_defined(value, value_to_name, num_behaviors)

    def maybe_table(tileset, fmt):
        if (
            tileset is None
            or fmt is None
            or tileset.error
            or tileset.attributes_path is None
            or tileset.attr_size < ATTR_BYTES[fmt]
        ):
            return None
        return table_for(tileset, fmt)

    print("tile_attr_audit")
    print(f"  root: {root}")
    print(f"  build: {build}")
    if build == "emerald":
        print("  active rule: every map except groups in tools/mapjson/emerald_excluded_groups.json")
    else:
        print("  active rule: maps with region REGION_KANTO")
    print(
        "  splits: emerald={emerald} frlg={frlg} total={total} "
        "id_mask=0x{mask:X} collision_mask=0x{collision:X} "
        "behavior emerald=0x{bem:X} frlg=0x{bfr:X}".format(
            emerald=constants["NUM_METATILES_IN_PRIMARY"],
            frlg=constants["NUM_METATILES_IN_PRIMARY_FRLG"],
            total=constants["NUM_METATILES_TOTAL"],
            mask=constants["MAPGRID_METATILE_ID_MASK"],
            collision=constants["MAPGRID_COLLISION_MASK"],
            bem=constants["METATILE_ATTR_BEHAVIOR_MASK"],
            bfr=constants["METATILE_ATTR_BEHAVIOR_MASK_FRLG"],
        )
    )
    print(
        f"  defined behaviors: {len(name_to_value)} MB_* names; "
        f"NUM_METATILE_BEHAVIORS=0x{num_behaviors:03X}"
    )
    print(
        "  MB_HEADBUTT_TREE=0x{head:03X} MB_WATER_NORTH_ARROW_WARP=0x{north:03X} "
        "MB_BRIDGE_OVER_ICE=0x{ice:03X}".format(
            head=name_to_value["MB_HEADBUTT_TREE"],
            north=name_to_value["MB_WATER_NORTH_ARROW_WARP"],
            ice=name_to_value["MB_BRIDGE_OVER_ICE"],
        )
    )
    if args.layout_prefix:
        print(f"  layout prefix: {args.layout_prefix}")
    print()

    active_map_count = sum(1 for record in map_records if record.is_active)
    active_layout_count = 0
    inactive_total = 0
    inactive_buckets = Counter()
    inactive_lines = []
    version_counts = Counter()
    emerald_count_layouts = 0
    skipped_missing = 0
    skipped_prefix = 0
    checked = 0
    format_issues = []
    split_issues = []
    range_issues = []
    range_cells = 0
    used_names = set()
    formats_used = defaultdict(set)
    # (tileset, format, local index) referenced by any active layout cell.
    referenced_keys = set()
    undef_hits = defaultdict(list)
    collision_rows = []

    def note_format(in_scope: bool, message: str) -> None:
        if in_scope:
            format_issues.append(message)

    def record_scan(scan, file_kind, primary, secondary, fmt, label, names, in_scope) -> None:
        role_tileset = {"primary": primary, "secondary": secondary}
        for (role, local, behavior), count in scan["undefined"].items():
            tileset = role_tileset.get(role)
            if tileset is None:
                continue
            if in_scope:
                undef_hits[(tileset.name, fmt, local, behavior)].append(
                    {
                        "layout": label,
                        "role": role,
                        "file": file_kind,
                        "count": count,
                        "maps": names,
                    }
                )
        for role, indices in scan["referenced"].items():
            tileset = role_tileset.get(role)
            if tileset is None:
                continue
            for index in indices:
                referenced_keys.add((tileset.name, fmt, index))

    for record in map_records:
        if record.is_active and record.layout_id not in known_layout_ids:
            format_issues.append(
                f"  error: {record.map_id} ({record.name}) layout "
                f"{record.layout_id or '<missing>'} is not in data/layouts/layouts.json"
            )

    for layout in layouts:
        if not isinstance(layout, dict):
            continue
        label = layout_label(layout)
        refs = maps_for.get(layout.get("id") or "", [])
        active_refs = [record for record in refs if record.is_active]
        if not active_refs:
            inactive_total += 1
            reason = inactive_reason(build, refs)
            inactive_buckets[reason_bucket(reason)] += 1
            if layout_matches(layout, args.layout_prefix):
                inactive_lines.append((reason, f"  info: {label}: {reason}"))
            continue

        active_layout_count += 1
        fmt = layout_format(layout)
        version_counts[fmt or f"unknown:{layout.get('layout_version')!r}"] += 1
        in_scope = layout_matches(layout, args.layout_prefix)
        if not in_scope:
            skipped_prefix += 1
        names = ", ".join(record.name for record in active_refs)
        map_suffix = f"; maps: {names}"

        block_raw = layout.get("blockdata_filepath") or ""
        block_path = resolve_repo_path(root, block_raw) if block_raw else None
        if block_path is None or not block_path.is_file():
            skipped_missing += 1
            note_format(
                in_scope,
                f"  error: {label} active layout has no blockdata file "
                f"({block_raw or 'no blockdata_filepath'}){map_suffix}",
            )
            continue
        if in_scope:
            checked += 1

        if fmt is None:
            note_format(
                in_scope,
                f"  error: {label} layout_version={layout.get('layout_version')!r} "
                f"is not emerald or empty/frlg{map_suffix}",
            )

        primary = tilesets.get(layout.get("primary_tileset") or "")
        secondary = tilesets.get(layout.get("secondary_tileset") or "")
        for role, tileset_name, tileset in (
            ("primary", layout.get("primary_tileset") or "", primary),
            ("secondary", layout.get("secondary_tileset") or "", secondary),
        ):
            if tileset is None:
                note_format(
                    in_scope,
                    f"  error: {label} {role} tileset {tileset_name!r} "
                    f"is not defined in src/data/tilesets/headers.h{map_suffix}",
                )
                continue
            if in_scope:
                used_names.add(tileset.name)
            if tileset.error or tileset.attr_format is None:
                detail = tileset.error or tileset.describe_file_format()
                note_format(
                    in_scope,
                    f"  error: {label} {role} {tileset.name} {detail}; "
                    f"layout expects {fmt or 'unknown'}{map_suffix}",
                )
                continue
            if fmt is not None and tileset.attr_format != fmt:
                note_format(
                    in_scope,
                    f"  error: {label} version={fmt} {role} {tileset.name} "
                    f"file={tileset.describe_file_format()} expected {fmt}{map_suffix}",
                )
            if in_scope and fmt is not None:
                formats_used[tileset.name].add(fmt)

        if primary is None or primary.error or fmt is None or primary.metatiles_path is None:
            continue
        split, split_reason = effective_split(fmt, primary, constants)
        if in_scope and primary.uses_emerald_counts:
            emerald_count_layouts += 1
        if primary.metatile_count > split and in_scope:
            format_note = ""
            if split_reason == "usesEmeraldCounts" and fmt == "frlg":
                format_note = (
                    f"; layout_version frlg would be {constants['NUM_METATILES_IN_PRIMARY_FRLG']} "
                    "without usesEmeraldCounts"
                )
            split_issues.append(
                f"  info: {label} primary {primary.name} has {primary.metatile_count} metatiles, "
                f"exceeds split {split} ({split_reason}){format_note}{map_suffix}"
            )
        if secondary is None or secondary.error or secondary.metatiles_path is None:
            continue

        primary_behaviors = maybe_table(primary, fmt)
        secondary_behaviors = maybe_table(secondary, fmt)
        count_collision = fmt == "frlg" and in_scope
        map_scan = scan_block_file(
            block_path,
            split,
            primary.metatile_count,
            secondary.metatile_count,
            constants,
            primary_behaviors,
            secondary_behaviors,
            is_defined,
            water_values if count_collision else None,
            count_collision,
        )
        record_scan(map_scan, "map.bin", primary, secondary, fmt, label, names, in_scope)
        if count_collision and not map_scan["error"]:
            collision_rows.append(
                (label, map_scan["impassable"], map_scan["total"], map_scan["water_impassable"])
            )

        border_raw = layout.get("border_filepath") or ""
        border_path = resolve_repo_path(root, border_raw) if border_raw else None
        if border_path is None or not border_path.is_file():
            if in_scope:
                range_issues.append(
                    f"  error: {label} border.bin missing "
                    f"({border_raw or 'no border_filepath'}){map_suffix}"
                )
                range_cells += map_scan["bad"]
                if map_scan["error"] or map_scan["bad"]:
                    range_issues.append(
                        f"  error: {label} map.bin {map_scan['bad']}/{map_scan['total']}"
                        f"{format_examples(map_scan['examples'])} "
                        f"split={split} ({split_reason}) primary={primary.metatile_count} "
                        f"secondary={secondary.metatile_count}{map_suffix}"
                    )
            continue
        border_scan = scan_block_file(
            border_path,
            split,
            primary.metatile_count,
            secondary.metatile_count,
            constants,
            primary_behaviors,
            secondary_behaviors,
            is_defined,
            None,
            False,
        )
        record_scan(border_scan, "border.bin", primary, secondary, fmt, label, names, in_scope)
        if not in_scope:
            continue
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
                f"  error: {label} " + "; ".join(problems) +
                f" split={split} ({split_reason}) primary={primary.metatile_count} "
                f"secondary={secondary.metatile_count}{map_suffix}"
            )

    behavior_errors = render_behavior_errors(undef_hits, num_behaviors)
    behavior_error_cells = 0
    for details in undef_hits.values():
        behavior_error_cells += sum(detail["count"] for detail in details)

    behavior_info = []
    unref_metatiles = 0
    for name in sorted(formats_used):
        tileset = tilesets[name]
        if tileset.error or tileset.attributes_path is None:
            continue
        for fmt in sorted(formats_used[name]):
            if tileset.metatile_count == 0:
                continue
            stride = ATTR_BYTES[fmt]
            if tileset.attr_size < stride:
                format_issues.append(
                    f"  error: {name} ({fmt} decode) attribute file has "
                    f"{tileset.attr_size} bytes, shorter than one {fmt} attribute"
                )
                continue
            table = table_for(tileset, fmt)
            bad = Counter()
            for index, behavior in enumerate(table):
                if is_defined(behavior):
                    continue
                if (name, fmt, index) in referenced_keys:
                    continue
                bad[behavior] += 1
            if not bad:
                continue
            total_bad = sum(bad.values())
            unref_metatiles += total_bad
            rendered = ", ".join(
                f"0x{value:03X} x{count}" for value, count in sorted(bad.items())
            )
            noun = "metatile" if total_bad == 1 else "metatiles"
            behavior_info.append(
                f"  info: {name} ({fmt}): {total_bad} unreferenced {noun} "
                f"with undefined behavior ({rendered})"
            )

    def counts_for(tileset: ResolvedTileset, fmt: str) -> Counter:
        return Counter(table_for(tileset, fmt))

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
    if behavior_errors or behavior_info:
        if behavior_errors:
            print("\n".join(behavior_errors))
        if behavior_info:
            print("\n".join(behavior_info))
    else:
        print("  none")
    print()

    collision_rows.sort()
    collision_impassable = sum(row[1] for row in collision_rows)
    collision_water = sum(row[3] for row in collision_rows)
    print("[collision]")
    print("  info: map.bin collision bits 10-11 on active FRLG layouts (not a pass/fail)")
    if collision_rows:
        print(
            f"  info: {len(collision_rows)} layouts, impassable cells {collision_impassable}, "
            f"water+impassable cells {collision_water}"
        )
        for label, impassable, total, water_impassable in collision_rows:
            print(
                f"  info: {label}: impassable {impassable}/{total}; "
                f"water+impassable {water_impassable}"
            )
    else:
        print("  none")
    print()

    print("[inactive]")
    if inactive_buckets:
        for bucket in ("unused by any map", "Sinnoh-excluded", "wrong region"):
            if inactive_buckets[bucket]:
                print(f"  {bucket}: {inactive_buckets[bucket]}")
        for bucket, count in sorted(inactive_buckets.items()):
            if bucket not in {"unused by any map", "Sinnoh-excluded", "wrong region"}:
                print(f"  {bucket}: {count}")
    order = {"unused by any map": 0, "Sinnoh-excluded": 1, "wrong region": 2}
    inactive_lines.sort(key=lambda item: (order.get(reason_bucket(item[0]), 9), item[1]))
    if inactive_lines:
        print("\n".join(line for _, line in inactive_lines))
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
        print_histogram(tileset, counts, value_to_name, name_to_value, num_behaviors)
    print()

    print_engine_report(root)

    format_by_tileset = Counter()
    for name in used_names:
        tileset = tilesets[name]
        format_by_tileset[tileset.attr_format or "unknown"] += 1

    error_count = len(format_issues) + len(range_issues) + len(behavior_errors)
    info_count = len(inactive_lines) + len(behavior_info) + len(split_issues)

    print("[summary]")
    print(f"  build: {build}")
    print(f"  active maps: {active_map_count}")
    print(f"  active layouts: {active_layout_count}")
    for key in sorted(version_counts, key=lambda item: str(item)):
        print(f"    {key}: {version_counts[key]}")
    print(f"  inactive layouts: {inactive_total}")
    for bucket in ("unused by any map", "Sinnoh-excluded", "wrong region"):
        if inactive_buckets[bucket]:
            print(f"    {bucket}: {inactive_buckets[bucket]}")
    print(f"  layouts checked: {checked}")
    print(f"  layouts skipped (no blockdata file): {skipped_missing}")
    if args.layout_prefix:
        print(f"  active layouts outside --layout-prefix: {skipped_prefix}")
    print(f"  tilesets used by checked layouts: {len(used_names)}")
    for key in ("emerald", "frlg", "unknown"):
        if format_by_tileset[key] or key != "unknown":
            print(f"    {key}: {format_by_tileset[key]}")
    print(
        "  checked layouts whose primary sets usesEmeraldCounts "
        f"(split forced to {constants['NUM_METATILES_IN_PRIMARY']}): {emerald_count_layouts}"
    )
    print(f"  errors: {error_count}")
    print(f"    format mismatches: {len(format_issues)}")
    print(f"    range errors: {len(range_issues)} ({range_cells} cells)")
    print(
        f"    referenced undefined behaviors: {len(behavior_errors)} "
        f"({behavior_error_cells} cells)"
    )
    print(f"  info: {info_count}")
    print(f"    inactive layouts listed: {len(inactive_lines)}")
    print(
        f"    tilesets with unreferenced undefined behavior: {len(behavior_info)} "
        f"({unref_metatiles} metatiles)"
    )
    print(f"    primary exceeds split: {len(split_issues)}")
    print(
        "  collision (info, active FRLG map.bin, not in the info count): "
        f"layouts={len(collision_rows)} impassable_cells={collision_impassable} "
        f"water_impassable_cells={collision_water}"
    )
    if error_count:
        noun = "error" if error_count == 1 else "errors"
        print(f"  result: failed ({error_count} {noun})")
    else:
        print("  result: ok")
    return 1 if error_count else 0

if __name__ == "__main__":
    sys.exit(main())
