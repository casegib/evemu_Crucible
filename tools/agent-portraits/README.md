# Agent portraits

Downloads the portraits of NPC agents from CCP's image service into the server's image cache. Without them the client shows a blank silhouette for every agent.

The server reads the files as they are asked for, so it does not have to be restarted or rebuilt.

## Use it

Run these from the repository root, next to `docker-compose.yml`. `--no-deps` keeps Compose from touching the server.

Try one station first:

```sh
docker compose run --rm --build --no-deps agent-portraits --station "Nonni III - Poksu Mineral Group Refinery"
```

Then one system, or every agent in the background. There are about 11,000, which takes an hour or more:

```sh
docker compose run --rm --no-deps agent-portraits --system Nonni
docker compose run -d --no-deps --name agent-portraits agent-portraits --all
docker logs -f agent-portraits
```

Agents that already have a portrait are skipped, so a run that was stopped goes on where it left off when you start it again. Remove the old container first, with `docker rm agent-portraits`.

To undo it, add `--remove`, such as `--all --remove`.

## Things to know

- The client does not ask again for an hour after a picture was missing. Restart the client to see new portraits right away.
- Each agent gets two files in `image_cache/Character`: `<agentID>_512.jpg` and `<agentID>_50.jpg`. The server uses the first for every size but 50, the size of the agent list in a station.
- Both are saved again as baseline JPEG, at the exact size. Earlier versions of this feature were removed after client crashes when entering a station. The cause was never found, and portraits of this kind worked in the end.
- The pictures belong to CCP. Keep them on your own server and out of the repository.

## Tests

```sh
pip install -r requirements.txt
python -m unittest -v
```
