"""Tests against a real database. They edit the character they are given and put it back afterwards.

    EDITOR_TEST_CHARACTER=<a throwaway character's ID> MARIADB_HOST=127.0.0.1 python -m unittest -v
"""
import json
import os
import tempfile
import unittest
from base64 import b64encode
from unittest import mock

os.environ["EDITOR_PASSWORD"] = "correct"
os.environ["EDITOR_DATA"] = tempfile.mkdtemp()

import app as editor
import inventory
import store

CHARACTER = int(os.environ.get("EDITOR_TEST_CHARACTER", "0"))
GUNNERY, SMALL_HYBRID = 3300, 3301
JITA = 60003760
BASIC = {"Authorization": "Basic " + b64encode(b"casey:correct").decode()}
HEADERS = {**BASIC, "X-Character-Editor": "1"}


class SkillPoints(unittest.TestCase):
    def test_matches_the_server(self):
        self.assertEqual([store.points_for_level(n, 1) for n in range(6)], [0, 250, 1415, 8000, 45255, 256000])
        self.assertEqual(store.points_for_level(4, 8), 362039)
        self.assertEqual(store.points_for_level(5, 16), 4096000)


@unittest.skipUnless(CHARACTER, "set EDITOR_TEST_CHARACTER to run these")
class Editing(unittest.TestCase):
    url = f"/api/characters/{CHARACTER}"

    def setUp(self):
        self.client = editor.app.test_client()
        patch = mock.patch.object(store, "game_server_running", return_value=True)
        patch.start()
        self.addCleanup(patch.stop)
        self.original = self.load()

    def load(self):
        return self.client.get(self.url, headers=BASIC).get_json()

    def save(self, changes, revision=None, headers=HEADERS):
        return self.client.post(self.url, headers=headers, json={"revision": revision or self.load()["revision"], "changes": changes, "summary": "test"})

    def undo(self):
        response = self.client.post(self.url + "/undo", headers=HEADERS, json={"revision": self.load()["revision"]})
        self.assertEqual(response.status_code, 200, response.get_json())

    def sql(self, statement, *args):
        with store.database() as cursor:
            cursor.execute(statement, args)
            return cursor.fetchall()

    def test_everything_saves_and_undo_restores_it(self):
        with store.database() as cursor:
            other = cursor.execute("SELECT corporationID FROM crpCorporation WHERE corporationID<>%s LIMIT 1", (self.original["corporation"],)) and cursor.fetchone()["corporationID"]
        first = int(next(iter(self.original["skills"])))
        response = self.save({
            "skills": {str(first): None, str(SMALL_HYBRID): 5, "3338": 4}, "isk": 12.34, "security": -9.9, "bounty": 5, "aurum": 1,
            "title": "It's \"quoted\" \\ é", "attributes": {"memory": 33}, "corporation": other})
        saved = response.get_json()
        self.assertEqual(response.status_code, 200, saved)
        self.assertNotIn(str(first), {k for k in saved["skills"] if int(k) != SMALL_HYBRID})
        self.assertEqual(saved["skills"]["3338"], {"level": 4, "sp": 362039})
        self.assertEqual((saved["isk"], saved["security"], saved["title"], saved["attributes"]["memory"], saved["corporation"]),
                         (12.34, -9.9, "It's \"quoted\" \\ é", 33, other))
        self.undo()
        self.assertEqual(self.load()["revision"], self.original["revision"])

    def test_undo_restores_corporation_roles(self):
        self.sql("UPDATE chrCharacters SET corpRole=1 WHERE characterID=%s", CHARACTER)
        self.addCleanup(self.sql, "UPDATE chrCharacters SET corpRole=0 WHERE characterID=%s", CHARACTER)
        other = 1000002 if self.original["corporation"] != 1000002 else 1000003
        self.assertEqual(self.save({"corporation": other}).status_code, 200)
        self.assertEqual(self.sql("SELECT corpRole FROM chrCharacters WHERE characterID=%s", CHARACTER)[0]["corpRole"], 0)
        self.undo()
        self.assertEqual(self.sql("SELECT corpRole FROM chrCharacters WHERE characterID=%s", CHARACTER)[0]["corpRole"], 1)

    def test_refuses_while_in_game(self):
        self.sql("UPDATE chrCharacters SET online=1 WHERE characterID=%s", CHARACTER)
        self.addCleanup(self.sql, "UPDATE chrCharacters SET online=0 WHERE characterID=%s", CHARACTER)
        response = self.save({"isk": 1})
        self.assertEqual(response.status_code, 409)
        self.assertIn("is in the game", response.get_json()["error"])
        # After a crash the flag is still set, but nobody can be in the game.
        with mock.patch.object(store, "game_server_running", return_value=False):
            self.assertEqual(self.save({"isk": 1}).status_code, 200)
            self.undo()

    def test_refuses_a_stale_page(self):
        self.sql("UPDATE chrCharacters SET balance=balance+1 WHERE characterID=%s", CHARACTER)
        self.addCleanup(self.sql, "UPDATE chrCharacters SET balance=balance-1 WHERE characterID=%s", CHARACTER)
        response = self.save({"isk": 1}, revision=self.original["revision"])
        self.assertIn("has changed since", response.get_json()["error"])

    def test_refuses_bad_values_without_writing(self):
        for changes in ({"isk": -1}, {"isk": "5"}, {"isk": True}, {"security": 11}, {"title": "x" * 101}, {"attributes": {"memory": 0}},
                        {"attributes": {"luck": 5}}, {"corporation": 1}, {"skills": {"34": 5}}, {"skills": {str(GUNNERY): 6}}, {"online": 1}, {}, None,
                        {"isk": 5, "security": 99}):
            with self.subTest(changes):
                self.assertEqual(self.save(changes).status_code, 409)
        self.assertEqual(self.load()["revision"], self.original["revision"])

    def test_ceo_cannot_leave(self):
        with store.database() as cursor:
            state = store.character(cursor, CHARACTER)
            state["ceo"] = True
            with self.assertRaises(store.EditError):
                store.check(cursor, state, {"corporation": 1000002 if state["corporation"] != 1000002 else 1000003})

    def test_changing_a_queued_skill_empties_the_queue(self):
        skill = int(next(iter(self.original["skills"])))
        self.sql("INSERT INTO chrSkillQueue VALUES (%s,0,%s,4,1,2),(%s,1,3327,4,2,3)", CHARACTER, skill, CHARACTER)
        self.sql("UPDATE entity SET flag=61 WHERE locationID=%s AND typeID=%s AND flag=7", CHARACTER, skill)
        self.addCleanup(self.sql, "DELETE FROM chrSkillQueue WHERE characterID=%s", CHARACTER)
        self.addCleanup(self.sql, "UPDATE entity SET flag=7 WHERE locationID=%s AND flag=61", CHARACTER)
        self.assertEqual(self.save({"skills": {str(skill): 5}}).get_json()["queue"], [])
        self.assertFalse(self.sql("SELECT 1 FROM entity WHERE locationID=%s AND flag=61", CHARACTER))
        self.undo()
        self.assertEqual(self.load()["queue"], sorted([skill, 3327]))

    def test_duplicate_skills_are_merged(self):
        self.save({"skills": {str(GUNNERY): 3}})
        self.sql("INSERT INTO entity (itemName,typeID,ownerID,locationID,flag,singleton,quantity) VALUES ('Gunnery',%s,%s,%s,7,1,1)", GUNNERY, CHARACTER, CHARACTER)
        self.save({"skills": {str(GUNNERY): 4}})
        self.assertEqual(len(self.sql("SELECT 1 FROM entity WHERE locationID=%s AND typeID=%s", CHARACTER, GUNNERY)), 1)
        self.undo(); self.undo()
        self.assertEqual(self.load()["revision"], self.original["revision"])

    # --- inventory ---

    def places(self):
        return self.client.get(self.url + "/inventory", headers=BASIC).get_json()

    def everything(self):
        return self.sql("SELECT itemID, typeID, locationID, flag, quantity, singleton FROM entity WHERE ownerID=%s ORDER BY itemID", CHARACTER)

    def test_items_are_added_and_undo_takes_them_back(self):
        before, listing = self.everything(), self.places()
        wanted = [{"type": 587, "quantity": 3, "place": JITA}, {"type": 691, "quantity": 1, "place": JITA}, {"type": 12235, "quantity": 1, "place": JITA}]
        if listing["ship"]:
            wanted.append({"type": 215, "quantity": 500, "place": "ship"})
        response = self.save({"items": wanted, "isk": 5})
        self.assertEqual(response.status_code, 200, response.get_json())
        added = self.everything()[len(before):]
        self.assertEqual([(r["typeID"], r["quantity"], r["singleton"]) for r in added], [(w["type"], w["quantity"], 0) for w in wanted])
        self.assertEqual({(r["locationID"], r["flag"]) for r in added[:3]}, {(JITA, 4)})
        if listing["ship"]:
            self.assertEqual((added[3]["locationID"], added[3]["flag"]), (listing["ship"]["id"], 5))
        self.assertEqual(self.sql("SELECT copy+0 AS copy, mLevel, pLevel, runs FROM invBlueprints WHERE itemID=%s", added[1]["itemID"]),
                         [{"copy": 0, "mLevel": 0, "pLevel": 0, "runs": -1}])
        # The shield of a new control tower starts full, as it does when the server makes one.
        self.assertEqual(self.sql("SELECT valueInt FROM entity_attributes WHERE itemID=%s AND attributeID=264", added[2]["itemID"]), [{"valueInt": 40000000}])
        jita = next(p for p in self.places()["places"] if p["id"] == JITA)
        self.assertIn(("Rifter", 3), [(i["name"], i["quantity"]) for i in jita["items"]])
        self.undo()
        self.assertEqual(self.everything(), before)
        self.assertEqual(self.places(), listing)
        self.assertFalse(self.sql("SELECT 1 FROM entity_attributes WHERE itemID=%s", added[2]["itemID"]))
        self.assertFalse(self.sql("SELECT 1 FROM invBlueprints WHERE itemID=%s", added[1]["itemID"]))
        self.assertEqual(self.load()["revision"], self.original["revision"])

    def test_undo_waits_for_the_server_once_they_have_logged_in(self):
        before = self.everything()
        self.save({"items": [{"type": 34, "quantity": 10, "place": JITA}]})
        self.sql("UPDATE chrCharacters SET logonDateTime=logonDateTime+1 WHERE characterID=%s", CHARACTER)
        self.addCleanup(self.sql, "UPDATE chrCharacters SET logonDateTime=logonDateTime-1 WHERE characterID=%s", CHARACTER)
        response = self.client.post(self.url + "/undo", headers=HEADERS, json={"revision": self.load()["revision"]})
        self.assertIn("Stop the game server", response.get_json()["error"])
        with mock.patch.object(inventory, "game_server_running", return_value=False):
            self.undo()
        self.assertEqual(self.everything(), before)

    def test_undo_leaves_items_that_have_been_used(self):
        before = len(self.everything())
        self.save({"items": [{"type": 34, "quantity": 10, "place": JITA}, {"type": 35, "quantity": 10, "place": JITA}]})
        used = self.everything()[before]["itemID"]
        self.sql("UPDATE entity SET quantity=4 WHERE itemID=%s", used)
        self.addCleanup(self.sql, "DELETE FROM entity WHERE itemID=%s", used)
        state = self.client.post(self.url + "/undo", headers=HEADERS, json={"revision": self.load()["revision"]}).get_json()
        self.assertIn("used or sold since: Tritanium.", state["warning"])
        self.assertEqual([r["itemID"] for r in self.everything()[before:]], [used])

    def test_refuses_bad_items_without_writing(self):
        before = self.everything()
        good = {"type": 34, "quantity": 1, "place": JITA}
        for items in ([], None, "x", [None], [{**good, "quantity": 0}], [{**good, "quantity": 2**31}], [{**good, "quantity": 1.5}], [{**good, "quantity": True}],
                      [{**good, "type": 670}], [{**good, "type": 1}], [{**good, "type": "34"}], [{**good, "place": 5}], [{**good, "place": "hold"}],
                      [good, {**good, "type": 999999}], [good] * 501):
            with self.subTest(items):
                self.assertEqual(self.save({"items": items}).status_code, 409)
        self.assertEqual(self.save({"items": [good], "isk": -1}).status_code, 409)
        self.assertEqual(self.everything(), before)
        self.assertEqual(self.load()["revision"], self.original["revision"])

    def test_a_capsule_has_no_cargo_hold(self):
        with mock.patch.object(inventory, "current_ship", return_value=None):
            self.assertIn("not flying a ship", self.save({"items": [{"type": 34, "quantity": 1, "place": "ship"}]}).get_json()["error"])

    def test_password_and_header_are_needed(self):
        self.assertEqual(self.client.get("/").status_code, 401)
        wrong = {"Authorization": "Basic " + b64encode(b"casey:wrong").decode()}
        with mock.patch.object(editor.time, "sleep"):
            self.assertEqual(self.client.get("/api/characters", headers=wrong).status_code, 401)
        self.assertEqual(self.save({"isk": 1}, headers=BASIC).status_code, 403)


if __name__ == "__main__":
    unittest.main()
