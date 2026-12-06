#include "global.h"
#include "ball_trust.h"
#include "pokemon.h"
#include "test/battle.h"
#include "constants/hold_effects.h"
#include "constants/pokeball.h"

#if !IS_FRLG

#define SET_PLAYER_BALL(ballId)                                                                 \
    do {                                                                                        \
        u8 ball_ = (ballId);                                                                    \
        SetMonData(gBattleTestRunnerState->data.currentMon, MON_DATA_POKEBALL, &ball_);         \
    } while (0)

WILD_BATTLE_TEST("Factory ball: own mon above the level cap obeys with no Seals")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Level(100); Friendship(0); Moves(MOVE_TACKLE, MOVE_SCRATCH); SET_PLAYER_BALL(BALL_POKE); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_TACKLE); }
    } SCENE {
        MESSAGE("Wobbuffet used Tackle!");
        ANIMATION(ANIM_TYPE_MOVE, MOVE_TACKLE, player);
    }
}

WILD_BATTLE_TEST("Apricorn ball: full trust obeys")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Level(100); Friendship(MAX_FRIENDSHIP); Moves(MOVE_TACKLE, MOVE_SCRATCH); SET_PLAYER_BALL(BALL_FRIEND); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_TACKLE); }
    } SCENE {
        MESSAGE("Wobbuffet used Tackle!");
        ANIMATION(ANIM_TYPE_MOVE, MOVE_TACKLE, player);
    }
}

TEST("Factory balls have no affection hearts; Friend Ball at max friendship has five")
{
    struct Pokemon mon;
    u32 friendship = MAX_FRIENDSHIP;
    u8 ball;

    CreateMon(&mon, SPECIES_WOBBUFFET, 50, 0, OTID_STRUCT_PLAYER_ID);
    SetMonData(&mon, MON_DATA_FRIENDSHIP, &friendship);

    ball = BALL_POKE;
    SetMonData(&mon, MON_DATA_POKEBALL, &ball);
    EXPECT(MonIsFactoryBound(&mon));
    EXPECT_EQ(GetMonAffectionHearts(&mon), AFFECTION_NO_HEARTS);
    EXPECT_EQ(CalculateFriendshipBonuses(&mon, 5, HOLD_EFFECT_NONE), 0);

    ball = BALL_FRIEND;
    SetMonData(&mon, MON_DATA_POKEBALL, &ball);
    EXPECT(!MonIsFactoryBound(&mon));
    EXPECT(IsApricornBall(BALL_FRIEND));
    EXPECT_EQ(GetMonAffectionHearts(&mon), AFFECTION_FIVE_HEARTS);
    EXPECT(CalculateFriendshipBonuses(&mon, 5, HOLD_EFFECT_NONE) > 0);
}

#endif // !IS_FRLG
