# Seals and Wardens

**Engine** (`AGENTS.md`). Eight Seals, granted by Wardens. **Seal and Warden names are provisional and may be refactored.**

**Canon.** Badges license wartime field skills (HM moves) and command of traded Pokémon. That gate replaces compelled obedience. The bible does not name the eight, their cities, or their moves.

**Decision.** In this game, Seals are those badges: `FLAG_BADGE01_GET` through `FLAG_BADGE08_GET`. HM gating is the existing badge-flag checks in `src/field_move.c`. The license column remains an example and is not retuned yet. `GetSealCount` is not a stub; it counts `FLAG_BADGE01_GET` through `FLAG_BADGE08_GET`.

**Proposed.** The whole table below: names, the Warden list, and the license column. Before the League the Seals are cloth tokens from local battle masters. The League's metal badges are the Seals struck anew. Each Seal also raises the level of traded Pokémon that will obey. The license column is an example only. See [mechanics.md](mechanics.md).

| # | Seal | Warden | City | License (example only) | Who the person is |
| --- | --- | --- | --- | --- | --- |
| 1 | Spark | Wattson | Mauville | Flash | Canon character (young Hoenn soldier). His seat as Warden is P. |
| 2 | Tide | Commodore Juan | Slateport | Surf | P cameo. |
| 3 | Sprout | Elder Li | Violet | Rock Smash | P cameo. |
| 4 | Apricorn | Kurt | Azalea | Strength | Canon character (young Apricorn smith). His seat as Warden is P. |
| 5 | Rime | Pryce | Mahogany | Whirlpool | P cameo. |
| 6 | Thunder | Lt. Surge | Vermilion | Cut | Canon character. His seat as Warden is P. |
| 7 | Veil | Koga's father | Fuchsia | Fly | P. Kid Koga is a separate P cameo. |
| 8 | Earth | Madame Sakaki of Viridian | Viridian | Waterfall, Dive | P name for a Canon role: Giovanni's mother. See [world.md](world.md). |

Chapter where each Seal is granted: 1–2 in Ch. 2, 3 in Ch. 4, 4 in Ch. 5, 5 in Ch. 7, 6 in Ch. 9, 7 in Ch. 14, 8 in Ch. 16. Those placements are Proposed.

## Rematches

Seal leader rematches survive, with no rewards for now. Rewards are later work. Do not design a reward table.

## What the code does today

**Code.** Scripts and battle code key off those Seal flags, `FLAG_BADGE01_GET` through `FLAG_BADGE08_GET` in `include/constants/flags.h`. `GetSealCount` in `src/seals.c` counts them. HM checks are `HasBadgeForFieldMove` in `src/field_move.c`, and they are done. Traded-mon obedience goes through `src/battle_util.c` (`GetSealCount` / `GetCurrentLevelCap`). The do-not-retune note is in [mechanics.md](mechanics.md).

**Code.** The retired 18-gym system is `src/indigo.c` (`NUM_INDIGO_GYMS` is 18 in `include/constants/flags.h`). On the Emerald build (`!IS_FRLG`) that file is a stub: counts return 0, `HasIndigoType` and `HasIndigoFieldMove` return false, and `TryGiveIndigoFieldMoves` returns 0. It is stubbed so Emerald compiles. It is not the Seal system. Do not extend it into one.
