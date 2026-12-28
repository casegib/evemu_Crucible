"""Lists what a character owns and adds new items, storing them the way the server's /create command does.

New items are safe to add while the server runs, because it reads a character's hangars and current ship again at
login. Items it has already loaded are not: it keeps those in memory and writes them back. So this only ever adds
rows, and removes them again (undo) while the server cannot have loaded them yet.
"""
from store import EditError, game_server_running, rows

HANGAR, CARGO, CAPSULE, CLONE = 4, 5, 56, 400
SKILL_FLAGS = (7, 61)
IMPLANT_FLAGS = (88, 89)
BLUEPRINT, OWNER, CELESTIAL = 9, 1, 2
CAPSULE_GROUP = 29
UNLOADABLE_GROUP = 548      # ProbeItem::_LoadItem refuses the Warp Disrupt Probe, so it would never show up
CONTAINER_GROUPS = (12, 340, 448, 649)
STRUCTURES = (23, 40, 46)
MOST = 2_147_483_647
MOST_LINES = 500

# InventoryItem::GetPackagedVolume. The client has the same numbers built in.
PACKAGED = {group: volume for volume, groups in {
    500: (29, 31, 1022), 1000: (12, 306, 340, 448, 649, 952), 2500: (25, 324, 830, 893, 831, 834), 3750: (543, 463),
    5000: (541, 420, 963), 10000: (906, 26, 833, 358, 894, 832), 15000: (419, 540), 20000: (28, 380),
    50000: (27, 900, 898, 381), 500000: (941,), 1000000: (883, 547, 485, 513, 902, 659), 10000000: (30,),
}.items() for group in groups}

SHIELD_CAPACITY, SHIELD_CHARGE, DAMAGE, ARMOR_DAMAGE = 263, 264, 3, 266
RESONANCES = (109, 110, 111, 113, 267, 268, 269, 270, 271, 272, 273, 274, 1527, 1528)

SLOTS = ((11, 18, "Low slot"), (19, 26, "Mid slot"), (27, 34, "High slot"), (87, 87, "Drone bay"), (92, 99, "Rig slot"),
         (125, 132, "Subsystem"), (133, 143, "Special hold"), (148, 149, "Special hold"), (151, 151, "Special hold"), (154, 154, "Special hold"))

# What can be added: published items that go in a hangar. Blueprints need a product, or the server cannot load them.
ADDABLE = (
    " FROM invTypes t JOIN invGroups g ON g.groupID=t.groupID JOIN invCategories c ON c.categoryID=g.categoryID"
    " LEFT JOIN invBlueprintTypes b ON b.blueprintTypeID=t.typeID LEFT JOIN invTypes p ON p.typeID=b.productTypeID"
    f" WHERE t.published+0 AND g.published+0 AND c.published+0 AND g.groupID NOT IN ({CAPSULE_GROUP},{UNLOADABLE_GROUP})"
    f" AND (g.categoryID<>{CELESTIAL} OR g.groupID IN {CONTAINER_GROUPS}) AND (g.categoryID<>{BLUEPRINT} OR p.typeID IS NOT NULL)")


def volume_of(row, packaged=True):
    return float(PACKAGED.get(row["groupID"], row["volume"]) if packaged else row["volume"])


def catalog(cursor):
    return {
        "items": [{"id": r["typeID"], "name": r["typeName"], "group": r["groupName"], "volume": volume_of(r)}
                  for r in rows(cursor, "SELECT t.typeID, t.typeName, t.volume, g.groupID, g.groupName" + ADDABLE + " ORDER BY t.typeName, t.typeID")],
        "stations": [{"id": r["stationID"], "name": r["stationName"]}
                     for r in rows(cursor, "SELECT stationID, stationName FROM staStations ORDER BY stationName")],
    }


# --- reading ---------------------------------------------------------------

def slot(flag):
    return next((label for low, high, label in SLOTS if low <= flag <= high), "")


def current_ship(cursor, character_id):
    """The ship they are flying, or None when they have only a capsule. Its cargo hold can take new items."""
    found = rows(cursor,
        "SELECT e.itemID, e.itemName, e.locationID, t.typeName, t.capacity, t.groupID FROM chrCharacters c"
        " JOIN entity e ON e.itemID=c.shipID AND e.ownerID=c.characterID JOIN invTypes t ON t.typeID=e.typeID"
        " WHERE c.characterID=%s", character_id)
    return found[0] if found and found[0]["groupID"] != CAPSULE_GROUP else None


def owned(cursor, character_id):
    ship = current_ship(cursor, character_id)
    pilot = rows(cursor, "SELECT stationID FROM chrCharacters WHERE characterID=%s", character_id)
    if not pilot:
        raise EditError("That character no longer exists. Reload the page.")
    station = pilot[0]["stationID"]

    items = {}
    for r in rows(cursor,
            "SELECT e.itemID, e.itemName, e.typeID, e.locationID, e.flag, e.singleton, e.quantity, t.typeName, t.volume, g.groupID, g.groupName"
            " FROM entity e JOIN invTypes t ON t.typeID=e.typeID JOIN invGroups g ON g.groupID=t.groupID"
            " WHERE e.ownerID=%s AND g.categoryID<>%s AND e.flag NOT IN (%s,%s)", character_id, OWNER, CAPSULE, CLONE):
        if r["locationID"] == character_id and r["flag"] in SKILL_FLAGS:
            continue
        items[r["itemID"]] = r

    contents, places = {}, {}
    for r in items.values():
        if r["locationID"] in items and r["locationID"] != r["itemID"]:
            contents.setdefault(r["locationID"], []).append(r)
        else:
            places.setdefault(r["locationID"], []).append(r)

    def describe(r, depth=0):
        custom = r["itemName"] if r["singleton"] and r["itemName"] != r["typeName"] else ""
        inside = sorted(contents.get(r["itemID"], []), key=lambda i: (not slot(i["flag"]), i["flag"], i["typeName"]))
        return {
            "id": r["itemID"], "type": r["typeID"], "name": r["typeName"], "custom": custom, "group": r["groupName"],
            "quantity": 1 if r["singleton"] else r["quantity"], "slot": slot(r["flag"]), "flying": bool(ship) and r["itemID"] == ship["itemID"],
            "contents": [describe(i, depth + 1) for i in inside] if depth < 5 else [],
        }

    names = {}
    if places:
        marks = ",".join(["%s"] * len(places))
        names = {r["id"]: ("station", r["name"]) for r in rows(cursor,
            f"SELECT stationID AS id, stationName AS name FROM staStations WHERE stationID IN ({marks})", *places)}
        names.update({r["id"]: ("space", f"In space in {r['name']}") for r in rows(cursor,
            f"SELECT solarSystemID AS id, solarSystemName AS name FROM mapSolarSystems WHERE solarSystemID IN ({marks})", *places)})
    names[character_id] = ("implants", "Implants and boosters")
    listed = []
    for location, inside in places.items():
        kind, name = names.get(location, ("other", f"Somewhere else (location {location})"))
        listed.append({"id": location, "kind": kind, "name": name, "here": location == (station or (ship and ship["locationID"])),
                       "items": [describe(r) for r in sorted(inside, key=lambda i: (not ship or i["itemID"] != ship["itemID"], not contents.get(i["itemID"]), i["typeName"]))]})
    if station and station not in places:
        found = rows(cursor, "SELECT stationName FROM staStations WHERE stationID=%s", station)
        if found:
            listed.append({"id": station, "kind": "station", "name": found[0]["stationName"], "here": True, "items": []})
    listed.sort(key=lambda p: (not p["here"], ("station", "space", "implants", "other").index(p["kind"]), p["name"]))

    hold = None
    if ship:
        cargo = [i for i in contents.get(ship["itemID"], []) if i["flag"] == CARGO]
        hold = {"id": ship["itemID"], "name": ship["typeName"], "capacity": float(ship["capacity"]),
                "used": sum(volume_of(i, not i["singleton"]) * (1 if i["singleton"] else i["quantity"]) for i in cargo)}
    return {"places": listed, "ship": hold}


# --- adding ----------------------------------------------------------------

def check(cursor, character_id, wanted):
    """Returns the rows to add, or raises EditError before anything is written."""
    if not isinstance(wanted, list) or not 0 < len(wanted) <= MOST_LINES:
        raise EditError(f"Add between 1 and {MOST_LINES} different items at a time.")
    whole = lambda value: isinstance(value, int) and not isinstance(value, bool)
    for entry in wanted:
        if not isinstance(entry, dict) or not whole(entry.get("type")) or not (whole(entry.get("place")) or entry.get("place") == "ship"):
            raise EditError("The items to add could not be read.")
        if not whole(entry.get("quantity")) or not 1 <= entry["quantity"] <= MOST:
            raise EditError(f"Quantities have to be whole numbers from 1 to {MOST:,}.")

    types = {entry["type"] for entry in wanted}
    marks = ",".join(["%s"] * len(types))
    known = {r["typeID"]: r for r in rows(cursor,
        "SELECT t.typeID, t.typeName, g.groupID, g.categoryID" + ADDABLE + f" AND t.typeID IN ({marks})", *types)}
    stations = {entry["place"] for entry in wanted if entry["place"] != "ship"}
    if stations:
        marks = ",".join(["%s"] * len(stations))
        stations -= {r["stationID"] for r in rows(cursor, f"SELECT stationID FROM staStations WHERE stationID IN ({marks})", *stations)}
    if stations:
        raise EditError(f"There is no station with ID {min(stations)}.")
    ship = current_ship(cursor, character_id)

    clean = []
    for entry in wanted:
        if entry["type"] not in known:
            raise EditError(f"There is no item with ID {entry['type']} that can be added.")
        if entry["place"] == "ship" and not ship:
            raise EditError("They are not flying a ship, so there is no cargo hold to put items in.")
        kind = known[entry["type"]]
        clean.append({"type": kind["typeID"], "name": kind["typeName"], "group": kind["groupID"], "category": kind["categoryID"], "quantity": entry["quantity"],
                      "location": ship["itemID"] if entry["place"] == "ship" else entry["place"], "flag": CARGO if entry["place"] == "ship" else HANGAR})
    return clean


def starting_attributes(cursor, item):
    """What the server gives a new container or structure on top of its type's own attributes."""
    if item["group"] not in CONTAINER_GROUPS and item["category"] not in STRUCTURES:
        return {}
    own = {r["attributeID"]: r["value"] for r in rows(cursor,
        "SELECT attributeID, COALESCE(valueInt, valueFloat) AS value FROM dgmTypeAttributes WHERE typeID=%s", item["type"])}
    values = {SHIELD_CHARGE: own.get(SHIELD_CAPACITY) or 0, ARMOR_DAMAGE: 0}
    if item["category"] in STRUCTURES:
        values.update({a: v for a, v in [(DAMAGE, 0), *((r, 1) for r in RESONANCES)] if a not in own})
    return values


def add(cursor, character_id, items, added):
    """Appends to `added` as it goes, so that a failure halfway can still be undone."""
    for item in items:
        cursor.execute("INSERT INTO entity (itemName, typeID, ownerID, locationID, flag, contraband, singleton, quantity, x, y, z, customInfo)"
                       " VALUES (%s,%s,%s,%s,%s,0,0,%s,0,0,0,'')",
                       (item["name"], item["type"], character_id, item["location"], item["flag"], item["quantity"]))
        item_id = cursor.lastrowid
        added.append({"id": item_id, **{k: item[k] for k in ("type", "name", "location", "flag", "quantity")}})
        if item["category"] == BLUEPRINT:   # an unresearched original
            cursor.execute("INSERT INTO invBlueprints (itemID, copy, mLevel, pLevel, runs) VALUES (%s,0,0,0,-1)", (item_id,))
        for attribute, value in starting_attributes(cursor, item).items():
            cursor.execute("INSERT INTO entity_attributes (itemID, attributeID, valueInt, valueFloat) VALUES (%s,%s,%s,NULL)", (item_id, attribute, int(value)))


# --- undoing ---------------------------------------------------------------

def last_login(cursor, character_id):
    return int(rows(cursor, "SELECT logonDateTime FROM chrCharacters WHERE characterID=%s", character_id)[0]["logonDateTime"])


def check_removable(cursor, name, character_id, login_when_added):
    if last_login(cursor, character_id) != login_when_added and game_server_running():
        raise EditError(f"{name} has logged in since these items were added, so the server has them in memory and would bring them back."
                        " Stop the game server, then undo.")


def remove(cursor, character_id, added):
    """Takes back added items that are still exactly as they were added. Returns the names of the rest."""
    kept = []
    for item in added:
        untouched = rows(cursor,
            "SELECT 1 FROM entity WHERE itemID=%s AND typeID=%s AND ownerID=%s AND locationID=%s AND flag=%s AND singleton=0 AND quantity=%s",
            item["id"], item["type"], character_id, item["location"], item["flag"], item["quantity"])
        if not untouched:
            kept.append(item["name"])
            continue
        for table in ("entity_attributes", "invBlueprints", "entity"):
            cursor.execute(f"DELETE FROM {table} WHERE itemID=%s", (item["id"],))
    return kept
