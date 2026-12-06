#!/usr/bin/env python3
"""Generate the Emerald region-map section list.

Writes src/data/region_map/region_map_sections_emerald.json:

  1. The 88 leading Hoenn sections shipped in hoenn_sections.json
     (MAPSEC_LITTLEROOT_TOWN .. MAPSEC_DYNAMIC, from before Sinnoh
     replaced them). Kept first so vanilla Emerald mapsec numbers hold.
  2. Kanto + Johto from the current region_map_sections.json
     (indices 0..162, MAPSEC_PALLET_TOWN .. MAPSEC_EMBEDDED_TOWER),
     minus the alias ids below and minus ids already present in the
     Hoenn prefix (MAPSEC_VICTORY_ROAD, MAPSEC_SECRET_BASE, MAPSEC_DYNAMIC).
  3. The Emerald-only Hoenn sections in emerald_extra_sections.json.

Does not call git. The Hoenn slices are committed next to this script.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOENN_PATH = Path(__file__).resolve().parent / "hoenn_sections.json"
EXTRAS_PATH = Path(__file__).resolve().parent / "emerald_extra_sections.json"
CURRENT_PATH = ROOT / "src/data/region_map/region_map_sections.json"
OUT_PATH = ROOT / "src/data/region_map/region_map_sections_emerald.json"

# MAPSEC_NONE must stay <= 0xFC. METLOC_SPECIAL_EGG is 0xFD.
MAX_SECTIONS = 0xFC

# Inclusive index of MAPSEC_EMBEDDED_TOWER in the current (FireRed) list.
KANTO_JOHTO_LAST = 162
SINNOH_FIRST = 163

# These lose a distinct section id. They keep the target's name and cursor box.
ALIASES = [
    ("MAPSEC_MONEAN_CHAMBER", "MAPSEC_TANOBY_CHAMBERS"),
    ("MAPSEC_LIPTOO_CHAMBER", "MAPSEC_TANOBY_CHAMBERS"),
    ("MAPSEC_WEEPTH_CHAMBER", "MAPSEC_TANOBY_CHAMBERS"),
    ("MAPSEC_DILFORD_CHAMBER", "MAPSEC_TANOBY_CHAMBERS"),
    ("MAPSEC_SCUFIB_CHAMBER", "MAPSEC_TANOBY_CHAMBERS"),
    ("MAPSEC_RIXY_CHAMBER", "MAPSEC_TANOBY_CHAMBERS"),
    ("MAPSEC_VIAPOIS_CHAMBER", "MAPSEC_TANOBY_CHAMBERS"),
    ("MAPSEC_NAVEL_ROCK_FRLG", "MAPSEC_NAVEL_ROCK"),
    ("MAPSEC_BIRTH_ISLAND_FRLG", "MAPSEC_BIRTH_ISLAND"),
    ("MAPSEC_ALTERING_CAVE_FRLG", "MAPSEC_ALTERING_CAVE"),
    ("MAPSEC_TRAINER_TOWER_2", "MAPSEC_TRAINER_TOWER"),
    ("MAPSEC_ROUTE_4_POKECENTER", "MAPSEC_ROUTE_4"),
    ("MAPSEC_ROUTE_10_POKECENTER", "MAPSEC_ROUTE_10"),
]

# Present in both the Hoenn prefix and the current Kanto+Johto block.
# The Hoenn copy stays so vanilla Emerald numbering is unchanged.
ALLOWED_OVERLAP = {
    "MAPSEC_VICTORY_ROAD",
    "MAPSEC_SECRET_BASE",
    "MAPSEC_DYNAMIC",
}

# #define'd in the constants template, same as the FireRed header.
# Not one of the 13 aliases above, and not an absent id.
TEMPLATE_ALIASES = {
    "MAPSEC_KANTO_VICTORY_ROAD": "MAPSEC_VICTORY_ROAD",
}

EXPECTED_HOENN_ENDS = ("MAPSEC_LITTLEROOT_TOWN", "MAPSEC_DYNAMIC")
EXPECTED_EXTRAS = [
    "MAPSEC_AQUA_HIDEOUT",
    "MAPSEC_MAGMA_HIDEOUT",
    "MAPSEC_MIRAGE_TOWER",
    "MAPSEC_BIRTH_ISLAND",
    "MAPSEC_FARAWAY_ISLAND",
    "MAPSEC_ARTISAN_CAVE",
    "MAPSEC_MARINE_CAVE",
    "MAPSEC_UNDERWATER_MARINE_CAVE",
    "MAPSEC_TERRA_CAVE",
    "MAPSEC_UNDERWATER_105",
    "MAPSEC_UNDERWATER_125",
    "MAPSEC_UNDERWATER_129",
    "MAPSEC_DESERT_UNDERPASS",
    "MAPSEC_ALTERING_CAVE",
    "MAPSEC_NAVEL_ROCK",
    "MAPSEC_TRAINER_HILL",
]


def load_sections(path: Path) -> list:
    data = json.loads(path.read_text())
    sections = data["map_sections"]
    if not isinstance(sections, list) or not sections:
        raise SystemExit(f"{path}: map_sections is empty")
    return sections


def main() -> None:
    hoenn = load_sections(HOENN_PATH)
    extras = load_sections(EXTRAS_PATH)
    current = load_sections(CURRENT_PATH)

    if len(hoenn) != 88:
        raise SystemExit(f"expected 88 Hoenn sections, got {len(hoenn)}")
    if (hoenn[0]["id"], hoenn[-1]["id"]) != EXPECTED_HOENN_ENDS:
        raise SystemExit(
            f"Hoenn range is {hoenn[0]['id']}..{hoenn[-1]['id']}, "
            f"expected {EXPECTED_HOENN_ENDS[0]}..{EXPECTED_HOENN_ENDS[1]}"
        )
    extra_ids = [section["id"] for section in extras]
    if extra_ids != EXPECTED_EXTRAS:
        raise SystemExit(f"unexpected Emerald extra sections: {extra_ids}")

    if len(current) < SINNOH_FIRST + 1:
        raise SystemExit(f"current section list is shorter than {SINNOH_FIRST + 1}")
    if current[0]["id"] != "MAPSEC_PALLET_TOWN":
        raise SystemExit(f"current[0] is {current[0]['id']}, expected MAPSEC_PALLET_TOWN")
    if current[KANTO_JOHTO_LAST]["id"] != "MAPSEC_EMBEDDED_TOWER":
        raise SystemExit(
            f"current[{KANTO_JOHTO_LAST}] is {current[KANTO_JOHTO_LAST]['id']}, "
            "expected MAPSEC_EMBEDDED_TOWER"
        )
    if current[SINNOH_FIRST]["id"] != "MAPSEC_TWINLEAF_TOWN":
        raise SystemExit(
            f"current[{SINNOH_FIRST}] is {current[SINNOH_FIRST]['id']}, "
            "expected MAPSEC_TWINLEAF_TOWN"
        )
    if current[-1]["id"] != "MAPSEC_ROCK_PEAK_RUINS":
        raise SystemExit(f"current[-1] is {current[-1]['id']}, expected MAPSEC_ROCK_PEAK_RUINS")

    alias_map = dict(ALIASES)
    if len(alias_map) != len(ALIASES):
        raise SystemExit("duplicate alias ids")
    alias_ids = set(alias_map)

    sections = []
    seen = set()

    def add(section: dict) -> None:
        sid = section["id"]
        if sid in seen:
            raise SystemExit(f"duplicate section id {sid}")
        seen.add(sid)
        sections.append(section)

    for section in hoenn:
        add(section)

    overlapped = set()
    removed_aliases = set()
    for section in current[: KANTO_JOHTO_LAST + 1]:
        sid = section["id"]
        if sid in alias_ids:
            removed_aliases.add(sid)
            continue
        if sid in seen:
            if sid not in ALLOWED_OVERLAP:
                raise SystemExit(f"unexpected overlap with Hoenn sections: {sid}")
            overlapped.add(sid)
            continue
        add(section)

    if removed_aliases != alias_ids:
        missing = alias_ids - removed_aliases
        raise SystemExit(f"alias ids not in current Kanto+Johto: {sorted(missing)}")
    if overlapped != ALLOWED_OVERLAP:
        raise SystemExit(f"overlap set is {sorted(overlapped)}, expected {sorted(ALLOWED_OVERLAP)}")

    for section in extras:
        add(section)

    for source, target in ALIASES:
        if target not in seen:
            raise SystemExit(f"alias target {target} is not a section ({source})")
        if source in seen:
            raise SystemExit(f"alias {source} is still a real section")

    absent = [section["id"] for section in current[SINNOH_FIRST:]]
    if len(absent) != len(set(absent)):
        raise SystemExit("duplicate Sinnoh section ids")
    # MAPSEC_KANTO_VICTORY_ROAD stays a #define to MAPSEC_VICTORY_ROAD.
    if (
        "MAPSEC_KANTO_VICTORY_ROAD" not in alias_map
        and "MAPSEC_KANTO_VICTORY_ROAD" not in TEMPLATE_ALIASES
        and "MAPSEC_KANTO_VICTORY_ROAD" not in seen
    ):
        absent.append("MAPSEC_KANTO_VICTORY_ROAD")
    if "MAPSEC_KANTO_VICTORY_ROAD" in absent:
        raise SystemExit("MAPSEC_KANTO_VICTORY_ROAD is aliased and must not be absent")

    absent_set = set(absent)
    if absent_set & seen:
        raise SystemExit(f"absent ids are also sections: {sorted(absent_set & seen)}")
    if absent_set & alias_ids:
        raise SystemExit(f"absent ids are also aliases: {sorted(absent_set & alias_ids)}")

    if len(sections) > MAX_SECTIONS:
        raise SystemExit(f"{len(sections)} sections exceeds {MAX_SECTIONS}")
    if len(sections) != len(seen):
        raise SystemExit("internal duplicate-id check failed")

    mapsec_none = len(sections)
    if mapsec_none > 0xFC:
        raise SystemExit(f"MAPSEC_NONE would be {mapsec_none:#x}, above 0xFC")

    out = {
        "comment": (
            "Generated by tools/indigo_mapsec/gen_emerald_mapsecs.py. "
            "Do not edit by hand. Emerald build only; FireRed keeps "
            "region_map_sections.json."
        ),
        "map_sections": sections,
        "aliases": [{"id": source, "target": target} for source, target in ALIASES],
        "absent": absent,
    }
    OUT_PATH.write_text(json.dumps(out, indent=2) + "\n")
    print(
        f"wrote {OUT_PATH.relative_to(ROOT)}: "
        f"{len(sections)} sections, MAPSEC_NONE={mapsec_none} ({mapsec_none:#x}), "
        f"{len(ALIASES)} aliases, {len(absent)} absent"
    )


if __name__ == "__main__":
    main()
