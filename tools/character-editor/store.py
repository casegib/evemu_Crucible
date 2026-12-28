"""Reads and writes characters the same way the EVEmu server does.

Where each value lives, and which server code it has to agree with:
  skills       entity (flag 7, or 61 while training) + entity_attributes 276/280   Skill.cpp
  attributes   chrCharacterAttributes                                              ItemDB::SaveAttributes
  corporation  chrCharacters, chrEmployment, crpCorporation.memberCount            CharacterDB::AddEmployment
  the rest     chrCharacters                                                       CharacterDB::SaveCharacter
"""
import hashlib
import json
import math
import os
import socket
import struct
import time
from contextlib import contextmanager

import pymysql

SKILL_CATEGORY = 16
FLAG_SKILL, FLAG_TRAINING = 7, 61
ATTR_RANK, ATTR_SP, ATTR_LEVEL = 275, 276, 280
REQUIREMENTS = ((182, 277), (183, 278), (184, 279))
ATTRIBUTES = {"charisma": 164, "intelligence": 165, "memory": 166, "perception": 167, "willpower": 168}
EVENT_GM_GIFT = 39
WALLET_KEY = 1000

# field: (column, lowest, highest)
NUMBERS = {
    "isk": ("balance", 0, 1e15),
    "aurum": ("aurBalance", 0, 1e12),
    "security": ("securityRating", -10, 10),
    "bounty": ("bounty", 0, 1e15),
}
TEXTS = {"title": 100, "description": 300}
CORP_COLUMNS = (
    "corporationID", "baseID", "corpAccountKey", "corpRole", "rolesAtAll", "rolesAtHQ", "rolesAtBase", "rolesAtOther",
    "grantableRoles", "grantableRolesAtHQ", "grantableRolesAtBase", "grantableRolesAtOther", "titleMask", "startDateTime",
)


class EditError(Exception):
    """Something the person using the editor can act on."""


def points_for_level(level, rank):
    """EvEMath::Skill::PointsAtLevel, including its rounding through a 32-bit float."""
    if level <= 0:
        return 0
    exact = math.pow(math.sqrt(32), min(level, 5) - 1) * 250 * rank
    return math.ceil(struct.unpack("f", struct.pack("f", exact))[0])


def filetime_now():
    return int((time.time() + 11644473600) * 10_000_000)


@contextmanager
def database():
    connection = pymysql.connect(
        host=os.environ.get("MARIADB_HOST", "db"),
        port=int(os.environ.get("MARIADB_PORT", "3306")),
        user=os.environ.get("MARIADB_USER", "evemu"),
        password=os.environ.get("MARIADB_PASSWORD", "evemu"),
        database=os.environ.get("MARIADB_DATABASE", "evemu"),
        charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor, connect_timeout=5,
    )
    try:
        with connection.cursor() as cursor:
            yield cursor
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def rows(cursor, sql, *args):
    cursor.execute(sql, args)
    return cursor.fetchall()


def game_server_running():
    address = (os.environ.get("EVEMU_HOST", "server"), int(os.environ.get("EVEMU_PORT", "26000")))
    try:
        socket.create_connection(address, timeout=1).close()
        return True
    except OSError:
        return False


def in_game(cursor, character_id):
    found = rows(cursor, "SELECT online FROM chrCharacters WHERE characterID=%s", character_id)
    # A crash leaves the flag set, so it only counts while the server is up.
    return bool(found and found[0]["online"]) and game_server_running()


# --- reading ---------------------------------------------------------------

def catalog(cursor):
    values = {}
    for row in rows(cursor,
            "SELECT a.typeID, a.attributeID, COALESCE(a.valueInt, a.valueFloat) AS value FROM dgmTypeAttributes a"
            " JOIN invTypes t ON t.typeID=a.typeID JOIN invGroups g ON g.groupID=t.groupID"
            " WHERE g.categoryID=%s AND a.attributeID IN (275,182,183,184,277,278,279)", SKILL_CATEGORY):
        values.setdefault(row["typeID"], {})[row["attributeID"]] = row["value"]
    skills = []
    for row in rows(cursor,
            "SELECT t.typeID, t.typeName, (t.published+0 AND g.published+0) AS published, t.description, g.groupID, g.groupName FROM invTypes t"
            " JOIN invGroups g ON g.groupID=t.groupID WHERE g.categoryID=%s ORDER BY g.groupName, t.typeName", SKILL_CATEGORY):
        attrs = values.get(row["typeID"], {})
        skills.append({
            "id": row["typeID"], "name": row["typeName"], "group": row["groupName"], "published": bool(row["published"]),
            "description": row["description"] or "", "rank": float(attrs.get(ATTR_RANK) or 1),
            "requires": [[int(attrs[s]), int(attrs.get(l) or 1)] for s, l in REQUIREMENTS if attrs.get(s)],
        })
    corporations = [
        {"id": r["corporationID"], "name": r["corporationName"], "ticker": r["tickerName"]}
        for r in rows(cursor, "SELECT corporationID, corporationName, tickerName FROM crpCorporation WHERE deleted=0 ORDER BY corporationName")
    ]
    return {"skills": skills, "corporations": corporations}


def characters(cursor):
    found = rows(cursor,
        "SELECT c.characterID AS id, c.characterName AS name, a.accountName AS account, k.corporationName AS corporation, c.online"
        " FROM chrCharacters c LEFT JOIN account a ON a.accountID=c.accountID"
        " LEFT JOIN crpCorporation k ON k.corporationID=c.corporationID ORDER BY c.characterName")
    running = any(r["online"] for r in found) and game_server_running()
    for row in found:
        row["online"] = bool(row["online"]) and running
    return found


def skill_items(cursor, character_id):
    """typeID -> item rows. A character should have one of each, but duplicates do turn up."""
    items = {}
    for row in rows(cursor,
            "SELECT e.itemID, e.typeID, e.flag, COALESCE(l.valueInt, l.valueFloat, 0) AS level, COALESCE(p.valueInt, p.valueFloat, 0) AS sp"
            " FROM entity e JOIN invTypes t ON t.typeID=e.typeID JOIN invGroups g ON g.groupID=t.groupID AND g.categoryID=%s"
            " LEFT JOIN entity_attributes l ON l.itemID=e.itemID AND l.attributeID=%s"
            " LEFT JOIN entity_attributes p ON p.itemID=e.itemID AND p.attributeID=%s"
            " WHERE e.locationID=%s AND e.flag IN (%s,%s) ORDER BY level DESC, sp DESC, e.itemID",
            SKILL_CATEGORY, ATTR_LEVEL, ATTR_SP, character_id, FLAG_SKILL, FLAG_TRAINING):
        items.setdefault(row["typeID"], []).append(row)
    return items


def character(cursor, character_id):
    found = rows(cursor, "SELECT * FROM chrCharacters WHERE characterID=%s", character_id)
    if not found:
        raise EditError("That character no longer exists. Reload the page.")
    row = found[0]
    state = {"id": row["characterID"], "name": row["characterName"], "corporation": row["corporationID"]}
    for field, (column, _, _) in NUMBERS.items():
        state[field] = round(float(row[column] or 0), 2)
    for field in TEXTS:
        state[field] = row[field] or ""
    saved = {r["attributeID"]: r["value"] for r in rows(cursor,
        "SELECT attributeID, COALESCE(valueInt, valueFloat, 0) AS value FROM chrCharacterAttributes WHERE charID=%s", character_id)}
    state["attributes"] = {name: int(saved.get(number, 0)) for name, number in ATTRIBUTES.items()}
    state["skills"] = {str(t): {"level": int(i[0]["level"]), "sp": int(i[0]["sp"])}
                       for t, i in sorted(skill_items(cursor, character_id).items())}
    state["queue"] = [r["typeID"] for r in rows(cursor,
        "SELECT DISTINCT typeID FROM chrSkillQueue WHERE characterID=%s ORDER BY typeID", character_id)]
    state["ceo"] = bool(rows(cursor, "SELECT 1 FROM crpCorporation WHERE corporationID=%s AND ceoID=%s", row["corporationID"], character_id))
    # Lets a save notice that the game, or another tab, changed the character since it was opened.
    state["revision"] = hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()[:16]
    state["online"] = bool(row["online"]) and game_server_running()
    return state


# --- checking --------------------------------------------------------------

def check(cursor, state, changes):
    """Returns the changes in a clean form, or raises EditError. Nothing is written until all of it passes."""
    if not isinstance(changes, dict):
        raise EditError("The changes could not be read.")
    clean = {}
    for field, value in changes.items():
        if field in NUMBERS:
            _, low, high = NUMBERS[field]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
                raise EditError(f"{field.capitalize()} has to be a number from {low:,.0f} to {high:,.0f}.")
            clean[field] = round(float(value), 2)
        elif field in TEXTS:
            if not isinstance(value, str) or len(value) > TEXTS[field]:
                raise EditError(f"{field.capitalize()} can be up to {TEXTS[field]} characters.")
            clean[field] = value
        elif field == "attributes":
            if not isinstance(value, dict):
                raise EditError("The attributes could not be read.")
            for name, number in value.items():
                if name not in ATTRIBUTES or isinstance(number, bool) or not isinstance(number, int) or not 1 <= number <= 100:
                    raise EditError("Attributes have to be whole numbers from 1 to 100.")
            clean[field] = dict(value)
        elif field == "corporation":
            if not rows(cursor, "SELECT 1 FROM crpCorporation WHERE corporationID=%s AND deleted=0", value if isinstance(value, int) else 0):
                raise EditError("That corporation does not exist.")
            if state["ceo"] and value != state["corporation"]:
                raise EditError(f"{state['name']} is the CEO of their corporation. Hand over the CEO role in the game first.")
            clean[field] = value
        elif field == "skills":
            if not isinstance(value, dict):
                raise EditError("The skills could not be read.")
            known = {r["typeID"] for r in rows(cursor,
                "SELECT t.typeID FROM invTypes t JOIN invGroups g ON g.groupID=t.groupID WHERE g.categoryID=%s", SKILL_CATEGORY)}
            clean[field] = {}
            for type_id, level in value.items():
                if not str(type_id).isdigit() or int(type_id) not in known:
                    raise EditError(f"There is no skill with ID {type_id}.")
                if level is not None and (isinstance(level, bool) or not isinstance(level, int) or not 0 <= level <= 5):
                    raise EditError("Skill levels go from 0 to 5.")
                clean[field][int(type_id)] = level
        else:
            raise EditError(f"The editor cannot change '{field}'.")
    return clean


# --- writing ---------------------------------------------------------------

def inverse(cursor, state, changes):
    """The changes that would put everything back, for undo."""
    back = {f: state[f] for f in changes if f in NUMBERS or f in TEXTS}
    if "attributes" in changes:
        back["attributes"] = {n: state["attributes"][n] for n in changes["attributes"] if state["attributes"][n]}
    if "skills" in changes:
        back["skills"] = {str(t): state["skills"].get(str(t)) for t in changes["skills"]}
        back["queue"] = rows(cursor, "SELECT orderIndex, typeID, level, startTime, endTime FROM chrSkillQueue WHERE characterID=%s", state["id"])
    if "corporation" in changes:
        back["corporation"] = rows(cursor, f"SELECT {', '.join(CORP_COLUMNS)} FROM chrCharacters WHERE characterID=%s", state["id"])[0]
    return back


def write_attribute(cursor, item_id, attribute_id, value):
    cursor.execute("INSERT INTO entity_attributes (itemID, attributeID, valueInt, valueFloat) VALUES (%s,%s,%s,NULL)"
                   " ON DUPLICATE KEY UPDATE valueInt=VALUES(valueInt), valueFloat=NULL", (item_id, attribute_id, value))


def write_skills(cursor, character_id, wanted):
    """wanted: typeID -> None to remove, a level, or {"level", "sp"} when undoing."""
    items = skill_items(cursor, character_id)
    ranks = {r["typeID"]: float(r["value"] or 1) for r in rows(cursor,
        "SELECT typeID, COALESCE(valueInt, valueFloat) AS value FROM dgmTypeAttributes WHERE attributeID=%s", ATTR_RANK)}
    names = {}
    if wanted:
        marks = ",".join(["%s"] * len(wanted))
        names = {r["typeID"]: r["typeName"] for r in rows(cursor, f"SELECT typeID, typeName FROM invTypes WHERE typeID IN ({marks})", *wanted)}
    queued = {r["typeID"] for r in rows(cursor, "SELECT typeID FROM chrSkillQueue WHERE characterID=%s", character_id)}

    for type_id, target in wanted.items():
        owned = items.get(type_id, [])
        surplus = owned if target is None else owned[1:]
        for item in surplus:
            cursor.execute("DELETE FROM entity_attributes WHERE itemID=%s", (item["itemID"],))
            cursor.execute("DELETE FROM entity WHERE itemID=%s", (item["itemID"],))
        if target is None:
            continue
        level = target["level"] if isinstance(target, dict) else target
        points = target["sp"] if isinstance(target, dict) else points_for_level(level, ranks.get(type_id, 1.0))
        if owned:
            item_id = owned[0]["itemID"]
        else:
            cursor.execute("INSERT INTO entity (itemName, typeID, ownerID, locationID, flag, contraband, singleton, quantity, x, y, z, customInfo)"
                           " VALUES (%s,%s,%s,%s,%s,0,1,1,0,0,0,'')", (names[type_id], type_id, character_id, character_id, FLAG_SKILL))
            item_id = cursor.lastrowid
        write_attribute(cursor, item_id, ATTR_LEVEL, level)
        write_attribute(cursor, item_id, ATTR_SP, points)
        cursor.execute("INSERT INTO chrSkillHistory (eventTypeID, characterID, logDate, skillTypeID, skillLevel, absolutePoints)"
                       " VALUES (%s,%s,%s,%s,%s,%s)", (EVENT_GM_GIFT, character_id, filetime_now(), type_id, level, points))

    # Queue entries are chained by start and end time, so one cannot simply be taken out of the middle.
    if queued & set(wanted):
        cursor.execute("DELETE FROM chrSkillQueue WHERE characterID=%s", (character_id,))
        cursor.execute("UPDATE entity SET flag=%s WHERE locationID=%s AND flag=%s", (FLAG_SKILL, character_id, FLAG_TRAINING))

    total = sum(int(i[0]["sp"]) for i in skill_items(cursor, character_id).values())
    cursor.execute("UPDATE chrCharacters SET skillPoints=%s WHERE characterID=%s", (total, character_id))


def write_corporation(cursor, state, target):
    old, now = state["corporation"], filetime_now()
    if isinstance(target, dict):    # undo: the old roles come back as well
        values = target
    else:
        station = rows(cursor, "SELECT stationID FROM crpCorporation WHERE corporationID=%s", target)[0]["stationID"]
        values = dict.fromkeys(CORP_COLUMNS, 0)
        values.update(corporationID=target, baseID=station, corpAccountKey=WALLET_KEY, startDateTime=now)
    new = values["corporationID"]
    if new == old:
        return
    cursor.execute(f"UPDATE chrCharacters SET {', '.join(c + '=%s' for c in CORP_COLUMNS)} WHERE characterID=%s",
                   [values[c] for c in CORP_COLUMNS] + [state["id"]])
    cursor.execute("INSERT INTO chrEmployment (characterID, corporationID, startDate, deleted) VALUES (%s,%s,%s,0)", (state["id"], new, now))
    cursor.execute("UPDATE crpCorporation SET memberCount=IF(memberCount>0, memberCount-1, 0) WHERE corporationID=%s", (old,))
    cursor.execute("UPDATE crpCorporation SET memberCount=memberCount+1 WHERE corporationID=%s", (new,))


def write(cursor, state, changes):
    character_id = state["id"]
    for field, value in changes.items():
        if field in NUMBERS:
            cursor.execute(f"UPDATE chrCharacters SET {NUMBERS[field][0]}=%s WHERE characterID=%s", (value, character_id))
        elif field in TEXTS:
            cursor.execute(f"UPDATE chrCharacters SET {field}=%s WHERE characterID=%s", (value, character_id))
        elif field == "attributes":
            for name, number in value.items():
                # There is no unique key on this table, so replace the row by hand.
                cursor.execute("DELETE FROM chrCharacterAttributes WHERE charID=%s AND attributeID=%s", (character_id, ATTRIBUTES[name]))
                cursor.execute("INSERT INTO chrCharacterAttributes (charID, attributeID, valueInt, valueFloat) VALUES (%s,%s,%s,NULL)",
                               (character_id, ATTRIBUTES[name], number))
        elif field == "corporation":
            write_corporation(cursor, state, value)
        elif field == "skills":
            write_skills(cursor, character_id, {int(t): v for t, v in value.items()})
    for entry in changes.get("queue", []):
        cursor.execute("INSERT INTO chrSkillQueue (characterID, orderIndex, typeID, level, startTime, endTime) VALUES (%s,%s,%s,%s,%s,%s)",
                       (character_id, entry["orderIndex"], entry["typeID"], entry["level"], entry["startTime"], entry["endTime"]))
