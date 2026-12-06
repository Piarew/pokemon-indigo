# Metatile attribute audit

`tile_attr_audit.py` is a read-only check that the Emerald build will interpret each layout's metatile attributes the way `src/fieldmap.c` does. It does not build the ROM and it does not modify data.

```
python3 tools/indigo_audit/tile_attr_audit.py
python3 tools/indigo_audit/tile_attr_audit.py --layout-prefix LAYOUT_PALLET
```

`--layout-prefix` limits the format, range, and behavior checks to layouts whose id, name, or blockdata path starts with that string. The two FRLG behavior histograms are always printed.

The script reads `data/layouts/layouts.json`, resolves each tileset through `src/data/tilesets/headers.h` and `src/data/tilesets/metatiles.h`, and infers attribute width from file size (`metatiles.bin` is 16 bytes per metatile; FRLG attributes are 4 bytes, Emerald attributes are 2). An empty `layout_version` is Emerald. A layout fails if either tileset's width disagrees with that version.

The primary/secondary id split matches `GetNumMetatilesInPrimary`: `usesEmeraldCounts` on the primary tileset forces 512 even when `layout_version` is `frlg`. Otherwise an FRLG layout uses 640 and an Emerald layout uses 512. Map and border cells are `u16` values; the metatile id is bits 0-9. Behavior values are checked against `MB_*` in `include/constants/metatile_behaviors.h`.

It also searches `src/fieldmap.c` and `src/metatile_behavior.c` for `IS_FRLG` inside `ExtractMetatileAttribute`, `GetAttributeByMetatileIdAndMapLayout*`, `GetNumMetatilesInPrimary`, and `GetNumTilesInPrimary`. No hit means attribute decoding is chosen at runtime from `MapLayout.isFrlg`, not by the build.

The process exits non-zero when any format mismatch, primary-split overflow, out-of-range map or border cell, or undefined behavior is reported.
