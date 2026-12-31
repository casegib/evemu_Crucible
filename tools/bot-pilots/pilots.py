"""Pilots that log in like players and fly between the stations of one system. See README.md."""
import asyncio
import logging
import os
import random
import signal

import pymysql

import roster
from client import CallFailed, Disconnected, GameClient, LoginRefused
from wire import Object, ObjectEx, Text, Token

SERVER = os.environ.get("BOT_SERVER", "server"), int(os.environ.get("BOT_SERVER_PORT", "26000"))
COUNT = int(os.environ.get("BOT_PILOTS") or 5)
SYSTEM = os.environ.get("BOT_SYSTEM", "").strip()
DOCKED = tuple(int(os.environ.get(f"BOT_DOCKED_{end}") or default) for end, default in (("MIN", 60), ("MAX", 300)))

SESSION_CHANGE = 12     # the server refuses to dock, undock or jump for 10 seconds after each of them
LONGEST_WARP = 90
LONGEST_FLIGHT = 900    # from asking to warp until docked
WARP_NOT_NEEDED = "too close for your Warp Drive", "already warping"
LONGEST_WAIT = 120      # between attempts to reach the server

log = logging.getLogger("pilots")


class Stuck(Exception):
    """The pilot is not getting where it should. Logging in again sorts it out."""


async def in_database(function, *args):
    return await asyncio.to_thread(function, *args)


# --- making a character ----------------------------------------------------------

def look():
    """The smallest face and portrait the server accepts."""
    pose = {name: 0.5 for name in (
        "BrowLeftCurl BrowLeftUpDown BrowLeftTighten BrowRightCurl BrowRightUpDown BrowRightTighten SquintLeft SmileLeft"
        " FrownLeft SquintRight SmileRight FrownRight JawUp JawSideways HeadTilt EyeClose EyesLookHorizontal"
        " EyesLookVertical OrientChar PortraitPoseNumber PuckerLips").split()}
    pose["HeadLookTarget"] = (0.1, 0.2, 0.3)
    doll = {"colors": [], "modifiers": [], "sculpts": [],
            "appearance": ObjectEx(True, ((Token("paperDoll.appearance"), 0.5), {}), [], {})}
    portrait = {"backgroundID": 1, "lightColorID": 1, "lightID": 1, "cameraFieldOfView": 0.3, "lightIntensity": 0.3,
                "cameraPoi": (0.1, 0.2, 0.3), "cameraPosition": (0.1, 0.2, 0.3), "poseData": pose}
    return Object("util.KeyVal", doll), Object("util.KeyVal", portrait)


async def create_character(client, profile):
    doll, portrait = look()
    character = await client.call("charUnboundMgr", "CreateCharacterWithDoll", Text(profile.name), profile.bloodline,
                                  profile.gender, profile.ancestry, doll, portrait, profile.school)
    if not character:
        raise CallFailed(f"the server did not create {profile.name}")
    return character


async def settle(pilot, home):
    """Make sure the pilot has a character and that it is in the home system. Returns the character."""
    log = logging.getLogger(pilot.profile.name)
    character = pilot.character
    if character is None:
        client = GameClient(pilot.profile.name)
        try:
            await client.connect(*SERVER, pilot.account, pilot.password)
            character = await create_character(client, pilot.profile)
            # The server keeps a new character loaded until its first logout, and would not notice the move below.
            await client.call("charUnboundMgr", "SelectCharacterID", character, False, None)
            await asyncio.sleep(SESSION_CHANGE)
        finally:
            await client.close()
        log.info("created")
    for _ in range(30):
        where = await in_database(roster.whereabouts, character)
        if not where["online"]:
            break
        await asyncio.sleep(1)
    else:
        raise Stuck("the server still has the character logged in")
    if where["system"] != home.id:
        station = random.choice(list(home.stations))
        await in_database(roster.move, character, home, station)
        log.info("moved to %s", home.stations[station])
    return character


# --- flying ------------------------------------------------------------------------

class Flight:
    """One login: from selecting the character until the connection ends."""

    def __init__(self, client, character, home):
        self.client, self.character, self.home = client, character, home
        self.log = client.log
        self.controls = self.ship = None

    async def run(self):
        self.ship = (await in_database(roster.whereabouts, self.character))["ship"]
        await self.client.call("charUnboundMgr", "SelectCharacterID", self.character, False, None)
        # Local shows whoever has joined its channel, so this is what puts the pilot on everyone's list.
        await self.client.call("LSC", "JoinChannels", [(("solarsystemid2", self.home.id),)], roster.PLAYER_ROLE)
        station = self.client.session.get("stationid")
        if station:
            self.log.info("logged in at %s", self.name(station))
        else:
            self.log.info("logged in, in space")
            await self.take_controls()
            await asyncio.sleep(SESSION_CHANGE)
            station = await self.fly_to(random.choice(list(self.home.stations)))
        while True:
            await asyncio.sleep(max(SESSION_CHANGE, random.uniform(*DOCKED)))
            await self.undock(station)
            await asyncio.sleep(random.uniform(SESSION_CHANGE, 2 * SESSION_CHANGE))
            station = await self.fly_to(random.choice([s for s in self.home.stations if s != station]))

    def name(self, station):
        return self.home.stations.get(station, f"station {station}")

    async def undock(self, station):
        dock = await self.client.bind("ship", (station, 15))
        await dock.call("Undock", self.ship, False, onlineModules={})
        dock.release()
        if not await self.client.wait_for_session("solarsystemid", 30):
            raise Stuck(f"could not undock from {self.name(station)}")
        self.log.info("undocked from %s", self.name(station))
        await self.take_controls()

    async def take_controls(self):
        self.controls = await self.client.bind("beyonce", self.home.id)
        await self.client.call("beyonce", "GetFormations")

    async def order(self, method, *args, **named):
        """Give the ship an order. Returns what the server had to say about it, which is nothing when it obeys."""
        self.client.said = ""
        await self.controls.call(method, *args, **named)
        return self.client.said

    async def fly_to(self, station):
        """Warp to a station and dock. The server holds on to a request to dock until the warp is over."""
        self.log.info("flying to %s", self.name(station))
        clock = asyncio.get_running_loop()
        deadline = clock.time() + LONGEST_FLIGHT
        said = ""
        while clock.time() < deadline:
            # Asking again is part of flying: a ship that runs out of capacitor leaves warp halfway.
            said = await self.order("CmdWarpToStuff", "item", station, minRange=0)
            if not said or any(fine in said for fine in WARP_NOT_NEEDED):
                said = await self.order("CmdDock", station, self.ship)
            if said:        # still arriving after a login, or too little capacitor to warp
                await asyncio.sleep(5)
                continue
            docked = await self.client.wait_for_session("stationid", LONGEST_WARP)
            if docked:
                self.controls.release()
                self.log.info("docked at %s", self.name(docked))
                return docked
        raise Stuck(f"could not dock at {self.name(station)}. {said}")


# --- staying online ------------------------------------------------------------------

async def live(pilot, home, delay):
    """Keep one pilot online, through server restarts and mishaps."""
    log = logging.getLogger(pilot.profile.name)
    await asyncio.sleep(delay)
    wait = 0
    while True:
        started = asyncio.get_running_loop().time()
        client = GameClient(pilot.profile.name)
        try:
            character = await settle(pilot, home)
            pilot = pilot._replace(character=character)
            await client.connect(*SERVER, pilot.account, pilot.password)
            await Flight(client, character, home).run()
        except (Disconnected, LoginRefused, CallFailed, Stuck, OSError, asyncio.TimeoutError, pymysql.MySQLError) as error:
            log.warning("%s: %s", type(error).__name__, error)
        finally:
            await client.close()
        if asyncio.get_running_loop().time() - started > 600:
            wait = 0
        wait = min(max(15, wait * 2), LONGEST_WAIT)
        await asyncio.sleep(wait * random.uniform(0.8, 1.2))


async def prepare():
    """Wait for the database, which the game server may still be setting up, and choose who flies where."""
    while True:
        try:
            return await in_database(roster.pilots, COUNT), await in_database(roster.home_system, SYSTEM)
        except pymysql.MySQLError as error:
            log.warning("the database is not ready: %s", error)
            await asyncio.sleep(15)


async def main():
    if not 0 <= DOCKED[0] <= DOCKED[1]:
        raise SystemExit("BOT_DOCKED_MIN has to be at most BOT_DOCKED_MAX.")
    stop = asyncio.Event()
    for name in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(name, stop.set)
    stopping = asyncio.create_task(stop.wait())
    preparing = asyncio.create_task(prepare())
    await asyncio.wait((stopping, preparing), return_when=asyncio.FIRST_COMPLETED)
    if stop.is_set():
        preparing.cancel()
        return
    crew, home = preparing.result()
    log.info("%d pilots for %s, which has %d stations", len(crew), home.name, len(home.stations))
    # Arriving one at a time looks natural and spares the server.
    lives = [asyncio.create_task(live(pilot, home, 5 * number)) for number, pilot in enumerate(crew)]
    done, _ = await asyncio.wait((stopping, *lives), return_when=asyncio.FIRST_COMPLETED)
    log.info("logging everyone out")
    for task in lives:
        task.cancel()
    await asyncio.gather(*lives, return_exceptions=True)
    for task in done - {stopping}:
        task.result()       # a pilot only ends by itself because of a programming error


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    asyncio.run(main())
