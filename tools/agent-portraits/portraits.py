"""Downloads the portraits of NPC agents from CCP's image service into the server's image cache."""
import argparse
import io
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request

import pymysql
from PIL import Image

SOURCE = os.environ.get("PORTRAIT_SOURCE", "https://images.evetech.net")
FOLDER = pathlib.Path(os.environ.get("IMAGE_CACHE", "/app/image_cache")) / "Character"
# The server shrinks nothing. It sends the 512 file for every size the client asks for, except 50,
# the size of the agent list in a station, which needs a file of its own.
SIZES = (512, 50)
TRIES = 4
GIVE_UP_AFTER = 5  # agents in a row

AGENTS = """
    SELECT a.agentID, COALESCE(n.characterName, a.agentID) AS name
    FROM agtAgents a
    LEFT JOIN chrNPCCharacters n ON n.characterID = a.agentID
    LEFT JOIN staStations s ON s.stationID = a.locationID
    LEFT JOIN mapSolarSystems y ON y.solarSystemID = COALESCE(s.solarSystemID, a.locationID)
"""


class Unavailable(Exception):
    """The image service can't be reached or answers with something else than a picture."""


def find_agents(station=None, system=None):
    where, values = "", ()
    if station:
        where, values = "WHERE s.stationName = %s", (station,)
    elif system:
        where, values = "WHERE y.solarSystemName = %s", (system,)
    connection = pymysql.connect(
        host=os.environ.get("MARIADB_HOST", "db"),
        port=int(os.environ.get("MARIADB_PORT", "3306")),
        user=os.environ.get("MARIADB_USER", "evemu"),
        password=os.environ.get("MARIADB_PASSWORD", "evemu"),
        database=os.environ.get("MARIADB_DATABASE", "evemu"),
        charset="utf8mb4", connect_timeout=5,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute(f"{AGENTS} {where} ORDER BY a.agentID", values)
            return list(cursor.fetchall())
    finally:
        connection.close()


def fetch(character_id, pause=2.0):
    """The portrait as the service sends it, or None if it has none."""
    request = urllib.request.Request(
        f"{SOURCE}/characters/{character_id}/portrait?size=512",
        headers={"User-Agent": "evemu-agent-portraits/1.0", "Accept": "image/jpeg"})
    for attempt in range(1, TRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code in (404, 410):
                return None
            problem = f"HTTP {error.code}"
            if error.code < 500 and error.code != 429:
                break
        except OSError as error:
            problem = str(getattr(error, "reason", error))
        if attempt < TRIES:
            time.sleep(pause * 2 ** (attempt - 1))
    raise Unavailable(problem)


def render(data):
    """Every size as a plain baseline JPEG, the only kind the 2012 client is known to load."""
    try:
        picture = Image.open(io.BytesIO(data)).convert("RGB")
    except OSError as error:
        raise Unavailable("the answer is not a picture") from error
    files = {}
    for size in SIZES:
        out = io.BytesIO()
        picture.resize((size, size), Image.Resampling.LANCZOS).save(out, "JPEG", quality=90)
        files[size] = out.getvalue()
    return files


def path_of(agent_id, size):
    return FOLDER / f"{agent_id}_{size}.jpg"


def save(agent_id, files):
    for size, data in files.items():
        path = path_of(agent_id, size)
        part = path.with_suffix(".part")  # the server never sees half a file
        part.write_bytes(data)
        part.replace(path)


def download(agents, delay):
    FOLDER.mkdir(parents=True, exist_ok=True)
    todo = [agent for agent in agents if not all(path_of(agent[0], size).exists() for size in SIZES)]
    print(f"{len(agents)} agents, {len(agents) - len(todo)} already have a portrait.")
    if not todo:
        return True
    silhouette = fetch(1)  # what the service sends for a character without a portrait
    saved, missing, failed, in_a_row = 0, 0, 0, 0
    for number, (agent_id, name) in enumerate(todo, 1):
        try:
            data = fetch(agent_id)
            if data is None or data == silhouette:
                missing += 1
                print(f"No portrait for {name} ({agent_id}).")
            else:
                save(agent_id, render(data))
                saved += 1
            in_a_row = 0
        except Unavailable as error:
            failed += 1
            in_a_row += 1
            print(f"{name} ({agent_id}) failed: {error}")
            if in_a_row == GIVE_UP_AFTER:
                print("Stopping, the image service does not answer. Run this again later to go on.")
                break
        if number % 100 == 0:
            print(f"{number} of {len(todo)} done.")
        time.sleep(delay)
    print(f"Saved {saved}, no portrait for {missing}, failed {failed}.")
    return not failed


def remove(agents):
    removed = 0
    for agent_id, _ in agents:
        for size in SIZES:
            if path_of(agent_id, size).exists():
                path_of(agent_id, size).unlink()
                removed += 1
    print(f"Removed {removed} files.")


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__)
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--station", metavar="NAME", help="agents in this station, by its full name")
    which.add_argument("--system", metavar="NAME", help="agents in this solar system")
    which.add_argument("--all", action="store_true", help="every agent")
    parser.add_argument("--remove", action="store_true", help="delete the portraits instead")
    parser.add_argument("--delay", type=float, default=0.25, help="seconds between downloads (0.25)")
    options = parser.parse_args(arguments)
    agents = find_agents(options.station, options.system)
    if not agents:
        print("No agents found there. Check the spelling.")
        return 1
    if options.remove:
        remove(agents)
        return 0
    try:
        return 0 if download(agents, options.delay) else 1
    except Unavailable as error:
        print(f"Could not reach {SOURCE}: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
