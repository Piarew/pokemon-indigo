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

`AGENTS.md` already lists two of those effects as locked engine implications: factory balls give no friendship growth; Apricorn balls can hesitate early and grow with trust. The extra crits, the survive-a-hit effect, and "most of the team is Apricorn-caught by the Settling" stay Proposed. Which item ids are factory balls, and the formulas, are unspecified.

## Seals as licenses

**Canon** (bible, "Badges as licenses"). Badges license wartime field skills (HM moves such as Surf, Fly, Strength) and command of traded Pokémon. Badge-gated obedience replaces compulsion: trust earned instead of forced.

**Proposed** (draft). Before the League, the Seals are the same licenses, issued as cloth tokens by local battle masters. The League's metal badges are those Seals struck anew. Each Seal also raises the level of traded Pokémon that will obey. The per-Seal HM column in [seals.md](seals.md) is an example only. The draft leaves HM gating to code. Do not retune badges to that column until the licenses are locked.

Obedience level numbers, and which HM sits on which Seal, are unspecified beyond the Canon rule and that example.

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

Hints only. These files implement today's Emerald rules. They do not implement the wartime ball split or the Seal rename.

| Mechanic | Hint |
| --- | --- |
| Obedience check | `src/battle_util.c` `GetAttackerObedienceForAction`. `B_OBEDIENCE_MECHANICS` is `GEN_LATEST` in `include/config/battle.h`, so a mon with your OT is still checked, on met level. Another trainer's mon is checked on current level. Emerald (`!IS_FRLG`) caps: no badge flag, level 10; `FLAG_BADGE01_GET`..`FLAG_BADGE07_GET` overwrite that to 20, 30, 40, 50, 60, 70, 80; `FLAG_BADGE08_GET` skips the check. FireRed uses `GetCurrentLevelCap` instead of that ladder. These numbers are today's code, not the story. |
| Level cap (separate from obedience) | `src/caps.c` `GetCurrentLevelCap`. Its flag list uses the same badge flags, then `FLAG_IS_CHAMPION`. That flag's comment in `include/constants/flags.h` says it seems related to linking. Do not treat the cap table, or `FLAG_IS_CHAMPION`, as the Seal license table or the first-Champion flag. |
| Friendship | `src/pokemon.c` `AdjustFriendship` and `ShouldSkipFriendshipChange`. No ball-type branch today. |
| Ball stored on a mon | `src/pokemon.c` writes the `pokeball` field. The accessor is `MON_DATA_POKEBALL` in `include/pokemon.h`. |
| Item ids | `include/constants/items.h`: `ITEM_POKE_BALL`, `ITEM_GREAT_BALL`, `ITEM_ULTRA_BALL`, `ITEM_MASTER_BALL`; Kurt balls `ITEM_LEVEL_BALL`, `ITEM_LURE_BALL`, `ITEM_MOON_BALL`, `ITEM_FRIEND_BALL`, `ITEM_LOVE_BALL`, `ITEM_FAST_BALL`, `ITEM_HEAVY_BALL`; apricorns `ITEM_RED_APRICORN` through `ITEM_BLACK_APRICORN`. No Devon-issue ball id. Which ids count as factory vs Apricorn is unspecified. |
| HM badge gate | `src/field_move.c` `HasBadgeForFieldMove`. `gFieldMoveInfo[].arg` is an index added to `FLAG_BADGE01_GET`. On Emerald, Cut, Flash, Rock Smash, Strength, Surf, Fly, Dive, and Waterfall use `BADGE_UNLOCK`. |
| Surf terrain | `src/metatile_behavior.c` `MetatileBehavior_IsSurfableWaterOrUnderwater`, `MetatileBehavior_IsSurfableAndNotWaterfall`. Terrain checks, not the license rule. |
| Badge flag block | `include/constants/flags.h` `FLAG_BADGE01_GET` through `FLAG_BADGE08_GET`. `NUM_BADGES` is that span. |
| Retired 18-gym system | `src/indigo.c`, Emerald side (`!IS_FRLG`), is a stub. `NUM_INDIGO_GYMS` is 18 in `include/constants/flags.h`. That system is not the Seals. See [seals.md](seals.md). |

**Code, not canon.** Emerald `gFieldMoveInfo` currently ties badges to Cut, Flash, Rock Smash, Strength, Surf, Fly, Dive, Waterfall, in that order (badges 1–8). The draft's example column is different, and it lists Whirlpool, which has no entry in `gFieldMoveInfo`. Leave this table alone until licenses are locked.
