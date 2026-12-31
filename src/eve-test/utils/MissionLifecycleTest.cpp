#include "eve-test.h"
#include "EVE_Missions.h"

#include <cstdio>
#include <cstdlib>
#include <map>
#include <cstddef>

int utils_MissionLifecycleTest(int argc, char* argv[]) {
    (void)argc;
    (void)argv;

    MissionOffer expired{};
    expired.agentID = 100;
    expired.characterID = 200;
    expired.offerID = 300;
    MissionOffer other{};
    other.agentID = 100;
    other.characterID = 201;
    other.offerID = 301;

    // Simulate two characters talking to the same agent: expiring the first
    // must not remove the second one's offer.
    std::multimap<uint32, MissionOffer> offers;
    offers.emplace(expired.agentID, other);
    offers.emplace(expired.agentID, expired);
    const auto range = offers.equal_range(expired.agentID);
    for (auto it = range.first; it != range.second; ++it) {
        if (Mission::MatchesOffer(it->second, expired.characterID, expired.offerID)) {
            offers.erase(it);
            break;
        }
    }

    // The 2012-era MakeRandomInt(0, 1) almost always returned zero.
    // Exercise the real production selector; both missions must be reachable.
    bool selectedBlockade = false;
    bool selectedExpedition = false;
    bool indicesInRange = true;
    for (unsigned attempt = 0; attempt < 256; ++attempt) {
        const std::size_t selected = Mission::RandomCandidateIndex(2);
        indicesInRange = indicesInRange && selected < 2;
        selectedBlockade = selectedBlockade || selected == 0;
        selectedExpedition = selectedExpedition || selected == 1;
    }

    MissionOffer mining{};
    mining.typeID = Mission::Type::Mining;
    mining.stateID = Mission::State::Offered;
    mining.courierTypeID = 28617;
    mining.courierAmount = 40000;
    mining.destinationID = 60000001;
    mining.destinationSystemID = 30000001;
    mining.dungeonLocationID = 140000001;
    mining.dungeonSolarSystemID = 30000002;
    MissionOffer courier = mining;
    courier.typeID = Mission::Type::Courier;
    MissionOffer encounter = mining;
    encounter.typeID = Mission::Type::Encounter;

    // The player mines the ore: the agent must not hand it out on acceptance.
    const bool cargoFromAgent = Mission::AgentSuppliesCargo(courier)
        && !Mission::AgentSuppliesCargo(mining)
        && !Mission::AgentSuppliesCargo(encounter);

    // There is a site to warp to only after the mission is accepted.
    bool siteFound = Mission::SiteBeaconID(mining) == 0;
    mining.stateID = courier.stateID = encounter.stateID = Mission::State::Accepted;
    siteFound = siteFound
        && Mission::SiteBeaconID(mining) == 140000001 && Mission::SiteSystemID(mining) == 30000002
        && Mission::SiteBeaconID(encounter) == 60000001 && Mission::SiteSystemID(encounter) == 30000001
        && Mission::SiteBeaconID(courier) == 0;

    // A site always holds more than the agent asks for.
    const bool enoughOre = mining.courierAmount == 40000
        && Mission::MiningUnitsPerRock(40000, 6) == 8334
        && Mission::MiningUnitsPerRock(10, 2) == 7
        && Mission::MiningUnitsPerRock(20, 1) == 25
        && Mission::MiningUnitsPerRock(20, 0) == 25;

    const bool passed =
        cargoFromAgent && siteFound && enoughOre &&
        indicesInRange && selectedBlockade && selectedExpedition
        && Mission::RandomCandidateIndex(1) == 0
        && Mission::IsAwaitingAcceptance(Mission::State::Offered)
        && Mission::IsAwaitingAcceptance(Mission::State::Allocated)
        && !Mission::IsAwaitingAcceptance(Mission::State::Accepted)
        && !Mission::IsAwaitingAcceptance(Mission::State::Completed)
        && !Mission::MatchesOffer(other, expired.characterID, expired.offerID)
        && offers.size() == 1
        && offers.begin()->second.offerID == other.offerID
        && Mission::RemainingItemQuantity(10, 3) == 7
        && Mission::RemainingItemQuantity(10, 10) == 0
        && Mission::RemainingItemQuantity(10, 20) == 0
        && Mission::RemainingItemQuantity(100000, 1) == 99999
        && Mission::RemainingItemQuantity(100000, 0) == 100000
        && Mission::kBlockadeSecurityTestRequiredKills == 12
        && Mission::kEliteSecurityMissionID == 65534
        && Mission::kEliteSecurityMissionID != Mission::kBlockadeSecurityTestMissionID
        && Mission::kEliteSecurityRequiredKills == 8
        && Mission::kBlockadeSecurityTestRewardISK == 50000000
        && Mission::kEliteSecurityRewardISK == 500000000
        && Mission::IsSyntheticSecurityEncounter(Mission::kBlockadeSecurityTestMissionID)
        && Mission::IsSyntheticSecurityEncounter(Mission::kEliteSecurityMissionID)
        && !Mission::IsSyntheticSecurityEncounter(100)
        && Mission::EliteLootMetaGroupForNPCGroup(789) == 4
        && Mission::EliteLootMetaGroupForNPCGroup(553) == 5
        && Mission::EliteLootMetaGroupForNPCGroup(597) == 6
        && Mission::EliteLootMetaGroupForNPCGroup(821) == 6
        && Mission::EliteLootMetaGroupForNPCGroup(551) == 0;

    if (!passed) {
        ::printf("Mission lifecycle regression test failed.\n");
        return EXIT_FAILURE;
    }
    ::printf("Mission lifecycle regression tests passed.\n");
    return EXIT_SUCCESS;
}
