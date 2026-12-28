#include "eve-test.h"
#include "EVE_AnomalySiteHelpers.h"

#include <cstdio>
#include <cstdlib>
#include <limits>

int utils_AnomalySiteTest(int argc, char* argv[])
{
    (void)argc;
    (void)argv;
    using namespace EvEAnomalySites;

    struct SecurityCase { double security; uint8_t min; uint8_t max; };
    // Boundaries follow the security the client displays, so 0.45 is high security.
    const SecurityCase securityCases[] = {
        {1.0, 1, 2}, {0.75, 1, 2}, {0.74, 1, 4}, {0.45, 1, 4},
        {0.44, 3, 6}, {0.25, 3, 6}, {0.24, 4, 7}, {0.05, 4, 7},
        {0.04, 6, 9}, {0.0, 6, 9}, {-0.34, 6, 9}, {-0.36, 7, 10}, {-1.0, 7, 10},
        {std::numeric_limits<double>::quiet_NaN(), 1, 2}
    };
    for (const SecurityCase& c : securityCases) {
        const TierRange tiers = TiersForSecurity(c.security);
        if (tiers.min != c.min || tiers.max != c.max) {
            std::printf("Security %.2f allows tiers %u-%u, expected %u-%u\n",
                        c.security, tiers.min, tiers.max, c.min, c.max);
            return EXIT_FAILURE;
        }
    }

    // The class numbers are those of npcSpawnClass and EVE_Spawn.h.
    if (SpawnClassForTier(1, false) != 20 || SpawnClassForTier(10, false) != 29
        || SpawnClassForTier(1, true) != 30 || SpawnClassForTier(10, true) != 39
        || SpawnClassForTier(0, false) != 20 || SpawnClassForTier(11, true) != 39) {
        std::printf("Wrong spawn class for a site tier\n");
        return EXIT_FAILURE;
    }

    if (SiteName("Guristas", 20) != "Guristas Hideaway" || SiteName("Angel", 25) != "Angel Rally Point"
        || SiteName("Blood", 29) != "Blood Sanctum" || SiteName("Drone", 39) != "Drone Horde"
        || SiteName("Drone", 40) != "Drone Site") {
        std::printf("Wrong site name\n");
        return EXIT_FAILURE;
    }

    struct ShipCase { const char* name; ShipKind kind; };
    const ShipCase shipCases[] = {
        {"Pithi Invader", ShipKind::Regular}, {"Dire Pithi Invader", ShipKind::Elite},
        {"Dread Pithi Invader", ShipKind::None}, {"Arch Gistum Crusher", ShipKind::Elite},
        {"Gist Domination Saint", ShipKind::None}, {"Domination Alvus", ShipKind::Regular},
        {"Strain Hunter Alvi", ShipKind::Elite}, {"Supreme Alvus Parasite", ShipKind::None},
        {"Corpum Dark Priest", ShipKind::Regular}, {"Dark Corpum Dark Priest", ShipKind::None},
        {"Elder Corpum Shadow Sage", ShipKind::Elite}, {"Centum Loyal Beast", ShipKind::Elite},
        {"Centus Dread Lord", ShipKind::Regular}, {"True Centus Dread Lord", ShipKind::None},
        {"Corelum Guardian Chief Spy", ShipKind::Elite}, {"Shadow Core Admiral", ShipKind::None},
        // mission characters and test types that share the same groups
        {"Yukiro Demense", ShipKind::None}, {"Gist_Defender Battleship", ShipKind::None},
        {"TestScanRadar", ShipKind::None}, {"Drone Battleship Boss lvl5", ShipKind::None},
        {"", ShipKind::None}
    };
    for (const ShipCase& c : shipCases) {
        if (ClassifyShip(c.name) != c.kind) {
            std::printf("'%s' is classified as %d\n", c.name, static_cast<int>(ClassifyShip(c.name)));
            return EXIT_FAILURE;
        }
    }
    return EXIT_SUCCESS;
}
