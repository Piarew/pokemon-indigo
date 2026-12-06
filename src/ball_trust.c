#include "global.h"
#include "ball_trust.h"
#include "pokemon.h"

// Apricorn balls, plus Strange and Cherish: unknown-origin Pokémon are not factory-compelled.
bool32 IsApricornBall(enum PokeBall ball)
{
    switch (ball)
    {
    case BALL_LEVEL:
    case BALL_LURE:
    case BALL_MOON:
    case BALL_FRIEND:
    case BALL_LOVE:
    case BALL_FAST:
    case BALL_HEAVY:
    case BALL_STRANGE:
    case BALL_CHERISH:
        return TRUE;
    default:
        return FALSE;
    }
}

// Factory (Silph/Devon) balls are every ball that is not an Apricorn or special-origin ball.
bool32 IsFactoryBall(enum PokeBall ball)
{
    return !IsApricornBall(ball);
}

// The ball on the mon, not whether another trainer is the OT.
bool32 MonIsFactoryBound(struct Pokemon *mon)
{
    return IsFactoryBall(GetMonData(mon, MON_DATA_POKEBALL));
}
