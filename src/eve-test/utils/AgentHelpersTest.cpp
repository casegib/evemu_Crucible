#include "eve-test.h"
#include "EVE_AgentHelpers.h"
#include "EVE_Missions.h"

#include <cstdio>
#include <cstdlib>
#include <string>

int utils_AgentHelpersTest(int argc, char* argv[]) {
    (void)argc; (void)argv;
    const double accepted = 130000000000000000.0;
    const double tick = 10000000.0;
    const auto near = [](double a, double b) { return a - b < 1e-9 && b - a < 1e-9; };
    const bool passed =
        Mission::kBlockadeSecurityTestRewardISK == 50000000u
        && EvEAgent::ModernImageUrl("Character", 3011918, 50).empty()
        && EvEAgent::ModernImageUrl("Character", 90000000, 256).empty()
        && EvEAgent::ModernImageUrl("Corporation", 1000012, 64)
            == "https://images.evetech.net/corporations/1000012/logo?size=64"
        && EvEAgent::ModernImageUrl("InventoryType", 587, 32)
            == "https://images.evetech.net/types/587/icon?size=32"
        && EvEAgent::ModernImageUrl("Render", 587, 512)
            == "https://images.evetech.net/types/587/render?size=512"
        && EvEAgent::ModernImageUrl("Unknown", 1, 64).empty()
        && EvEAgent::BonusTimeRemaining(accepted, 30, accepted + 10 * 60 * tick)
            == static_cast<int64_t>(20 * 60 * tick)
        && EvEAgent::BonusTimeRemaining(accepted, 30, accepted + 31 * 60 * tick) == 0
        && EvEAgent::BonusTimeRemaining(0, 30, accepted)
            == static_cast<int64_t>(30 * 60 * tick)
        && EvEAgent::BonusWithinDeadline(accepted, 30, accepted + 10 * 60 * tick, 25000)
        && !EvEAgent::BonusWithinDeadline(accepted, 30, accepted + 40 * 60 * tick, 25000)
        && !EvEAgent::BonusWithinDeadline(accepted, 30, accepted + 10 * 60 * tick, 0)
        // a change is a fraction, on a scale of -10 to 10
        && near(EvEAgent::StandingAfterChange(0.0, 0.01), 0.1)
        && near(EvEAgent::StandingAfterChange(5.0, 0.01), 5.05)
        && near(EvEAgent::StandingAfterChange(0.0, -0.01), -0.1)
        && near(EvEAgent::StandingAfterChange(5.0, -0.01), 4.85)
        && near(EvEAgent::StandingAfterChange(5.0, 0.0), 5.0)
        && near(EvEAgent::StandingAfterChange(9.9, 2.0), 10.0)
        && near(EvEAgent::StandingAfterChange(-9.9, -2.0), -10.0)
        // a standing that is already past the limit does not jump back
        && near(EvEAgent::StandingAfterChange(10.5, 0.01), 10.5)
        && near(EvEAgent::StandingAfterChange(-10.0, 0.01), -9.8)
        && EvEAgent::DeclineTimeRemaining(0, accepted) == 0
        && EvEAgent::DeclineTimeRemaining(accepted, accepted + 60 * 60 * tick)
            == static_cast<int64_t>(3 * 60 * 60 * tick)
        && EvEAgent::DeclineTimeRemaining(accepted, accepted + 4 * 60 * 60 * tick) == 0;
    if (!passed) {
        ::printf("Agent helper test failed.\n");
        return EXIT_FAILURE;
    }
    ::printf("Agent helper tests passed.\n");
    return EXIT_SUCCESS;
}
