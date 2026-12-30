# Bot pilots

Pilots that log in to the server the way the game client does. They show up in local chat, undock, fly between the stations of one system and dock again.

## Start them

Run these from the repository root, next to `docker-compose.yml`.

```sh
docker compose up -d --build --no-deps bot-pilots
docker compose logs -f bot-pilots
```

The first start creates an account and a character for each pilot. A plain `docker compose up` does not start them.

Stop them with `docker compose stop bot-pilots`. They log out, and carry on from the same place next time.

## Settings

Put these in `.env` and run the first command again.

| Setting | Default | What it does |
|---|---|---|
| `BOT_PILOTS` | `5` | How many pilots, up to 20 |
| `BOT_SYSTEM` | empty | The system they live in, such as `Nonni`. It needs at least two stations. When empty, they pick the system you last played in, or the nearest one with two stations, each time they start |
| `BOT_DOCKED_MIN`, `BOT_DOCKED_MAX` | `60`, `300` | How many seconds they stay docked between flights |

When the system changes, the pilots are moved there, ship and all, before they log in.

## Things to know

- Their accounts are `bot_pilot_01`, `bot_pilot_02` and so on, with the role of an ordinary player and a random password. The names of the characters are in `roster.py`.
- They fly the free rookie ship of their race and have no portrait.
- They only fly between stations, so they do not mine, trade, chat, fight or use stargates.
- When the server restarts, they log in again by themselves, within a few minutes.
- A pilot that gets stuck logs out and in again. The log says why.

## Tests

```sh
pip install -r requirements.txt
python -m unittest -v
```

`test_pilots.py` explains how to run the test that flies on a real server.
