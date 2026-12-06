#include "global.h"
#include "event_data.h"
#include "seals.h"

// Seals are not implemented yet; stub on badge flags.
u32 GetSealCount(void)
{
    u32 i;
    u32 seals = 0;

    for (i = 0; i < NUM_BADGES; i++)
    {
        if (FlagGet(FLAG_BADGE01_GET + i))
            seals++;
    }

    return seals;
}
