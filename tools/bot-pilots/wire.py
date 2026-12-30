"""The game's network format ("marshal"), as far as a scripted pilot needs it.

Follows src/eve-common/marshal. Values map to plain Python ones. str is written as a byte string, which is what most
server calls expect, and Text(...) as a Unicode string. Integers outside 32 bits are written as longs.
"""
import struct
import zlib
from collections import namedtuple

HEADER = 0x7E
TERMINATOR = 0x2D

Token = namedtuple("Token", "name")
Object = namedtuple("Object", "type args")
ObjectEx = namedtuple("ObjectEx", "second header items values")
SubStruct = namedtuple("SubStruct", "value")
PackedRow = namedtuple("PackedRow", "columns packed extra")     # the packed numbers are left undecoded


class Text(str):
    """A string to send as Unicode."""


class SubStream:
    """A value marshaled inside another one. Decoded only when asked for, since pilots ignore most of what they get."""

    def __init__(self, data=None, value=None):
        self.data = dumps(value) if data is None else data

    def load(self):
        return loads(self.data)


class WireError(Exception):
    pass


STRINGS = (
    "*corpid *locationid age Asteroid authentication ballID beyonce bloodlineID capacity categoryID character characterID "
    "characterName characterType charID chatx clientID config contraband corporationDateTime corporationID createDateTime "
    "customInfo description divisionID DoDestinyUpdate dogmaIM EVE~System flag foo.SlimItem gangID Gemini gender graphicID "
    "groupID header idName invbroker itemID items jumps line lines locationID locationName macho.CallReq macho.CallRsp "
    "macho.MachoAddress macho.Notification macho.SessionChangeNotification modules name objectCaching "
    "objectCaching.CachedObject OnChatJoin OnChatLeave OnChatSpeak OnGodmaShipEffect OnItemChange OnModuleAttributeChange "
    "OnMultiEvent orbitID ownerID ownerName quantity raceID RowClass securityStatus Sentry~Gun sessionchange singleton "
    "skillEffect squadronID typeID used userID util.CachedObject util.IndexRowset util.Moniker util.Row util.Rowset "
    "*multicastID AddBalls AttackHit3 AttackHit3R AttackHit4R DoDestinyUpdates GetLocationsEx InvalidateCachedObjects "
    "JoinChannel LSC LaunchMissile LeaveChannel OID+ OID- OnAggressionChange OnCharGangChange OnCharNoLongerInStation "
    "OnCharNowInStation OnDamageMessage OnDamageStateChange OnEffectHit OnGangDamageStateChange OnLSC OnSpecialFX OnTarget "
    "RemoveBalls SendMessage SetMaxSpeed SetSpeedFraction TerminalExplosion address alert allianceID allianceid bid "
    "bookmark bounty channel charid constellationid corpID corpid corprole damage duration effects.Laser gangid gangrole "
    "hqID issued jit languageID locationid machoVersion marketProxy minVolume orderID price range regionID regionid role "
    "rolesAtAll rolesAtBase rolesAtHQ rolesAtOther shipid sn solarSystemID solarsystemid solarsystemid2 source splash "
    "stationID stationid target userType userid volEntered volRemaining weapon "
    "agent.missionTemplatizedContent_BasicKillMission agent.missionTemplatizedContent_ResearchKillMission "
    "agent.missionTemplatizedContent_StorylineKillMission agent.missionTemplatizedContent_GenericStorylineKillMission "
    "agent.missionTemplatizedContent_BasicCourierMission agent.missionTemplatizedContent_ResearchCourierMission "
    "agent.missionTemplatizedContent_StorylineCourierMission "
    "agent.missionTemplatizedContent_GenericStorylineCourierMission agent.missionTemplatizedContent_BasicTradeMission "
    "agent.missionTemplatizedContent_ResearchTradeMission agent.missionTemplatizedContent_StorylineTradeMission "
    "agent.missionTemplatizedContent_GenericStorylineTradeMission agent.offerTemplatizedContent_BasicExchangeOffer "
    "agent.offerTemplatizedContent_BasicExchangeOffer_ContrabandDemand "
    "agent.offerTemplatizedContent_BasicExchangeOffer_Crafting agent.LoyaltyPoints agent.ResearchPoints agent.Credits "
    "agent.Item agent.Entity agent.Objective agent.FetchObjective agent.EncounterObjective agent.DungeonObjective "
    "agent.TransportObjective agent.Reward agent.TimeBonusReward agent.MissionReferral agent.Location "
    "agent.StandardMissionDetails agent.OfferDetails agent.ResearchMissionDetails agent.StorylineMissionDetails"
)
STRINGS = [name.replace("~", " ") for name in STRINGS.split(" ")]


# --- writing -----------------------------------------------------------------

def dumps(value):
    out = bytearray([HEADER, 0, 0, 0, 0])
    _write(out, value)
    return bytes(out)


def _size(out, size):
    if size < 0xFF:
        out.append(size)
    else:
        out += b"\xff" + struct.pack("<I", size)


def _sized(out, opcode, data):
    out.append(opcode)
    _size(out, len(data))
    out += data


def _sequence(out, values, empty, one, many, two=None):
    if not values:
        out.append(empty)
    elif len(values) == 1:
        out.append(one)
    elif len(values) == 2 and two is not None:
        out.append(two)
    else:
        out.append(many)
        _size(out, len(values))
    for value in values:
        _write(out, value)


def _write(out, value):
    if value is None:
        out.append(0x01)
    elif value is True:
        out.append(0x1F)
    elif value is False:
        out.append(0x20)
    elif isinstance(value, int):
        if value in (-1, 0, 1):
            out.append({-1: 0x07, 0: 0x08, 1: 0x09}[value])
        elif -0x80 <= value < 0x80:
            out += struct.pack("<Bb", 0x06, value)
        elif -0x8000 <= value < 0x8000:
            out += struct.pack("<Bh", 0x05, value)
        elif -0x80000000 <= value < 0x80000000:
            out += struct.pack("<Bi", 0x04, value)
        else:
            out += struct.pack("<Bq", 0x03, value)
    elif isinstance(value, float):
        out += struct.pack("<Bd", 0x0A, value) if value else b"\x0b"
    elif isinstance(value, Text):
        _sized(out, 0x2E, value.encode()) if value else out.append(0x28)
    elif isinstance(value, str):
        _sized(out, 0x13, value.encode()) if value else out.append(0x0E)
    elif isinstance(value, bytes):
        _sized(out, 0x0D, value)
    elif isinstance(value, Token):
        _sized(out, 0x02, value.name.encode())
    elif isinstance(value, Object):
        out.append(0x17)
        _write(out, value.type)
        _write(out, value.args)
    elif isinstance(value, ObjectEx):
        out.append(0x23 if value.second else 0x22)
        _write(out, value.header)
        for item in value.items:
            _write(out, item)
        out.append(TERMINATOR)
        for key, item in value.values.items():
            _write(out, key)
            _write(out, item)
        out.append(TERMINATOR)
    elif isinstance(value, SubStream):
        _sized(out, 0x2B, value.data)
    elif isinstance(value, SubStruct):
        out.append(0x19)
        _write(out, value.value)
    elif isinstance(value, tuple):
        _sequence(out, value, 0x24, 0x25, 0x14, 0x2C)
    elif isinstance(value, list):
        _sequence(out, value, 0x26, 0x27, 0x15)
    elif isinstance(value, dict):
        out.append(0x16)
        _size(out, len(value))
        for key, item in value.items():
            _write(out, item)
            _write(out, key)
    else:
        raise WireError(f"cannot send a {type(value).__name__}")


# --- reading -----------------------------------------------------------------

def loads(data):
    if data[:1] == b"\x78":
        data = zlib.decompress(data)
    if len(data) < 6 or data[0] != HEADER:
        raise WireError("not a marshal stream")
    if data[1:5] != b"\0\0\0\0":
        raise WireError("streams with shared objects are not supported")    # the server never writes them
    try:
        return _Reader(data, 5).read()
    except (IndexError, struct.error) as error:
        raise WireError(f"the stream ends early: {error}") from error


# DBTYPEs whose value follows the packed numbers of a row instead of being one of them: bytes, str, wstr
_LOOSE_COLUMNS = (128, 129, 130)


class _Reader:
    def __init__(self, data, position):
        self.data, self.at = data, position

    def take(self, count):
        start, self.at = self.at, self.at + count
        if self.at > len(self.data):
            raise WireError("the stream ends early")
        return self.data[start:self.at]

    def number(self, form):
        return struct.unpack(form, self.take(struct.calcsize(form)))[0]

    def byte(self):
        return self.take(1)[0]

    def size(self):
        size = self.byte()
        return self.number("<I") if size == 0xFF else size

    def text(self, size, encoding="utf-8"):
        return self.take(size).decode(encoding, "replace")

    def many(self, count):
        return [self.read() for _ in range(count)]

    def until_terminator(self):
        found = []
        while self.data[self.at] != TERMINATOR:
            found.append(self.read())
        self.at += 1
        return found

    def object_ex(self, second):
        header, items, pairs = self.read(), self.until_terminator(), self.until_terminator()
        return ObjectEx(second, header, items, _dictionary(zip(pairs[::2], pairs[1::2])))

    def packed_row(self):
        descriptor = self.read()
        columns = descriptor.header[1][0]
        packed = self.take(self.size())
        return PackedRow(columns, packed, self.many(sum(kind in _LOOSE_COLUMNS for _, kind in columns)))

    def dictionary(self):
        pairs = [(self.read(), self.read()) for _ in range(self.size())]
        return _dictionary((key, value) for value, key in pairs)

    def read(self):
        opcode = self.byte() & 0x3F
        try:
            return _READ[opcode](self)
        except KeyError:
            raise WireError(f"unknown opcode 0x{opcode:02X} at {self.at - 1}") from None


def _dictionary(pairs):
    found = {}
    for key, value in pairs:
        try:
            found[key] = value
        except TypeError:       # an unhashable key, which nothing here looks up
            found[repr(key)] = value
    return found


_READ = {
    0x01: lambda r: None,
    0x02: lambda r: Token(r.text(r.byte())),
    0x03: lambda r: r.number("<q"),
    0x04: lambda r: r.number("<i"),
    0x05: lambda r: r.number("<h"),
    0x06: lambda r: r.number("<b"),
    0x07: lambda r: -1,
    0x08: lambda r: 0,
    0x09: lambda r: 1,
    0x0A: lambda r: r.number("<d"),
    0x0B: lambda r: 0.0,
    0x0D: lambda r: r.take(r.size()),
    0x0E: lambda r: "",
    0x0F: lambda r: r.text(1),
    0x10: lambda r: r.text(r.byte()),
    0x11: lambda r: STRINGS[r.byte() - 1],
    0x12: lambda r: Text(r.text(2 * r.size(), "utf-16-le")),
    0x13: lambda r: r.text(r.size()),
    0x14: lambda r: tuple(r.many(r.size())),
    0x15: lambda r: r.many(r.size()),
    0x16: _Reader.dictionary,
    0x17: lambda r: Object(r.read(), r.read()),
    0x19: lambda r: SubStruct(r.read()),
    0x1C: lambda r: (r.take(4), r.read())[1],
    0x1F: lambda r: True,
    0x20: lambda r: False,
    0x22: lambda r: r.object_ex(False),
    0x23: lambda r: r.object_ex(True),
    0x24: lambda r: (),
    0x25: lambda r: (r.read(),),
    0x26: lambda r: [],
    0x27: lambda r: [r.read()],
    0x28: lambda r: Text(""),
    0x29: lambda r: Text(r.text(2, "utf-16-le")),
    0x2A: _Reader.packed_row,
    0x2B: lambda r: SubStream(r.take(r.size())),
    0x2C: lambda r: (r.read(), r.read()),
    0x2E: lambda r: Text(r.text(r.size())),
    0x2F: lambda r: int.from_bytes(r.take(r.size()), "little", signed=True),
}
