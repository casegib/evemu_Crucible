"""One connection to the game server, making the same calls as the game client."""
import asyncio
import logging
import struct

from wire import Object, ObjectEx, SubStream, SubStruct, Text, WireError, dumps, loads

BIRTHDAY, MACHO_VERSION, VERSION, BUILD = 170472, 320, 7.31, 360229
CODENAME, REGION = "EVE-EVE-TRANQUILITY", "ccp"
CALL_REQUEST, CALL_RESPONSE, NOTIFICATION, ERROR_RESPONSE, SESSION_CHANGE = 6, 7, 12, 15, 16
NODE, CLIENT = 1, 2
NODE_ID = 888444
KEEP_ALIVE = 60         # the server drops a connection that has been silent for ten minutes
CALL_TIMEOUT = 120      # booting a solar system can take the server a while


class LoginRefused(Exception):
    pass


class CallFailed(Exception):
    pass


class Disconnected(Exception):
    pass


class BoundObject:
    """An object the server keeps for this client, such as the ship controls."""

    def __init__(self, client, identity):
        self.client, self.identity = client, identity

    async def call(self, method, *args, **named):
        return await self.client.call(None, method, *args, _object=self.identity[0], **named)

    def release(self):
        """Let the server forget it. The game client does this too, and without it they pile up until logout."""
        body = SubStream(value=([self.identity], "ClientHasReleasedTheseObjects", (), {}))
        self.client.send(NOTIFICATION, "macho.Notification", 0, None, ((1, body),))


class GameClient:
    def __init__(self, name):
        self.log = logging.getLogger(name)
        self.session = {}
        self.user_id = None
        self._calls = {}
        self._last_call = 0
        self._changed = asyncio.Condition()
        self._reader = self._writer = None
        self._tasks = []
        self.said = ""          # the server's last message to the player
        self.closed = None      # why the connection ended

    # --- connecting ----------------------------------------------------------

    async def connect(self, host, port, account, password):
        self._reader, self._writer = await asyncio.wait_for(asyncio.open_connection(host, port), 15)
        try:
            await asyncio.wait_for(self._log_in(account, password), 60)
        except (WireError, OSError, asyncio.IncompleteReadError, asyncio.TimeoutError) as error:
            raise Disconnected(f"the login did not finish: {error!r}") from error
        self._tasks = [asyncio.create_task(self._receive()), asyncio.create_task(self._keep_alive())]

    async def _log_in(self, account, password):
        await self._read()                                                                  # the server's version
        self._write((BIRTHDAY, MACHO_VERSION, 0, VERSION, BUILD, f"{CODENAME}@{REGION}"))
        self._write((None, "VK", ""))
        self._write(("placebo", {}))
        await self._read()                                                                  # OK CC
        self._write(("", {
            "macho_version": MACHO_VERSION, "boot_version": VERSION, "boot_build": BUILD, "boot_codename": CODENAME,
            "boot_region": REGION, "user_name": Text(account), "user_password": Text(password), "user_password_hash": "",
            "user_languageid": Text("EN"), "user_affiliateid": 0}))
        await self._read()                                                                  # password version
        handshake = await self._read()
        if isinstance(handshake, ObjectEx):
            raise LoginRefused(describe(handshake) or "no reason given")
        self._write(("55087", "", None))
        self.user_id = (await self._read())["session_init"]["userid"]

    async def close(self):
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        if self._writer is not None:
            self._writer.close()
            try:
                await asyncio.wait_for(self._writer.wait_closed(), 5)
            except (OSError, asyncio.TimeoutError):
                pass

    def _write(self, value):
        data = dumps(value)
        self._writer.write(struct.pack("<I", len(data)) + data)

    async def _read(self):
        size, = struct.unpack("<I", await self._reader.readexactly(4))
        return loads(await self._reader.readexactly(size))

    # --- packets -------------------------------------------------------------

    def send(self, kind, name, call_id, service, payload):
        source = Object("macho.MachoAddress", (CLIENT, 0, call_id or None, None))
        target = Object("macho.MachoAddress", (NODE, NODE_ID, service, None))
        self._write(Object(name, (kind, source, target, self.user_id, payload, None, None)))

    async def call(self, service, method, *args, _object=None, **named):
        if self.closed:
            raise Disconnected(self.closed)
        self._last_call += 1
        call_id = self._last_call
        body = SubStream(value=(_object or 1, method, args, {"machoVersion": 1, **named}))
        answer = self._calls[call_id] = asyncio.get_running_loop().create_future()
        try:
            self.send(CALL_REQUEST, "macho.CallReq", call_id, service, ((0 if _object is None else 1, body), None))
            return await asyncio.wait_for(answer, CALL_TIMEOUT)
        except asyncio.TimeoutError:
            raise Disconnected(f"no answer to {method} in {CALL_TIMEOUT} seconds") from None
        finally:
            self._calls.pop(call_id, None)

    async def bind(self, service, parameters):
        bound = await self.call(service, "MachoBindObject", parameters, None)
        if not isinstance(bound, tuple) or not isinstance(bound[0], SubStruct):
            raise CallFailed(f"{service} could not be bound")
        return BoundObject(self, bound[0].value.load())

    async def _keep_alive(self):
        while True:
            await asyncio.sleep(KEEP_ALIVE)
            await self.call("machoNet", "GetTime")

    async def _receive(self):
        try:
            while True:
                packet = await self._read()
                if isinstance(packet, Object) and isinstance(packet.args, tuple) and len(packet.args) == 7:
                    await self._handle(packet.args)
        except (OSError, asyncio.IncompleteReadError):
            self.closed = "the server closed the connection"
        except Exception as error:
            self.log.exception("could not read what the server sent")
            self.closed = f"unreadable packet: {error}"
        finally:
            self.closed = self.closed or "logged out"
            for answer in self._calls.values():
                if not answer.done():
                    answer.set_exception(Disconnected(self.closed))
            async with self._changed:
                self._changed.notify_all()

    async def _handle(self, packet):
        kind, target, payload = packet[0], packet[2], packet[4]
        if kind in (CALL_RESPONSE, ERROR_RESPONSE):
            answer = self._calls.get(target.args[2])
            if answer is None or answer.done():
                return
            if kind == CALL_RESPONSE:
                answer.set_result(payload[0].load())
            else:
                answer.set_exception(CallFailed(describe(payload)))
        elif kind == SESSION_CHANGE:
            async with self._changed:
                self.session.update({key: change[1] for key, change in payload[1][1].items()})
                self._changed.notify_all()
        elif kind == NOTIFICATION and target.args[1] == "OnRemoteMessage":
            self.said = describe(payload)
            self.log.debug("the server says: %s", self.said)

    async def wait_for_session(self, key, timeout):
        """Wait until the session has a value for key. Returns it, or None when it takes too long."""
        async def arrive():
            async with self._changed:
                await self._changed.wait_for(lambda: self.closed or self.session.get(key))
        try:
            await asyncio.wait_for(arrive(), timeout)
        except asyncio.TimeoutError:
            return None
        if self.closed:
            raise Disconnected(self.closed)
        return self.session[key]


def describe(value):
    """The readable parts of a message or an error."""
    found = []

    def walk(part):
        if isinstance(part, SubStream):
            walk(part.load())
        elif isinstance(part, dict):
            walk(list(part.items()))
        elif isinstance(part, (tuple, list)):
            for item in part:
                walk(item)
        elif isinstance(part, str) and part:
            found.append(str(part))
        elif isinstance(part, int) and not isinstance(part, bool) and part > 1:
            found.append(str(part))
    walk(value)
    return " ".join(found)[:300]

