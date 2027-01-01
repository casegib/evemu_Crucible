#ifndef EVEMU_AGENT_HELPERS_H
#define EVEMU_AGENT_HELPERS_H

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <initializer_list>
#include <sstream>
#include <string>

namespace EvEAgent {

// EVE FILETIME uses 10,000,000 ticks/second. Mission bonusTime is minutes,
// and its deadline is counted from acceptance, not the initial offer date.
inline int64_t BonusTimeRemaining(double acceptedAt, uint16_t bonusMinutes, double now) {
    const int64_t duration = static_cast<int64_t>(bonusMinutes) * 60 * 10000000;
    if (duration <= 0 || !std::isfinite(acceptedAt) || !std::isfinite(now))
        return 0;
    if (acceptedAt <= 0.0)
        return duration;
    const double remaining = static_cast<double>(duration) - (now - acceptedAt);
    if (!std::isfinite(remaining) || remaining <= 0.0)
        return 0;
    return static_cast<int64_t>(std::min(remaining, static_cast<double>(duration)));
}

inline bool BonusWithinDeadline(double acceptedAt, uint16_t bonusMinutes,
                                double completedAt, uint32_t rewardISK) {
    return rewardISK > 0 && bonusMinutes > 0 && acceptedAt > 0.0
        && std::isfinite(acceptedAt) && std::isfinite(completedAt)
        && completedAt >= acceptedAt
        && BonusTimeRemaining(acceptedAt, bonusMinutes, completedAt) > 0;
}

// Standing after a mission, on the scale of -10 to 10. The change is a fraction,
// as the client gets it: 0.01 closes 1% of the distance to 10. The client works
// out the new standing in the same way, and reads the saved one at login.
inline double StandingAfterChange(double standing, double change) {
    if (!std::isfinite(standing) || !std::isfinite(change))
        return standing;
    if (change > 0.0 && standing < 10.0)
        return std::min(10.0, 10.0 * (1.0 - (1.0 - standing / 10.0) * (1.0 - change)));
    if (change < 0.0 && standing > -10.0)
        return std::max(-10.0, 10.0 * (standing / 10.0 + (1.0 + standing / 10.0) * change));
    return standing;
}

// An agent forgives one declined offer in four hours. This is the time left
// until the next one is free, or 0. Times are FILETIME.
inline int64_t DeclineTimeRemaining(double lastDeclined, double now) {
    const double duration = 4.0 * 60 * 60 * 10000000;
    if (!std::isfinite(lastDeclined) || !std::isfinite(now) || lastDeclined <= 0.0)
        return 0;
    const double remaining = duration - (now - lastDeclined);
    return remaining > 0.0 ? static_cast<int64_t>(std::min(remaining, duration)) : 0;
}

inline uint32_t SupportedPortraitSize(uint32_t size) {
    // The current image CDN supports powers-of-two sizes; Crucible also asks
    // for 40px and 50px agent portraits.
    for (uint32_t supported : {32u, 64u, 128u, 256u, 512u, 1024u})
        if (size <= supported)
            return supported;
    return 1024;
}

inline std::string ModernImageUrl(const std::string& category,
                                  uint32_t id, uint32_t size) {
    if (id == 0 || size == 0)
        return std::string();
    const char* prefix = nullptr;
    const char* variation = nullptr;
    // A Crucible (2012) client must not be redirected to the modern HTTPS
    // character portrait CDN. Missing local character images should return
    // HTTP 404; other legacy image categories retain their modern fallbacks.
    if (category == "Character")
        return std::string();
    if (category == "Corporation") {
        prefix = "corporations"; variation = "logo";
    } else if (category == "Alliance") {
        prefix = "alliances"; variation = "logo";
    } else if (category == "InventoryType") {
        prefix = "types"; variation = "icon";
    } else if (category == "Render") {
        prefix = "types"; variation = "render";
    } else {
        return std::string();
    }
    std::ostringstream url;
    url << "https://images.evetech.net/" << prefix << "/" << id
        << "/" << variation << "?size=" << SupportedPortraitSize(size);
    return url.str();
}

} // namespace EvEAgent
#endif
