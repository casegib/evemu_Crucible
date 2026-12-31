 /**
  * @name MiningSite.h
  *   asteroids in space for mining missions
  *
  */


#ifndef _EVE_SERVER_MISSION_MINING_SITE_H__
#define _EVE_SERVER_MISSION_MINING_SITE_H__

#include "../eve-server.h"
#include "../../eve-common/EVE_Missions.h"

class SystemManager;

/*
 * A mining mission's site is a beacon with the mission's asteroids around it, in
 * the solar system of the agent. The offer keeps the beacon in dungeonLocationID
 * and the solar system in dungeonSolarSystemID.
 *
 * The beacon is saved, but the asteroids exist only in memory. When a solar system
 * is loaded again, its sites get all of their asteroids back.
 */
namespace MiningSite {
    // Place the site for this offer, or fill it again if its beacon is still there.
    // Sets the offer's beacon and bookmark.
    // The caller has to save the offer.
    bool Create(SystemManager* pSystem, MissionOffer& offer);

    // Fill the sites of all accepted mining missions in a solar system that has just been loaded.
    void Restore(SystemManager* pSystem);

    // Take away the site of an accepted offer that is completed, quit or expired.
    void Remove(const MissionOffer& offer);
}

#endif  // _EVE_SERVER_MISSION_MINING_SITE_H__
