"""Web page for editing EVEmu characters. See README.md."""
import hmac
import json
import os
import sys
import threading
import time
from pathlib import Path

import pymysql
from flask import Flask, Response, jsonify, request, send_from_directory

import inventory
import store
from store import EditError

PASSWORD = os.environ.get("EDITOR_PASSWORD", "")
DATA = Path(os.environ.get("EDITOR_DATA", "data"))
STATIC = Path(__file__).parent / "static"

app = Flask(__name__, static_folder=None)
app.json.sort_keys = False
app.config["MAX_CONTENT_LENGTH"] = 256 * 1024
saving = threading.Lock()


# --- access ----------------------------------------------------------------

@app.before_request
def require_password():
    given = request.authorization.password if request.authorization and request.authorization.type == "basic" else None
    if given is None or not hmac.compare_digest(given.encode(), PASSWORD.encode()):
        if given is not None:
            time.sleep(1)
        return Response("Enter the editor password.", 401, {"WWW-Authenticate": 'Basic realm="EVEmu character editor"'})
    # Other websites cannot add this header, so they cannot make your browser save changes here.
    if request.method == "POST" and request.headers.get("X-Character-Editor") != "1":
        return jsonify(error="Changes can only be saved from the editor page."), 403


@app.after_request
def protect(response):
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src http: https: data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(EditError)
def edit_error(error):
    return jsonify(error=str(error)), 409


@app.errorhandler(pymysql.MySQLError)
def database_error(error):
    app.logger.error("Database error: %s", error)
    return jsonify(error=f"The database refused the request: {error.args[-1] if error.args else error}"), 503


# --- history ---------------------------------------------------------------

def history_file(character_id):
    return DATA / f"{int(character_id)}.json"


def read_history(character_id):
    try:
        return json.loads(history_file(character_id).read_text())
    except FileNotFoundError:
        return []


def write_history(character_id, entries):
    DATA.mkdir(parents=True, exist_ok=True)
    temporary = history_file(character_id).with_suffix(".tmp")
    temporary.write_text(json.dumps(entries[-50:]))
    temporary.replace(history_file(character_id))


def with_undo(state):
    entries = read_history(state["id"])
    state["undo"] = {"time": entries[-1]["time"], "summary": entries[-1]["summary"], "items": bool(entries[-1].get("added"))} if entries else None
    return state


# --- pages -----------------------------------------------------------------

@app.get("/")
def page():
    return send_from_directory(STATIC, "index.html")


@app.get("/static/<path:name>")
def static_file(name):
    return send_from_directory(STATIC, name)


@app.get("/api/catalog")
def get_catalog():
    with store.database() as cursor:
        return jsonify(store.catalog(cursor))


@app.get("/api/characters")
def get_characters():
    with store.database() as cursor:
        return jsonify(store.characters(cursor))


@app.get("/api/characters/<int:character_id>")
def get_character(character_id):
    with store.database() as cursor:
        return jsonify(with_undo(store.character(cursor, character_id)))


@app.get("/api/items")
def get_items():
    with store.database() as cursor:
        return jsonify(inventory.catalog(cursor))


@app.get("/api/characters/<int:character_id>/inventory")
def get_inventory(character_id):
    with store.database() as cursor:
        return jsonify(inventory.owned(cursor, character_id))


def ready_to_edit(cursor, character_id, revision):
    state = store.character(cursor, character_id)
    if state["online"]:
        raise EditError(f"{state['name']} is in the game. Log out, then save again. The game would overwrite these changes.")
    if state["revision"] != revision:
        raise EditError(f"{state['name']} has changed since you opened this page. Reload the character and make your changes again.")
    return state


@app.post("/api/characters/<int:character_id>")
def save_character(character_id):
    body = request.get_json()
    with saving, store.database() as cursor:
        state = ready_to_edit(cursor, character_id, body.get("revision"))
        changes = body.get("changes")
        items = changes.pop("items") if isinstance(changes, dict) and "items" in changes else None
        changes = store.check(cursor, state, changes)
        if items is not None:
            items = inventory.check(cursor, character_id, items)
        if not changes and not items:
            raise EditError("There is nothing to save.")
        # The item tables are MyISAM and cannot roll back, so record the way back before touching anything.
        entries = read_history(character_id)
        entries.append({"time": int(time.time()), "summary": str(body.get("summary", ""))[:300], "undo": store.inverse(cursor, state, changes)})
        write_history(character_id, entries)
        store.write(cursor, state, changes)
        if items:
            entries[-1]["login"], entries[-1]["added"] = inventory.last_login(cursor, character_id), []
            try:
                inventory.add(cursor, character_id, items, entries[-1]["added"])
            finally:
                write_history(character_id, entries)
        return finish(cursor, character_id)


@app.post("/api/characters/<int:character_id>/undo")
def undo(character_id):
    with saving, store.database() as cursor:
        state = ready_to_edit(cursor, character_id, request.get_json().get("revision"))
        entries = read_history(character_id)
        if not entries:
            raise EditError("There is nothing to undo.")
        added, kept = entries[-1].get("added", []), []
        if added:
            inventory.check_removable(cursor, state["name"], character_id, entries[-1]["login"])
        store.write(cursor, state, entries[-1]["undo"])
        if added:
            kept = inventory.remove(cursor, character_id, added)
        write_history(character_id, entries[:-1])
        note = f"Undone, except for items that have been moved, used or sold since: {', '.join(kept)}." if kept else None
        return finish(cursor, character_id, note)


def finish(cursor, character_id, warning=None):
    cursor.connection.commit()
    state = with_undo(store.character(cursor, character_id))
    if warning:
        state["warning"] = warning
    if state["online"]:
        state["warning"] = f"{state['name']} logged in while this was being saved, so some of it may be lost. Log out and check."
    return jsonify(state)


if __name__ == "__main__":
    if not PASSWORD:
        sys.exit("Set EDITOR_PASSWORD in the .env file next to docker-compose.yml, then start the editor again.")
    from waitress import serve
    print("Character editor is listening on port 8080.")
    serve(app, host="0.0.0.0", port=int(os.environ.get("EDITOR_PORT", "8080")), threads=4)
