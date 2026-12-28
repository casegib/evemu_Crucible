# Character editor

A web page for changing EVEmu characters: skills, ISK and AURUM, security status, corporation, bounty, title and attributes. It also lists what they own and adds new items.

## Start it

Run these from the repository root, next to `docker-compose.yml`.

1. Choose a password for the page and put it in `.env`:

   ```sh
   echo 'EDITOR_PASSWORD=choose-something' >> .env
   ```

2. Start the editor:

   ```sh
   docker compose up -d --build character-editor
   ```

3. Open `http://<server address>:8081`. The user name can be anything.

Stop it with `docker compose stop character-editor`. A plain `docker compose up` does not start it. Set `EDITOR_PORT` in `.env` to use another port.

The page uses plain HTTP, so keep it on your own network.

## Things to know

- **Log the character out before saving.** The game keeps its own copy while they are logged in and would overwrite the edit, so the editor refuses. The server itself can keep running, and the change is there at the next login.
- **Undo last save** sets the values from that save back to what they were before it. If the character has played since, anything they gained in those values, such as ISK, is lost. The editor remembers the last 50 saves of each character.
- **Adding items** puts them in a station hangar or in the current ship's cargo hold, as new stacks. Ships arrive packaged and blueprints are unresearched originals. Items the character already has cannot be changed here, because the server keeps those in memory and would write the old values back.
- **Undoing added items** removes the ones that have not been moved, used or sold. If the character has logged in since, stop the game server first (`docker compose stop server`).
- **Changing a skill that is being trained** empties that character's training queue.
- **Changing corporation** makes them an ordinary member without roles. A CEO has to hand over the role in the game first.
- ISK edits do not appear in the wallet journal.

## Tests

The tests edit a character and put it back. Give them a throwaway one.

```sh
pip install -r requirements.txt
EDITOR_TEST_CHARACTER=90000000 MARIADB_HOST=127.0.0.1 python -m unittest -v
```

The page uses the Barlow Semi Condensed typeface, under the SIL Open Font License (`static/barlow-LICENSE.txt`).
