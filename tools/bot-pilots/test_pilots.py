"""Tests for the pilots.

    python -m unittest -v

With BOT_TEST=1 they also fly on a running server, which takes about two minutes. That creates bot accounts and moves
them, so use a throwaway database:

    BOT_TEST=1 BOT_SERVER=127.0.0.1 MARIADB_HOST=127.0.0.1 python -m unittest -v
"""
import asyncio
import os
import re
import unittest
from pathlib import Path
from unittest import mock

import client
import pilots
import roster
import wire

TABLE = Path(__file__).parents[2] / "src/eve-common/marshal/EVEMarshalStringTable.cpp"
SYSTEM = "Sarekuwa"     # two stations, so everyone keeps passing the same places


class Wire(unittest.TestCase):
    def test_values_survive(self):
        for value in (None, True, False, 0, 1, -1, 127, -128, 300, -30000, 70000, -(2 ** 31), 2 ** 31, 2 ** 62, -(2 ** 40),
                      0.0, 1.5, "", "a", "stationid", "x" * 300, wire.Text(""), wire.Text("Ри́фтер"), b"\0\xff", (), (1,),
                      (1, 2), (1, 2, 3), [], [1], [1, 2], {"a": (1, [None]), 5: "b"}, wire.Token("util.Row"),
                      wire.Object("util.KeyVal", {"a": 1}), wire.ObjectEx(True, ((1,), {}), [2], {"k": 3}),
                      wire.SubStruct((1, "N=1:2"))):
            with self.subTest(value=value):
                self.assertEqual(wire.loads(wire.dumps(value)), value)

    def test_values_inside_values(self):
        self.assertEqual(wire.loads(wire.dumps(wire.SubStream(value=(1, "two")))).load(), (1, "two"))

    def test_damaged_packets_are_reported(self):
        for data in (b"", b"~\0\0\0\0", b"~\0\0\0\0\x13\x05ab", b"~\0\0\0\0\x3f", b"~\x01\0\0\0\x01", b"nonsense"):
            with self.subTest(data=data), self.assertRaises(wire.WireError):
                wire.loads(data)

    @unittest.skipUnless(TABLE.exists(), "needs the server's source")
    def test_string_table_matches_the_server(self):
        source = TABLE.read_text().split("s_mStringTable[] =")[1].split("};")[0]
        self.assertEqual(wire.STRINGS, re.findall(r'^    "(.*?)",', source, re.M))


class Profiles(unittest.TestCase):
    def test_names_are_ones_the_server_accepts(self):
        names = [profile.name for profile in roster.PROFILES]
        self.assertEqual(len(set(names)), len(names))
        for name in names:
            self.assertRegex(name, r"^[A-Z][a-z]+ [A-Z][a-z]+$")
            self.assertLessEqual(len(name), 24)


class Observer(client.GameClient):
    """Notes which characters' ships are shown to it."""

    def __init__(self, name):
        super().__init__(name)
        self.shown = ""

    async def _handle(self, packet):
        if packet[0] == client.NOTIFICATION and packet[2].args[1].startswith("DoDestinyUpdate"):
            self.shown += everything(packet[4])
        await super()._handle(packet)


def everything(value):
    if isinstance(value, wire.SubStream):
        return everything(value.load())
    if isinstance(value, dict):
        return everything(list(value.items()))
    if isinstance(value, (tuple, list)):
        return " ".join(map(everything, value))
    return str(value)


@unittest.skipUnless(os.environ.get("BOT_TEST"), "set BOT_TEST=1 to fly on a running server")
class Flying(unittest.IsolatedAsyncioTestCase):
    async def test_a_refused_login_says_why(self):
        account = roster.pilots(3)[2].account
        visitor = client.GameClient("visitor")
        with self.assertRaisesRegex(client.LoginRefused, "Password"):
            await visitor.connect(*pilots.SERVER, account, "wrong")
        await visitor.close()

    async def test_a_player_sees_pilots_come_and_go(self):
        with roster.database() as cursor:
            roster.pilots(3)
            crew = [roster.pilot(number, cursor) for number in (1, 2, 3)]
            for one in crew:
                self.assertEqual(roster.rows(cursor, "SELECT role FROM account WHERE accountName=%s", one.account)[0]["role"], roster.PLAYER_ROLE)
        home = roster.home_system(SYSTEM)
        flown = {one.profile.name: [] for one in crew[:2]}
        fly_to = pilots.Flight.fly_to

        async def noted(flight, station):
            docked = await fly_to(flight, station)
            flown[flight.log.name].append(docked)
            return docked

        with mock.patch.object(pilots, "DOCKED", (12, 15)), mock.patch.object(pilots.Flight, "fly_to", noted):
            lives = []
            watcher = Observer("observer")
            try:
                character = await pilots.settle(crew[2], home)
                await watcher.connect(*pilots.SERVER, crew[2].account, crew[2].password)
                flight = pilots.Flight(watcher, character, home)
                flight.ship = roster.whereabouts(character)["ship"]
                await watcher.call("charUnboundMgr", "SelectCharacterID", character, False, None)
                await asyncio.sleep(pilots.SESSION_CHANGE)
                if not watcher.session.get("stationid"):        # an earlier run left it in space
                    await flight.take_controls()
                    await fly_to(flight, next(iter(home.stations)))
                    await asyncio.sleep(pilots.SESSION_CHANGE)
                await flight.undock(watcher.session["stationid"])
                lives += [asyncio.create_task(pilots.live(one, home, 0)) for one in crew[:2]]
                async with asyncio.timeout(240):
                    while min(map(len, flown.values())) < 2:
                        self.assertFalse(any(life.done() for life in lives), "a pilot gave up")
                        await asyncio.sleep(1)
                joined = await watcher.call("LSC", "JoinChannels", [(("solarsystemid2", home.id),)], roster.PLAYER_ROLE)
                local = everything(joined)
            finally:
                for life in lives:
                    life.cancel()
                await asyncio.gather(*lives, return_exceptions=True)
                await watcher.close()
        for one in crew[:2]:
            with self.subTest(pilot=one.profile.name):
                stations = flown[one.profile.name]
                self.assertTrue(set(stations) <= set(home.stations))
                self.assertNotEqual(stations[-1], stations[-2])
                with roster.database() as cursor:
                    who = str(roster.pilot(one.number, cursor).character)
                self.assertIn(who, local)
                self.assertIn(who, watcher.shown)


if __name__ == "__main__":
    unittest.main()
