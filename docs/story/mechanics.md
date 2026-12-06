# Mechanics

Engineering rules for balls, Seals, the Lugia choice, and dialogue. Story context is in [world.md](world.md). Chapter beats are in [chapters.md](chapters.md).

## Factory balls and Apricorn balls

**Canon** (bible, and the draft rows tagged Canon).

- Factory balls (Silph and Devon) force a Pokémon to obey whoever caught it, whatever the order. A factory-ball Lugia must sink a navy ship.
- Apricorn balls: the Pokémon obeys out of trust and can refuse. An Apricorn Lugia will not sink a navy ship.
- After the treaty, new balls are built without compulsion. See [world.md](world.md). Whether Pokémon already in factory balls are freed is unspecified.
- Tumblestone balls exist. Gameplay for them is unspecified.

**Proposed** (draft, "How it plays"):

> You begin with Devon-issue balls, so your party never disobeys but earns no friendship bonuses. Indigo's Apricorns and Kurt's craft let you build a party that sometimes hesitates and, once trust is high, fights harder (extra crits, surviving a hit). By the Settling, most of your team is Apricorn-caught. How this is built is for the Code bot to decide.

`AGENTS.md` already lists two of those effects as locked engine implications: factory balls give no friendship growth; Apricorn balls can hesitate early and grow with trust. The extra crits, the survive-a-hit effect, and "most of the team is Apricorn-caught by the Settling" stay Proposed. The factory vs Apricorn split is implemented in `src/ball_trust.c` and `src/battle_util.c`. Formulas for the still-Proposed effects stay out of this distill.

## Seals as licenses

**Canon** (bible, "Badges as licenses"). Badges license wartime field skills (HM moves such as Surf, Fly, Strength) and command of traded Pokémon. Badge-gated obedience replaces compulsion: trust earned instead of forced.

**Decision.** In this game, Seals are those badges: the same eight flags, `FLAG_BADGE01_GET` through `FLAG_BADGE08_GET` (`GetSealCount` in `src/seals.c`). HM gating is the existing table in `src/field_move.c` (`HasBadgeForFieldMove` / `BADGE_UNLOCK`). It is done. The per-Seal HM column in [seals.md](seals.md) remains an example only. Do not retune `gFieldMoveInfo` to that column until the licenses are locked.

**Proposed** (draft). Before the League, the Seals are the same licenses, issued as cloth tokens by local battle masters. The League's metal badges are those Seals struck anew. Each Seal also raises the level of traded Pokémon that will obey. Story obedience level numbers stay with the draft. The example column is not the license map.

## Lugia choice

**Canon.** A factory-ball Lugia is forced to sink a navy ship. An Apricorn-ball Lugia can refuse, and will not.

**Proposed** (Chapter 8). Captain Russet holds Lugia in a factory ball and sinks Hoenn ships in the strait. After he falls, Admiral Coralie orders a Devon-ball claim. Indigo offers an Apricorn. That Apricorn frees this Lugia: the compulsion breaks, and Lugia refuses the order to sink Kanto's fleet. The Devon option leads to the same outcome after Indigo scolds the player. The draft's own blank list says both choices end the same way. Canon supplies the Lugia example only. Russet, the Whirl Islands, and Coralie are Proposed.

**Engine** (`AGENTS.md`). The scripted choice sets a story flag.

**Proposed flag name:** `FLAG_STORY_LUGIA_APRICORN`. It is not defined in `include/constants/flags.h` (no `FLAG_STORY_*` symbols there). Set it if the player chooses the Apricorn. What else it gates is unspecified.

## Dialogue limits

**Canon / engine.** Gen 3 text boxes. Dialogue is short two-line beats. Instant text speed is the default, so a third line is unreadable.

- At most two lines per A-press.
- `\n` starts the second line of the current box. `\p` waits for A, clears, and starts a new box.
- Never use `\l` in player-facing script text.
- The same two-line rule applies to C `_()` strings shown in a msgbox.

The full pattern, including one-line boxes and dynmultichoice labels, is in `AGENTS.md` under "Script dialogue". Follow that section. Do not invent a second pattern here.

**Code.** ROM is about 94% full (`pokeemerald.gba` ~93.92% as of the Emerald-build spike, per `AGENTS.md`). Watch size. Large new assets and long scripts are a space risk.

## Mechanic → likely code touchpoints

Hints only. These files are today's Emerald rules. The wartime ball split (factory vs Apricorn) is in `src/ball_trust.c` and `src/battle_util.c`. Seals are the eight `FLAG_BADGE01_GET` through `FLAG_BADGE08_GET` flags. Player-facing strings say "Seal" on Emerald; FireRed keeps "Badge" via `IS_FRLG`.

| Mechanic | Hint |
| --- | --- |
| Obedience check | `src/battle_util.c` `GetAttackerObedienceForAction`. `B_OBEDIENCE_MECHANICS` is `GEN_LATEST` in `include/config/battle.h`, so a mon with your OT is still checked. Emerald (`!IS_FRLG`) uses `GetSealCount` / `GetCurrentLevelCap` (`src/seals.c`, `src/caps.c`), not the old 10/20/…/80 badge ladder. Your own catch follows the ball split (`MonIsFactoryBound`): a factory ball obeys; an Apricorn ball obeys from trust and can loaf. A traded mon obeys when `GetSealCount()` is `NUM_SEALS`; otherwise `obedienceLevel` is `GetCurrentLevelCap`. FireRed still uses `GetCurrentLevelCap`, and that auto cap uses the Indigo gym count. These are today's code, not a locked story ladder. |
| Level cap (separate from obedience) | `src/caps.c` `GetCurrentLevelCap`. `B_LEVEL_CAP_TYPE` is `LEVEL_CAP_VARIABLE` in `include/config/caps.h`. When `B_LEVEL_CAP_VARIABLE` is 0, Emerald uses `GetSealCount()` and FireRed uses `CountIndigoGyms()`. The flag-list table in that function names the same badge flags, then `FLAG_IS_CHAMPION`. That flag's comment in `include/constants/flags.h` says it seems related to linking. Do not treat the cap table, or `FLAG_IS_CHAMPION`, as the Seal license table or the first-Champion flag. |
| Friendship | `src/pokemon.c` `AdjustFriendship`, `CalculateFriendshipBonuses`, and `ShouldSkipFriendshipChange`. On Emerald, `CalculateFriendshipBonuses` gives a factory-bound mon no friendship growth. |
| Ball stored on a mon | `src/pokemon.c` writes the `pokeball` field. The accessor is `MON_DATA_POKEBALL` in `include/pokemon.h`. |
| Item ids | `include/constants/items.h`: `ITEM_POKE_BALL`, `ITEM_GREAT_BALL`, `ITEM_ULTRA_BALL`, `ITEM_MASTER_BALL`; Kurt balls `ITEM_LEVEL_BALL`, `ITEM_LURE_BALL`, `ITEM_MOON_BALL`, `ITEM_FRIEND_BALL`, `ITEM_LOVE_BALL`, `ITEM_FAST_BALL`, `ITEM_HEAVY_BALL`; apricorns `ITEM_RED_APRICORN` through `ITEM_BLACK_APRICORN`. No Devon-issue ball id. Factory vs Apricorn is `IsFactoryBall` / `IsApricornBall` in `src/ball_trust.c`. |
| HM badge gate | `src/field_move.c` `HasBadgeForFieldMove` is the HM license check, and it is done. `gFieldMoveInfo[].arg` is an index added to `FLAG_BADGE01_GET`. Those flags are the Seals. On Emerald, Cut, Flash, Rock Smash, Strength, Surf, Fly, Dive, and Waterfall use `BADGE_UNLOCK`. |
| Surf terrain | `src/metatile_behavior.c` `MetatileBehavior_IsSurfableWaterOrUnderwater`, `MetatileBehavior_IsSurfableAndNotWaterfall`. Terrain checks, not the license rule. |
| Badge flag block | `include/constants/flags.h` `FLAG_BADGE01_GET` through `FLAG_BADGE08_GET` are the Seals. `NUM_BADGES` is that span. `GetSealCount` counts how many are set. |
| Retired 18-gym system | `src/indigo.c`, Emerald side (`!IS_FRLG`), is a stub. `NUM_INDIGO_GYMS` is 18 in `include/constants/flags.h`. That system is not the Seals. See [seals.md](seals.md). |

**Code, not canon.** Emerald `gFieldMoveInfo` currently ties these Seal flags to Cut, Flash, Rock Smash, Strength, Surf, Fly, Dive, Waterfall, in that order (flags 1–8). `HasBadgeForFieldMove` is that license check, and it is done. The draft's example column is different, and it lists Whirlpool, which has no entry in `gFieldMoveInfo`. Do not retune `gFieldMoveInfo` to that example column until licenses are locked.
