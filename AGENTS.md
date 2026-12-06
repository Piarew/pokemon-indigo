# Pokémon Indigo — agent rules

Private notes live in gitignored `documentation/`. This file is the committed contract.

## Product

- The product is the Emerald build. Default `make` (or `make -j1`) produces `pokeemerald.gba`. Makefile defaults: `GAME_VERSION` EMERALD, `MAP_VERSION` emerald; that build has `IS_FRLG` 0.
- New game: Birch speech (`src/main_menu.c`) → `WarpToTruck()` in `src/new_game.c` → `MAP_INSIDE_OF_TRUCK`. Sgt. Garnet briefs the player, a Hoenn Corporal; `ChooseStarterNoBattle` gives a level-5 Treecko, Torchic, or Mudkip; Running Shoes, the clock, and the Littleroot step-off follow. The lab raid (`TRAINER_UNDERTOW_LAB_CLAY`, then `TRAINER_UNDERTOW_LAB_SLATE`) runs while `VAR_TIDEBOOK_STATE` is 1 and sets it to 2; Route 103 is Indigo's drill, the lab then gives the Field Registry and Garnet's orders set `FLAG_TIDEBOOK_ORDERS_DEVON`, and Oldale onward is vanilla.
- Hoenn is the base map. Johto (`*_hns` maps), Kanto (`*_Frlg` maps), and Indigo City are included as FRLG-format layouts on their own tilesets. The engine selects FRLG vs Emerald metatile attributes per layout via `MapLayout.isFrlg` (`include/global.fieldmap.h`, `src/fieldmap.c`). Do not convert those layouts to Emerald format unless a map has collision problems.
- Sinnoh is excluded from the Emerald build only (files stay in the repo). Exclusion is by map group in `tools/mapjson/emerald_excluded_groups.json`, consumed by `tools/mapjson/mapjson.cpp`. FireRed still includes Sinnoh.
- FireRed remains buildable for comparison / legacy: `make BUILD=firered -j1` → `pokefirered.gba`. It is not the product.

## Story / canon

- Story canon lives in Bard's lore bible (Page), not as a full copy in the repo. Summary of locked engine implications: 8 Seals granted by Wardens; factory balls (Silph/Devon) compel obedience and give no friendship growth; Apricorn balls can hesitate early and grow with trust; Seals gate HMs and the obedience of traded Pokémon; a scripted Lugia choice sets a story flag; dialogue must fit Gen 3 two-line boxes.
- Seals are the existing eight badge flags (`FLAG_BADGE01_GET` through `FLAG_BADGE08_GET`, counted by `GetSealCount`). HM gating is the existing field-move badge gate in `src/field_move.c` (`HasBadgeForFieldMove`); it is done.
- Distilled engineering reference: `docs/story/README.md`. The Pages stay canonical.
- Seal leader rematches survive, with no rewards for now. Seal and Warden names are not locked; they may be refactored.

## Build and checks

- Always `make -j1` (mapjson has a race under parallel make). Load the box toolchain with `. /home/box/tc/env.sh` when on this environment.
- After map/tileset/flag/layout work, `python3 tools/indigo_audit/tile_attr_audit.py` (Emerald, default) and `python3 tools/indigo_audit/tile_attr_audit.py --build firered` must both exit 0. Errors are active-layout format mismatches, out-of-range cells, or referenced undefined behaviors. Info-only findings (unused layouts, unreferenced undefined metatile behaviors) are not failures.
- `make release` remains the ship build (debug off, `DISABLED_ON_RELEASE` features off).

## Git

- Origin: `https://github.com/Piarew/pokemon-indigo.git`. Default branch on GitHub is still `master`.
- **Two long-lived branches:** `emerald` is the trunk for the story pivot / Emerald product. `master` remains the pre-pivot FireRed product line. Do not land Emerald-pivot work on `master`. Do not delete `master`.
- **Start work** from up-to-date `emerald`. Topic branches come off `emerald`:
  - `map/<slug>` — `map.bin`, layouts, tileset collision, warps
  - `feat/<slug>` — engine, QoL, UI
  - `data/<slug>` — wilds, trainers, items, species tables
  - `fix/<slug>` — bugs
  - `upstream/<date>` — RHH merges into `emerald`
- **Land:** fast-forward `emerald` to the topic branch, delete the topic branch, `git push origin emerald`. Delete the remote topic branch if it was pushed. One-commit chores may land directly on `emerald`.
- **Never force-push `emerald` or `master`.**
- **Upstream:** `https://github.com/rh-hideout/pokeemerald-expansion.git`. Merge `upstream/master` into `emerald` (not into `master` for pivot work). Never push to upstream.
- Do not recreate long-lived `qol`, `map-polish`, `import-johto-hs2`, or `import-sinnoh`. Those histories already live on `master`. Leave `origin/prune` alone (unmerged spike-era audio work).
- One concern per commit. Do not mix map.bin polish with engine/QoL/data in the same commit.
- After a finished task, push. This environment can `git push` via `gh` as Piarew.

## Script dialogue

Emerald msgboxes are two lines. Instant text speed is the default, so a third line is unreadable.

- At most two lines per A-button continue.
- `\n` starts the second line of the current box.
- `\p` waits for A (the ▼ prompt), clears the box, and starts a new one.
- Do not use `\l` in player-facing script text. `\l` waits, then scrolls the first line away. Instant speed plus a held A skips that scroll, so the player never sees the line.
- Pattern:

```
	.string "First line of this box.\n"
	.string "Second line of this box.\p"
	.string "Next box, first line.\n"
	.string "Next box, second line.$"
```

- One-line boxes are fine: `.string "Go on.$"`
- Dynmultichoice labels, item names, and other single-line UI strings stay one line.
- When a sentence would need a third line, end the box with `\p` and continue in a new box. Break at a phrase boundary, not mid-word.
- The same two-line rule applies to C `_()` strings shown in a msgbox.

## Known gaps

Do not "fix" these silently. They are accepted for now.

- Headbutt trees (`MB_HEADBUTT_TREE`) have no field action. They stay impassable via map collision bits.
- In the Emerald build, Kanto/Johto hidden-item flags share `FLAG_HIDDEN_ITEM_FRLG_PLACEHOLDER`.
- The 18-gym Indigo system (`src/indigo.c`, `FLAG_INDIGO_*`) is stubbed so the Emerald build compiles. It is not the Seal system. Do not treat it as working product behavior.
- ROM is about 94% full (`pokeemerald.gba` ~93.92% as of the Emerald-build spike). Watch size.
