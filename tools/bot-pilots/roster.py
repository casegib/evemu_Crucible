"""The bots' accounts and characters in the server's database.

Accounts are made here rather than by the server's own automatic sign-up, which gives new accounts whatever role
autoAccountRole says. In the stock settings that is a developer.
"""
import logging
import os
import secrets
from collections import namedtuple
from contextlib import contextmanager

import pymysql

PLAYER_ROLE = 6917529029788565504       # ROLE_LOGIN | ROLE_PLAYER | ROLE_IGB, an ordinary player
ACCOUNT = "bot_pilot_{:02d}"
OURS = "accountName LIKE 'bot\\_pilot\\_%%'"
FIRST_CLIENT_ID = 900000                # the server counts up from 1 in 16 bits, so these never meet its own
FALLBACK_SYSTEM = "Nonni"
HANGAR = 4

# name, gender (1 male, 0 female), bloodline, ancestry, school
Profile = namedtuple("Profile", "name gender bloodline ancestry school")
PROFILES = [Profile(*row) for row in (
    ("Aino Korhala", 0, 1, 11, 17), ("Torvald Eskarin", 1, 3, 20, 14), ("Merel Dastane", 0, 7, 14, 20),
    ("Ishaan Vakoula", 1, 6, 4, 12), ("Jukka Rautaniemi", 1, 2, 7, 18), ("Sefa Orluun", 0, 4, 22, 15),
    ("Corvin Thassal", 1, 8, 16, 21), ("Naeva Sarkiri", 0, 5, 2, 13), ("Riko Tamahashi", 0, 11, 31, 19),
    ("Brannoc Vey", 1, 14, 42, 16), ("Lisette Aumont", 0, 7, 13, 22), ("Hadrik Moush", 1, 13, 38, 11),
    ("Petra Ylonen", 0, 2, 8, 17), ("Osric Haldane", 1, 3, 19, 15), ("Wen Zhaolin", 1, 12, 36, 21),
    ("Tamsin Oru", 0, 4, 23, 14), ("Eero Kivimaa", 1, 1, 10, 18), ("Yasmira Kador", 0, 5, 1, 12),
    ("Dorian Mestral", 1, 8, 17, 20), ("Kaija Suoranta", 0, 11, 33, 19),
)]

Pilot = namedtuple("Pilot", "number account password profile character")
System = namedtuple("System", "id name constellation region stations")

log = logging.getLogger("roster")


@contextmanager
def database():
    connection = pymysql.connect(
        host=os.environ.get("MARIADB_HOST", "db"),
        port=int(os.environ.get("MARIADB_PORT", "3306")),
        user=os.environ.get("MARIADB_USER", "evemu"),
        password=os.environ.get("MARIADB_PASSWORD", "evemu"),
        database=os.environ.get("MARIADB_DATABASE", "evemu"),
        charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor, connect_timeout=5, autocommit=True,
    )
    try:
        with connection.cursor() as cursor:
            yield cursor
    finally:
        connection.close()


def rows(cursor, sql, *args):
    cursor.execute(sql, args)
    return cursor.fetchall()


def pilots(count):
    """The first count bots, making the accounts that do not exist yet."""
    if not 1 <= count <= len(PROFILES):
        raise SystemExit(f"BOT_PILOTS has to be between 1 and {len(PROFILES)}.")
    with database() as cursor:
        for number in range(1, count + 1):
            cursor.execute(
                "INSERT IGNORE INTO account (accountName, password, hash, role, clientID) VALUES (%s, %s, '', %s, %s)",
                (ACCOUNT.format(number), secrets.token_hex(12), PLAYER_ROLE, FIRST_CLIENT_ID + number))
        return [pilot(number, cursor) for number in range(1, count + 1)]


def pilot(number, cursor):
    found = rows(cursor, "SELECT a.accountName, a.password, c.characterID FROM account a LEFT JOIN chrCharacters c USING (accountID)"
                         " WHERE a.accountName=%s ORDER BY c.characterID LIMIT 1", ACCOUNT.format(number))[0]
    return Pilot(number, found["accountName"], found["password"], PROFILES[number - 1], found["characterID"])


# --- where they live -----------------------------------------------------------

def home_system(name):
    """The named system, or without a name the one you last played in. It needs two stations to fly between."""
    with database() as cursor:
        if name:
            found = rows(cursor, "SELECT solarSystemID FROM mapSolarSystems WHERE solarSystemName=%s", name)
            if not found:
                raise SystemExit(f"BOT_SYSTEM: there is no solar system called {name!r}.")
            system = load_system(cursor, found[0]["solarSystemID"])
            if len(system.stations) < 2:
                raise SystemExit(f"BOT_SYSTEM: {system.name} has {len(system.stations)} station(s), and the pilots need two to fly between.")
            return system
        played = rows(cursor, "SELECT c.solarSystemID FROM chrCharacters c JOIN account a USING (accountID)"
                              f" WHERE c.logonDateTime > 0 AND NOT {OURS} ORDER BY c.logonDateTime DESC LIMIT 1")
        if not played:
            return load_system(cursor, rows(cursor, "SELECT solarSystemID FROM mapSolarSystems WHERE solarSystemName=%s", FALLBACK_SYSTEM)[0]["solarSystemID"])
        return nearest_with_stations(cursor, played[0]["solarSystemID"])


def nearest_with_stations(cursor, start):
    suitable = {r["solarSystemID"] for r in rows(cursor, "SELECT solarSystemID FROM staStations GROUP BY solarSystemID HAVING COUNT(*) > 1")}
    gates = {}
    for r in rows(cursor, "SELECT fromSolarSystemID a, toSolarSystemID b FROM mapSolarSystemJumps"):
        gates.setdefault(r["a"], []).append(r["b"])
    seen, queue = {start}, [start]
    for system in queue:
        if system in suitable:
            return load_system(cursor, system)
        fresh = [s for s in gates.get(system, ()) if s not in seen]
        seen.update(fresh)
        queue += fresh
    raise SystemExit("No system with two stations can be reached from where you last played. Set BOT_SYSTEM.")


def load_system(cursor, system_id):
    system = rows(cursor, "SELECT solarSystemName name, constellationID, regionID FROM mapSolarSystems WHERE solarSystemID=%s", system_id)[0]
    stations = {r["stationID"]: r["stationName"] for r in
                rows(cursor, "SELECT stationID, stationName FROM staStations WHERE solarSystemID=%s", system_id)}
    return System(system_id, system["name"], system["constellationID"], system["regionID"], stations)


def whereabouts(character):
    """The system a character is in, their station (0 in space), their ship, and whether they are logged in."""
    with database() as cursor:
        return rows(cursor, "SELECT c.solarSystemID system, c.stationID station, c.shipID ship, c.online + a.online online"
                            " FROM chrCharacters c JOIN account a USING (accountID) WHERE c.characterID=%s", character)[0]


def move(character, system, station):
    """Put a logged-out character, with their ship and capsule, in a station. The server reads all of it at login."""
    with database() as cursor:
        who = rows(cursor, "SELECT c.shipID, c.capsuleID, c.online + a.online online FROM chrCharacters c"
                           f" JOIN account a USING (accountID) WHERE c.characterID=%s AND {OURS}", character)[0]
        if who["online"]:
            raise RuntimeError(f"character {character} is still logged in")
        cursor.execute("UPDATE chrCharacters SET stationID=%s, locationID=%s, solarSystemID=%s, constellationID=%s, regionID=%s WHERE characterID=%s",
                       (station, station, system.id, system.constellation, system.region, character))
        if who["shipID"] != who["capsuleID"]:
            cursor.execute("UPDATE entity SET locationID=%s, flag=%s, x=0, y=0, z=0 WHERE itemID=%s AND ownerID=%s",
                           (station, HANGAR, who["shipID"], character))
        cursor.execute("UPDATE entity SET locationID=%s WHERE itemID=%s AND ownerID=%s", (system.id, who["capsuleID"], character))
