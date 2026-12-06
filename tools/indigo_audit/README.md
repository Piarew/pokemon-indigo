# Metatile attribute audit

`tile_attr_audit.py` is a read-only check that one build's active layouts will be interpreted the way `src/fieldmap.c` does. It does not build the ROM and it does not modify data.

```
python3 tools/indigo_audit/tile_attr_audit.py
python3 tools/indigo_audit/tile_attr_audit.py --build firered
python3 tools/indigo_audit/tile_attr_audit.py --layout-prefix LAYOUT_PALLET
```

`--build` chooses the active maps. The default is `emerald`. `firered` is the other value. Attribute width still comes from each layout's `layout_version` (empty means Emerald). The engine report is not build-specific: attribute decoding follows `MapLayout.isFrlg` at runtime.

## Active maps and layouts

An active layout is one named by an active map's `layout` field.

* `emerald`: every `data/maps/*/map.json`, except maps whose group in `data/maps/map_groups.json` is listed in `tools/mapjson/emerald_excluded_groups.json`. Those groups are the Sinnoh maps the Emerald build does not ship.
* `firered`: maps whose `region` is `REGION_KANTO`. Hoenn maps (`REGION_HOENN`) are inactive. Sinnoh maps in this tree are tagged `REGION_KANTO`, so they stay active for the FireRed build.

Layouts that no active map references are printed under `[inactive]` as info, with one of these reasons:

* `unused by any map` — nothing in `data/maps/*/map.json` names the layout. `LAYOUT_UNUSED_OUTDOOR_AREA` and the `LAYOUT_RS_SAFARI_ZONE_*` layouts are in this set.
* `Sinnoh-excluded` — emerald build, and every map that uses the layout is in an excluded Sinnoh group.
* `wrong region` — firered build, and every map that uses the layout has a region other than `REGION_KANTO`.

Inactive layouts are not format-checked or range-checked, and they do not count as errors.

## Checks

`--layout-prefix` limits the format, range, behavior-error, collision, and inactive listing to layouts whose id, name, or blockdata path starts with that string. Cells from every active layout are still scanned, so a metatile used outside the prefix is not reported as unreferenced. The two FRLG behavior histograms are always printed. The summary's active map and layout counts are for the whole chosen build.

The script reads `data/layouts/layouts.json`, resolves each tileset through `src/data/tilesets/headers.h` and `src/data/tilesets/metatiles.h`, and infers attribute width from file size (`metatiles.bin` is 16 bytes per metatile; FRLG attributes are 4 bytes, Emerald attributes are 2). An active layout fails when either tileset's width disagrees with that version.

The primary/secondary id split matches `GetNumMetatilesInPrimary`: `usesEmeraldCounts` on the primary tileset forces 512 even when `layout_version` is `frlg`. Otherwise an FRLG layout uses 640 and an Emerald layout uses 512. Map and border cells are `u16` values; the metatile id is bits 0-9. A primary tileset larger than that split is reported as info and does not fail the run.

Behavior values come from `MB_*` in `include/constants/metatile_behaviors.h`. A value is undefined when it has no `MB_*` name, or when it is greater than or equal to `NUM_METATILE_BEHAVIORS` (that index would read past `sTileBitAttributes` in `src/metatile_behavior.c`). For each tileset used by a checked active layout, the script decodes every metatile, then scans active `map.bin` and `border.bin` cells with the same split. Undefined behaviors on metatiles that a checked layout actually references are errors: the line names the metatile, the behavior, the cell counts, and the active map names. Undefined behaviors on metatiles that no active cell references are info, one count per tileset.

`[collision]` is info only, for active FRLG layouts, and it does not pass or fail. For each such layout it counts `map.bin` cells whose collision bits (bits 10-11) are non-zero, and how many of those cells also use a water behavior (`MB_POND_WATER`, `MB_OCEAN_WATER`, `MB_DEEP_WATER`, `MB_INTERIOR_DEEP_WATER`, `MB_WATERFALL`, `MB_SOOTOPOLIS_DEEP_WATER`, `MB_SHALLOW_WATER`, `MB_PUDDLE`, `MB_NO_SURFACING`, seaweed, fast water, cycling-road water, and the four currents). `MB_NORMAL`, `MB_TALL_GRASS`, and those water behaviors are not treated as failures. Walk-through stair and door behaviors are not a separate check; a cell that uses one is included in the impassable count when its collision bits are set.

The script also searches `src/fieldmap.c` and `src/metatile_behavior.c` for `IS_FRLG` inside `ExtractMetatileAttribute`, `GetAttributeByMetatileIdAndMapLayout*`, `GetNumMetatilesInPrimary`, and `GetNumTilesInPrimary`. No hit means attribute decoding is chosen at runtime from `MapLayout.isFrlg`, not by the build.

The process exits 0 when there are no errors. It exits non-zero only when an active layout has a format mismatch, an active layout has an out-of-range map or border cell, or an active cell references a metatile whose behavior is undefined. Info (inactive layouts, unreferenced undefined behaviors, collision counts, a primary larger than the split) does not change the exit code. A usage or parse failure exits 2.
