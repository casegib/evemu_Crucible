 /**
  * @name MiningSite.cpp
  *   asteroids in space for mining missions
  *
  */

#include "EntityList.h"
#include "agents/Agent.h"
#include "inventory/ItemDB.h"
#include "inventory/ItemFactory.h"
#include "map/MapData.h"
#include "missions/MiningSite.h"
#include "missions/MissionDataMgr.h"
#include "system/Asteroid.h"
#include "system/BubbleManager.h"
#include "system/Celestial.h"
#include "system/SystemBubble.h"
#include "system/SystemManager.h"
#include "system/cosmicMgrs/AnomalyMgr.h"

namespace {

// Farthest that anything in a site is from its beacon, with room to spare.
constexpr double kSiteSize = 30000.0;

constexpr double kIceRadius = 2000.0;

// An empty place, away from belts, gates, anomalies, other missions and pilots.
bool IsFree(SystemManager* pSystem, const GPoint& point)
{
    SystemBubble* pBubble = sBubbleMgr.GetBubble(pSystem, point);
    return pBubble != nullptr
        && !pBubble->IsBelt() && !pBubble->IsGate() && !pBubble->IsAnomaly() && !pBubble->IsMission()
        && pBubble->CountNPCs() == 0 && pBubble->CountPlayers() == 0 && pBubble->CountDynamics() == 0
        && pBubble->GetCenter().distance(point) < BUBBLE_RADIUS_METERS - kSiteSize;
}

double RockRadius(const ItemType& type, uint32 units)
{
    // the client works out the size of ore and gas from the amount in the same way
    if (type.groupID() == EVEDB::invGroups::Ice)
        return kIceRadius;
    if (type.groupID() == EVEDB::invGroups::Harvestable_Cloud)
        return units * type.radius() / 10.0;
    return 89.675 * std::exp(4e-05 * std::min<uint32>(units, 130000));
}

bool SpawnRocks(SystemManager* pSystem, const MissionOffer& offer, uint8 rocks, const GPoint& center)
{
    const ItemType* pType = sItemFactory.GetType(offer.courierTypeID);
    if (pType == nullptr)
        return false;

    const uint32 units = Mission::MiningUnitsPerRock(offer.courierAmount, rocks);
    const double radius = RockRadius(*pType, units);
    const double start = MakeRandomFloat(0, 2 * M_PI);
    for (uint8 i = 0; i < rocks; ++i) {
        // a ring around the beacon, close enough to mine from where the ship arrives
        const double angle = start + 2 * M_PI * i / rocks;
        const double distance = radius + MakeRandomFloat(6000, 9000);
        GPoint position(center);
        position.x += std::cos(angle) * distance;
        position.y += MakeRandomFloat(-1500, 1500);
        position.z += std::sin(angle) * distance;

        AsteroidData adata = AsteroidData();
            adata.systemID = pSystem->GetID();
            adata.typeID = offer.courierTypeID;
            adata.quantity = units;
            adata.radius = radius;
            adata.position = position;
        ItemData idata(offer.courierTypeID, ownerSystem, pSystem->GetID(), flagNone, "", position);
        AsteroidItemRef rock = AsteroidItem::SpawnTemp(idata, adata);
        if (rock.get() == nullptr)
            return false;
        // not a cosmic signal, and not part of a belt
        pSystem->AddEntity(new AsteroidSE(rock, pSystem->GetServiceMgr(), pSystem), false);
    }
    return true;
}

// Take away a live site, by its beacon.
void Clear(SystemManager* pSystem, SystemEntity* pBeacon)
{
    SystemBubble* pBubble = pBeacon->SysBubble();
    if (pBubble != nullptr && pBubble->IsMission() && pBubble->GetMissionBeaconID() == pBeacon->GetID()) {
        std::map<uint32, SystemEntity*> entities;
        pBubble->GetAllEntities(entities);
        for (auto& cur : entities)
            if (cur.second->IsAsteroidSE()) {
                cur.second->Delete();
                delete cur.second;
            }
        pBubble->ClearMissionData();
    }

    InventoryItemRef beacon = pBeacon->GetSelf();
    pSystem->RemoveEntity(pBeacon);
    if (beacon.get() != nullptr)
        beacon->Delete();
    delete pBeacon;
}

SystemEntity* PlaceBeacon(SystemManager* pSystem, const MissionOffer& offer)
{
    for (uint8 attempt = 0; attempt < 12; ++attempt) {
        const GPoint point = sMapData.GetAnomalyPoint(pSystem);
        if (!IsFree(pSystem, point))
            continue;

        const std::string name = "Mission Site - " + offer.name;
        ItemData data(EVEDB::invTypes::CosmicAnomaly, offer.characterID, pSystem->GetID(), flagNone, name.c_str(), point);
        CelestialObjectRef beacon = sItemFactory.SpawnWormhole(data);
        if (beacon.get() == nullptr)
            return nullptr;
        beacon->SetCustomInfo("mission");
        beacon->SaveItem();
        AnomalySE* pBeacon = new AnomalySE(beacon, pSystem->GetServiceMgr(), pSystem);
        pSystem->AddEntity(pBeacon, false);
        return pBeacon;
    }
    _log(AGENT__ERROR, "No free place for the mining site of offer %u in %s(%u).",
            offer.offerID, pSystem->GetName(), pSystem->GetID());
    return nullptr;
}

} // namespace

bool MiningSite::Create(SystemManager* pSystem, MissionOffer& offer)
{
    if (pSystem == nullptr || offer.typeID != Mission::Type::Mining || offer.courierAmount == 0)
        return false;

    // The beacon is saved, and loaded again with the solar system.
    SystemEntity* pBeacon = (offer.dungeonLocationID != 0 ? pSystem->GetSE(offer.dungeonLocationID) : nullptr);
    if (pBeacon == nullptr)
        pBeacon = PlaceBeacon(pSystem, offer);
    if (pBeacon == nullptr)
        return false;
    // only the owner of the mission is told about the site, so scanners don't find it
    pSystem->GetAnomMgr()->RemoveSignal(pBeacon->GetID());

    CourierData mission = CourierData();
    // a mission that has since been taken out of the database still gets an asteroid
    const uint8 rocks = (sMissionDataMgr.GetMiningData(offer.missionID, mission) && mission.rocks > 0 ? mission.rocks : 1);
    SystemBubble* pBubble = pBeacon->SysBubble();
    if (pBubble != nullptr)
        pBubble->SetMissionData(offer.characterID, offer.agentID, offer.offerID, pBeacon->GetID(), 0);
    if (pBubble == nullptr || !SpawnRocks(pSystem, offer, rocks, pBeacon->GetPosition())) {
        Clear(pSystem, pBeacon);
        return false;
    }

    offer.dungeonLocationID = pBeacon->GetID();
    offer.dungeonSolarSystemID = pSystem->GetID();
    PySafeDecRef(offer.bookmarks);
    offer.bookmarks = new PyList();
    offer.bookmarks->AddItem(MissionDataMgr::MakeSiteBookmark(offer, pBeacon->GetPosition()));
    _log(AGENT__MESSAGE, "Mining site for offer %u '%s' placed in %s(%u): %u rocks of type %u.",
            offer.offerID, offer.name.c_str(), pSystem->GetName(), pSystem->GetID(), rocks, offer.courierTypeID);
    return true;
}

void MiningSite::Restore(SystemManager* pSystem)
{
    std::vector<MissionOffer> offers;
    sMissionDataMgr.GetMiningOffers(pSystem->GetID(), offers);
    for (const auto& cur : offers) {
        Agent* pAgent = sEntityList.GetAgent(cur.agentID);
        MissionOffer offer = MissionOffer();
        if (pAgent != nullptr && pAgent->HasMission(cur.characterID, offer)
            && offer.offerID == cur.offerID && Create(pSystem, offer))
            pAgent->UpdateOffer(cur.characterID, offer);
    }
}

void MiningSite::Remove(const MissionOffer& offer)
{
    if (offer.typeID != Mission::Type::Mining || offer.dungeonLocationID == 0)
        return;

    if (sEntityList.IsSystemLoaded(offer.dungeonSolarSystemID)) {
        SystemManager* pSystem = sEntityList.FindOrBootSystem(offer.dungeonSolarSystemID);
        SystemEntity* pBeacon = (pSystem != nullptr ? pSystem->GetSE(offer.dungeonLocationID) : nullptr);
        if (pBeacon != nullptr) {
            Clear(pSystem, pBeacon);
            return;
        }
    }
    // the site itself went away with its solar system, and only the beacon's record is left
    ItemDB::DeleteItem(offer.dungeonLocationID);
}
