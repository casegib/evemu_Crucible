// Combat anomaly (cosmic anomaly) site selection for the Crucible-era server.
//
// The wave composition of every site lives in the npcSpawnClass table: classes
// 20-29 are the pirate sites and 30-39 the rogue drone sites, both in order of
// difficulty. This helper decides which of those sites a system may have and
// which NPC types belong in them. It is dependency-free so that it can be
// regression-tested without a database.
#ifndef EVE_ANOMALY_SITE_HELPERS_H
#define EVE_ANOMALY_SITE_HELPERS_H

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <sstream>
#include <string>
#include <vector>

namespace EvEAnomalySites {

// npcSpawnClass.type of the easiest site of each kind (see EVE_Spawn.h).
constexpr uint8_t FirstPirateClass = 20;    // Hideaway
constexpr uint8_t FirstDroneClass = 30;     // Cluster
constexpr uint8_t TierCount = 10;

struct TierRange {
    uint8_t min;    // 1 is the easiest site, 10 the hardest
    uint8_t max;
};

// Bands follow the one-decimal security shown in the client. High security
// stops at destroyers and cruisers, and the hardest two sites need null
// security, as they did in EVE.
inline TierRange TiersForSecurity(double trueSecurity)
{
    const int sec = std::isfinite(trueSecurity)
        ? static_cast<int>(std::floor(trueSecurity * 10.0 + 0.5)) : 10;
    if (sec >= 8) return {1, 2};        // Hideaway, Burrow
    if (sec >= 5) return {1, 4};        // up to Den
    if (sec >= 3) return {3, 6};        // Refuge to Rally Point
    if (sec >= 1) return {4, 7};        // Den to Port
    if (sec >= -3) return {6, 9};       // Rally Point to Haven
    return {7, 10};                     // Port to Sanctum
}

inline uint8_t SpawnClassForTier(uint8_t tier, bool drones)
{
    const uint8_t index = std::max<uint8_t>(1, std::min(tier, TierCount)) - 1;
    return (drones ? FirstDroneClass : FirstPirateClass) + index;
}

// The name shown in the scanner, such as "Guristas Hideaway".
inline std::string SiteName(const std::string& faction, uint8_t spawnClass)
{
    static const char* const names[2 * TierCount] = {
        "Hideaway", "Burrow", "Refuge", "Den", "Yard",
        "Rally Point", "Port", "Hub", "Haven", "Sanctum",
        "Cluster", "Collection", "Assembly", "Gathering", "Surveillance",
        "Menagerie", "Herd", "Squad", "Patrol", "Horde"
    };
    if (spawnClass < FirstPirateClass || spawnClass >= FirstPirateClass + 2 * TierCount)
        return faction + " Site";
    return faction + " " + names[spawnClass - FirstPirateClass];
}

enum class ShipKind : uint8_t {
    None,       // does not belong in an anomaly
    Regular,
    Elite       // the "advanced" frigates and cruisers of npcSpawnClass
};

// The "Deadspace ..." groups mix ordinary site pirates with faction variants
// (Dread Guristas, Shadow Serpentis, ...), mission characters and unfinished
// test types. Ordinary pirates are recognised by their squadron name.
inline ShipKind ClassifyShip(const std::string& typeName)
{
    static const char* const squadrons[] = {
        "Gistii", "Gistior", "Gistum", "Gistatis", "Gist",          // Angel Cartel
        "Corpii", "Corpior", "Corpum", "Corpatis", "Corpus",        // Blood Raiders
        "Pithi", "Pithior", "Pithum", "Pithatis", "Pith",           // Guristas
        "Centii", "Centior", "Centum", "Centatis", "Centus",        // Sansha's Nation
        "Coreli", "Corelior", "Corelum", "Corelatis", "Core",       // Serpentis
        "Alvi", "Alvior", "Alvum", "Alvatis", "Alvus"               // Rogue Drones
    };

    std::vector<std::string> words;
    std::istringstream stream(typeName);
    for (std::string word; stream >> word; )
        words.push_back(word);
    if (words.size() < 2)
        return ShipKind::None;

    bool pirate = false;
    for (const std::string& word : words)
        for (const char* squadron : squadrons)
            pirate = pirate || word == squadron;
    if (!pirate)
        return ShipKind::None;

    const std::string& first = words[0];
    const std::string& second = words[1];
    // Faction variants. "Domination Alvus" is an ordinary drone, while
    // "Gist Domination Saint" is a faction ship.
    if (first == "Dark" || first == "Dread" || first == "True" || first == "Shadow"
        || second == "Domination" || words.back() == "Parasite")
        return ShipKind::None;

    if (first == "Arch" || first == "Dire" || first == "Elder" || first == "Strain"
        || second == "Guardian" || second == "Loyal")
        return ShipKind::Elite;
    return ShipKind::Regular;
}

} // namespace EvEAnomalySites

#endif
