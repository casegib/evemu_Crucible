
 /**
  * @name SpawnMgr.h
  *     NPC Spawn management system for EVEmu
  *
  * @Author:    Allan
  * @date:      15Jul15
  *
  */


#ifndef _EVE_NPC_SPAWNMGR_H__
#define _EVE_NPC_SPAWNMGR_H__

#include <unordered_map>
#include "../../../eve-common/EVE_Spawn.h"
#include "system/cosmicMgrs/ManagerDB.h"

class NPC;
class EVEServiceManager;
class SystemManager;
class SystemBubble;
class DungeonMgr;

class SpawnMgr
{
public:
    SpawnMgr(SystemManager* mgr, EVEServiceManager& svc);
    ~SpawnMgr()                                         { /* nothing do to yet */ }

    bool Init();

    void Process();
    void SetDungMgr(DungeonMgr* pDmgr)                  { m_dungMgr = pDmgr; }
    // not working... warp a spawned npc group from one location to another (change bubbles)
    void WarpOutSpawn(NPC* pNPC, SystemBubble* pBubble);
    // update SpawnMgr on npcs new location (change bubbles)
    void MoveSpawn(NPC* pNPC, SystemBubble* pBubble);
    bool HasRoomForRoamingRat(SystemBubble& bubble) const;

    std::string GetSpawnClassName(int8 sClass);
    std::string GetSpawnGroupName(int8 sGroup);

    bool DoSpawnForBubble(SystemBubble* pBubble);
    // Track a new combat anomaly, so that its scenery and pirates are managed until it is cleared.
    void AddAnomalySite(uint32 anomalyID, const GPoint& pos, uint32 factionID);
    // Fill a tracked site with the waves of an npcSpawnClass row set (Spawn::Class::Hideaway and up).
    void StartAnomalyWaves(uint32 anomalyID, uint8 spawnClass);
    // Place one NPC of a dungeon template in a tracked site.
    bool DoSpawnForAnomaly(uint32 anomalyID, const GPoint& pos, uint16 typeID);
    // Pirate faction with spawn data for the given faction, or rogue drones if there is none.
    static uint32 GetAnomalyFaction(uint32 factionID);
    bool DoSpawnForMission(SystemBubble* pBubble, uint32 regionID, uint8 missionLevel,
                            uint32 characterID, uint32 agentID, uint32 offerID, uint16 missionID, uint32 beaconID,
                            uint32 factionID, uint32 dungeonID = 0);
    void DoSpawnForIncursion(SystemBubble* pBubble, uint32 regionID);
    // Remove a finished mission's spawn tracking without deleting entities.
    bool ReleaseMissionBubble(SystemBubble* pBubble, uint32 offerID);

    // primitive test for chained spawns
    bool IsChaining(uint16 bubbleID);
    // this will be used for all spawn types
    void SpawnKilled(SystemBubble* pBubble, uint32 itemID, uint32 killerID);    // this DOES NOT remove the entity.

    void StartRatTimer();
    void StopRatTimer()                                 { m_ratTimer.Disable(); }
    void StartRatGroupTimer();
    void StopRatGroupTimer()                            { m_ratGroupTimer.Disable(); }

    bool IsInitialized()                                { return m_initalized; }
    bool IsRatTimerStarted()                            { return m_ratTimer.Enabled(); }


protected:
    bool FindSpawnForBubble(uint16 bubbleID);
    bool PrepSpawn(SystemBubble* pBubble, uint8 sClass = Spawn::Class::None, uint8 level = 0, uint32 factionOverride = 0);
    bool MakeSpawn(SystemBubble* pBubble, uint32 factionID, uint8 sClass, uint8 level, bool anomaly=false);
    bool ReSpawn(SystemBubble* pBubble, SpawnEntry& spawnEntry);
    void RemoveSpawn(uint16 bubbleID, uint32 itemID);

    uint8 GetSpawnGroup(uint8 sClass);

    uint16 GetRandTypeID(uint8 sClass);

    // A combat anomaly with pirates. Waves are counted from npcSpawnClass, in the order of its rows.
    struct AnomalySite {
        GPoint position;
        uint32 factionID = 0;
        uint8 spawnClass = 0;       // Spawn::Class::None when the pirates came from the dungeon template
        uint8 nextWave = 0;         // index of the wave to spawn after the current one
        uint32 nextWaveTime = 0;    // server time at which it is due, 0 while pirates are alive
        bool cleared = false;
        std::vector<uint32> npcs;   // itemIDs of the current wave
    };

    void ProcessAnomalySites();
    // Spawns the next wave that has ships in it. Returns false if there are none left.
    bool SpawnNextAnomalyWave(uint32 anomalyID, AnomalySite& site);
    bool SpawnAnomalyNPC(uint32 anomalyID, AnomalySite& site, uint16 typeID, const GPoint& pos);
    // Random ordinary pirate of the given hull (npcSpawnClass column order, 1 = f to 7 = bs), 0 if there is none.
    static uint16 GetAnomalyShipType(uint32 factionID, uint8 shipClass);

    typedef std::vector<NPC*> RatSpawningVec;
    typedef std::vector<SystemBubble*> RatBubbleVec;
    typedef std::vector<SpawnGroup> RatSpawnGroupVec;
    typedef std::vector<RatSpawnClass> RatSpawnClassVec;
    typedef std::vector<RatFactionGroups> RatFactionGroupsVec;
    typedef std::map<uint8, uint16> RatFactionGroupsMap;    //map to enable 'find'  shipClass is key
    typedef std::multimap<uint16, SpawnEntry> SpawnEntryDef;    //bubbleID is key
    //typedef std::vector<uint32, SystemSpawnGroup> SystemSpawnGroupVec;  //systemID is key  *unused at this time*

private:
    SystemManager* m_system;    //we do not own this
    EVEServiceManager& m_services;    //we do not own this
    DungeonMgr* m_dungMgr;    //we do not own this

    Timer m_ratTimer;
    Timer m_ratGroupTimer;
    Timer m_missionTimer;
    Timer m_incursionTimer;
    Timer m_deadspaceTimer;

    bool m_initalized;      //allow spawning?

    uint16 m_groupTimerSetTime;     //ms - this is for hard-coding the respawn timer time.

    uint32 m_spawnID;       //in case i need to track a specific spawn group.

    RatBubbleVec m_bubbles;
    SpawnEntryDef m_spawns;
    Timer m_anomalyTimer;
    std::map<uint32, AnomalySite> m_anomalySites;   // key is the itemID of the anomaly's beacon
    RatSpawningVec m_ratSpawns;
    RatSpawnGroupVec m_toSpawn;
    RatSpawnClassVec m_ratSpawnClass;               // not used
    //SystemSpawnGroupVec m_spawnGroups;
    RatFactionGroupsMap m_factionGroups;
};


#endif  // _EVE_NPC_SPAWNMGR_H__
