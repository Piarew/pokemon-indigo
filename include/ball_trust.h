#ifndef GUARD_BALL_TRUST_H
#define GUARD_BALL_TRUST_H

#include "constants/pokeball.h"

struct Pokemon;

bool32 IsApricornBall(enum PokeBall ball);
bool32 IsFactoryBall(enum PokeBall ball);
bool32 MonIsFactoryBound(struct Pokemon *mon);

#endif // GUARD_BALL_TRUST_H
