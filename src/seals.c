#include "global.h"
#include "event_data.h"
#include "seals.h"

// Seals are the eight flags FLAG_BADGE01_GET through FLAG_BADGE08_GET.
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
