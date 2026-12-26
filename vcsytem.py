import asyncio
import json
import os
import shutil
import signal
import struct
import subprocess
import tempfile
import threading
import time
import traceback
import wave

from pytgcalls import PyTgCalls
from pytgcalls.types import MediaStream
from pytgcalls.types.raw import AudioParameters
from telethon import TelegramClient, events
from telethon.sessions import StringSession

# ==========================================
# APNA CONFIGURATION YAHAN DAALEIN
# ==========================================
API_ID = 33847972
API_HASH = "a3497ce74ac32988fc5e94b1bf04f3df"
STRING_SESSION = "1BVtsOJcBux4oZ4QGeD-dE74yJhhzwg3pqAH5iSxj1qyWfoA5WB9Ikv6P2TmRxexQSN1j-s1owy15--PiRlDpFt79dasdELttOBBTQDTPTnkn0UwsLDbZjj6ZSDqzG1NygQkTRgfjJv7bdMvnPn3eZf-fqNJScYH8ozZVr7NB_XNX3oYKXBsTKByyhTPvSINr8VpXyFrxqvMgRMxUSm6_WIRkuvzIzroAZ9Rha3QCcas0HA1Bzl0Px2dT6Ebd2PpPMfhCK0YlDV4pOCBG_u5C5VortD4IKPwZhnGBRNFWcgWn7gvQUr6WYXigpUmtSPC9H85z9E_nGJAkG3YAT8qUSsanObAayHE="
LOGGER_GC_ID = -1001194848700
OWNER_ID = 8707203035
# ==========================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RUNTIME_DIR = os.path.join(BASE_DIR, ".runtime")
os.makedirs(RUNTIME_DIR, exist_ok=True)

SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")
FALLBACK_WAV = os.path.join(RUNTIME_DIR, "fallback.wav")

SAMPLE_RATE = 48000
CHANNELS = 2
MAX_REC_BYTES = SAMPLE_RATE * CHANNELS * 2 * 60 * 20  # ~20 min RAM cap

_rec_lock = threading.Lock()
rec_state = {
    "active": False,
    "paused": False,
    "chat_id": None,
    "started_at": 0.0,
    "chunks": [],
    "bytes_len": 0,
}

DEFAULT_SETTINGS = {
    "target_chat": None,
    "sudo_users": [OWNER_ID],
    "boost": 80.0,
    "echo": 3,
    "extreme": 8.0,
    "gaindrive": 1100.0,
    "trebleedge": 50.0,
    "shrill": 18.0,
    "hellbass": 35.0,
    "limiter": False,
    "noisegate": 2.0,
}


def load_settings():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                merged = DEFAULT_SETTINGS.copy()
                merged.update(data)
                sudos = {int(OWNER_ID)}
                for uid in merged.get("sudo_users", []):
                    try:
                        sudos.add(int(uid))
                    except (ValueError, TypeError):
                        pass
                merged["sudo_users"] = sorted(sudos)
                return merged
        except Exception:
            pass
    return DEFAULT_SETTINGS.copy()


def save_settings():
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=4)


settings = load_settings()

app = None
call_py = None
stream_lock = None
watchdog_task = None

is_fighting = False
logger_connected = False


def is_owner(user_id):
    return int(user_id) == int(OWNER_ID)


def is_sudo(event):
    if not event or event.sender_id is None:
        return False
    return int(event.sender_id) in set(settings.get("sudo_users", [OWNER_ID]))


# ==========================================
# RECORDING & PCM ENCODE LOGIC
# ==========================================
def _reset_recording():
    with _rec_lock:
        rec_state["active"] = False
        rec_state["paused"] = False
        rec_state["chat_id"] = None
        rec_state["started_at"] = 0.0
        rec_state["chunks"].clear()
        rec_state["bytes_len"] = 0


def append_pcm_chunk(pcm_chunk: bytes) -> bool:
    if not pcm_chunk:
        return False
    with _rec_lock:
        if not rec_state["active"] or rec_state["paused"]:
            return False
        if rec_state["bytes_len"] + len(pcm_chunk) > MAX_REC_BYTES:
            rec_state["active"] = False
            return False
        rec_state["chunks"].append(pcm_chunk)
        rec_state["bytes_len"] += len(pcm_chunk)
        return True


def setup_ffmpeg_binaries() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    raise FileNotFoundError("ffmpeg binary not found in PATH")


def _pcm_to_mp3_file(pcm_data: bytes) -> str:
    if not pcm_data:
        raise ValueError("No PCM data found to encode.")

    ffmpeg_bin = setup_ffmpeg_binaries()
    fd_wav, wav_path = tempfile.mkstemp(prefix="vc_rec_", suffix=".wav")
    os.close(fd_wav)
    base_path = os.path.splitext(wav_path)[0]
    mp3_path = base_path + ".mp3"
    fallback_m4a = base_path + ".m4a"

    try:
        with wave.open(wav_path, "wb") as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(pcm_data)

        cmd = [
            ffmpeg_bin, "-y", "-loglevel", "error",
            "-i", wav_path,
            "-vn", "-c:a", "libmp3lame", "-b:a", "192k",
            mp3_path,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if res.returncode == 0 and os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 0:
            return mp3_path

        cmd_fb = [
            ffmpeg_bin, "-y", "-loglevel", "error",
            "-i", wav_path,
            "-vn", "-c:a", "aac", "-b:a", "192k",
            fallback_m4a,
        ]
        res_fb = subprocess.run(cmd_fb, capture_output=True, text=True, timeout=180)
        if res_fb.returncode == 0 and os.path.exists(fallback_m4a) and os.path.getsize(fallback_m4a) > 0:
            return fallback_m4a

        raise RuntimeError(f"FFmpeg encode error: {(res.stderr or res_fb.stderr).strip()}")
    finally:
        try:
            if os.path.exists(wav_path):
                os.remove(wav_path)
        except OSError:
            pass


# ==========================================
# SYSTEM HELPERS
# ==========================================
def safe_remove(path):
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def stop_process(proc):
    if proc and proc.poll() is None:
        try:
            proc.send_signal(signal.SIGTERM)
            proc.wait(timeout=2)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass


def write_silent_wav_header(path, sample_rate=48000, channels=2, seconds=3):
    num_samples = sample_rate * seconds
    data_size = num_samples * channels * 2
    with open(path, "wb") as f:
        f.write(b"RIFF")
        f.write(struct.pack("<I", 36 + data_size))
        f.write(b"WAVEfmt ")
        f.write(struct.pack("<IHHIIHH", 16, 1, channels, sample_rate, sample_rate * channels * 2, channels * 2, 16))
        f.write(b"data")
        f.write(struct.pack("<I", data_size))
        f.write(b"\x00" * min(data_size, sample_rate * channels * 2))


def ensure_fallback_wav():
    if os.path.exists(FALLBACK_WAV) and os.path.getsize(FALLBACK_WAV) > 4096:
        return FALLBACK_WAV
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
        "-t", "5", "-c:a", "pcm_s16le", FALLBACK_WAV,
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        write_silent_wav_header(FALLBACK_WAV)
    return FALLBACK_WAV


# ==========================================
# 30X KHATARNAK AUDIO FILTER CHAIN
# ==========================================
def build_ffmpeg_filters():
    ng = max(0.0, float(settings["noisegate"]))
    hb = float(settings["hellbass"])
    te = float(settings["trebleedge"])
    sh = float(settings["shrill"])
    ex = float(settings["extreme"])
    gd = float(settings["gaindrive"])
    boost = float(settings["boost"])
    echo_val = int(settings["echo"])

    chain = [
        "aresample=48000",
        "aformat=sample_fmts=fltp:channel_layouts=stereo",
    ]

    if ng > 0:
        thresh = min(0.92, 0.008 * ng)
        chain.append(f"agate=threshold={thresh:.4f}:ratio=14:attack=2:release=35:knee=2")

    chain.extend([
        f"equalizer=f=36:width_type=q:width=1.4:g={min(48, hb * 1.35)}",
        f"equalizer=f=72:width_type=q:width=1.6:g={min(48, hb * 1.2)}",
        f"equalizer=f=135:width_type=q:width=1.8:g={min(42, hb * 0.9)}",
        "equalizer=f=290:width_type=q:width=2.0:g=-14",
    ])

    chain.extend([
        f"equalizer=f=2400:width_type=q:width=1.8:g={min(45, ex * 2.4)}",
        f"equalizer=f=4800:width_type=q:width=1.7:g={min(48, te * 0.75 + ex * 2.2)}",
        f"equalizer=f=7200:width_type=q:width=2.2:g={min(55, sh * 2.1 + ex * 2.5)}",
        f"equalizer=f=8000:width_type=q:width=2.8:g={min(60, sh * 3.0 + ex * 3.4)}",
        f"equalizer=f=10500:width_type=q:width=2.0:g={min(55, te * 0.9 + sh * 2.0)}",
        f"equalizer=f=14500:width_type=q:width=1.5:g={min(48, te * 0.8 + sh * 1.4)}",
    ])

    drive_factor = max(1.0, (gd / 180.0) + (ex * 1.4))
    chain.append(f"volume={drive_factor:.2f}")
    chain.append("asoftclip=type=hard:param=8:output=1.8")
    chain.append(f"volume={max(1.0, boost * 1.35):.2f}")

    if echo_val > 0:
        taps = min(echo_val, 6)
        delays = "|".join(str(65 * i) for i in range(1, taps + 1))
        decays = "|".join(f"{max(0.18, 0.72 / (i ** 0.65)):.2f}" for i in range(1, taps + 1))
        chain.append(f"aecho=0.95:0.95:{delays}:{decays}")

    if settings["limiter"]:
        chain.append("alimiter=level_in=1:level_out=0.92:limit=0.92:attack=1:release=40")

    return ",".join(chain)


# ==========================================
# CALL / STREAM CONTROL
# ==========================================
async def mute_chat_mic(chat_id):
    for fn_name in ("mute_stream", "mute"):
        fn = getattr(call_py, fn_name, None)
        if callable(fn):
            try:
                await fn(chat_id)
                return True
            except Exception:
                pass
    return False


async def join_logger_muted():
    global logger_connected
    if stream_lock is None:
        return False
    async with stream_lock:
        try:
            await app.get_entity(LOGGER_GC_ID)
            wav_path = ensure_fallback_wav()
            stream = MediaStream(
                wav_path,
                audio_parameters=AudioParameters(bitrate=64000, channels=2),
            )
            await call_py.play(LOGGER_GC_ID, stream)
            await mute_chat_mic(LOGGER_GC_ID)
            logger_connected = True
            print(f"[Logger GC]: Connected & muted ({LOGGER_GC_ID})")
            return True
        except Exception as e:
            logger_connected = False
            print(f"[Logger Join Error]: {type(e).__name__}: {repr(e)}")
            traceback.print_exc()
            return False


async def logger_watchdog():
    while True:
        await asyncio.sleep(25)
        if not logger_connected:
            await join_logger_muted()


async def start_target_stream(target_chat_id=None):
    global is_fighting
    target = target_chat_id if target_chat_id is not None else settings["target_chat"]
    if not target:
        raise ValueError("Target ID missing.")

    async with stream_lock:
        is_fighting = True
        wav_path = ensure_fallback_wav()
        filters = build_ffmpeg_filters()
        ffmpeg_params = f"-af {filters}"

        await app.get_entity(target)
        stream = MediaStream(
            wav_path,
            audio_parameters=AudioParameters(bitrate=192000, channels=2),
            ffmpeg_parameters=ffmpeg_params,
        )
        await call_py.play(target, stream)


def card(title, rows):
    lines = [
        "╔══════════════════════════════╗",
        f"║  {title:<28}║",
        "╠══════════════════════════════╣",
    ]
    for label, value in rows:
        lines.append(f"║ {label:<12}: {str(value):<15}║")
    lines.append("╚══════════════════════════════╝")
    return "```\n" + "\n".join(lines) + "\n```"


# ==========================================
# COMMAND HANDLERS
# ==========================================
def register_handlers():
    @app.on(events.NewMessage(pattern=r"^\.help$"))
    async def help_cmd(event):
        if not is_sudo(event):
            return
        text = (
            "```\n"
            "╔════════════════════════════════════════════╗\n"
            "║     RURAL VC FIGHT BOT  •  AUDIO ONLY      ║\n"
            "╠════════════════════════════════════════════╣\n"
            "║ CORE & ACCESS                              ║\n"
            "║  .setchat <id>    Lock & join target VC    ║\n"
            "║  .end             Stop fight & leave VC    ║\n"
            "║  .reconnect       Rejoin Logger & Target   ║\n"
            "║  .status          Live EQ & rec status     ║\n"
            "║  .ping            Latency check            ║\n"
            "║  .addsudo <id>    Grant sudo (Owner only)  ║\n"
            "║  .delsudo <id>    Revoke sudo (Owner only) ║\n"
            "║  .sudolist        Show sudo IDs            ║\n"
            "╠════════════════════════════════════════════╣\n"
            "║ LIVE VC RECORDING                          ║\n"
            "║  .recstart        Start continuous PCM rec ║\n"
            "║  .recstop         Stop & encode to MP3/M4A ║\n"
            "╠════════════════════════════════════════════╣\n"
            "║ AUDIO 30X OVERDRIVE                        ║\n"
            "║  .boost <n>       .echo <n>    .extreme <n>║\n"
            "║  .gaindrive <n>   .trebleedge <n>          ║\n"
            "║  .shrill <n>      .hellbass <n>            ║\n"
            "║  .noisegate <n>   .limiter <on|off>        ║\n"
            "╚════════════════════════════════════════════╝\n"
            "```"
        )
        await event.reply(text)

    @app.on(events.NewMessage(pattern=r"^\.ping$"))
    async def ping_cmd(event):
        if not is_sudo(event):
            return
        t0 = time.perf_counter()
        msg = await event.reply("`⚡ Measuring latency...`")
        ms = (time.perf_counter() - t0) * 1000
        await msg.edit(card("PING TELEMETRY", [
            ("LATENCY", f"{ms:.1f} ms"),
            ("LOGGER VC", "LOCKED" if logger_connected else "OFFLINE"),
            ("TARGET VC", "ACTIVE" if is_fighting else "IDLE"),
        ]))

    @app.on(events.NewMessage(pattern=r"^\.status$"))
    async def status_cmd(event):
        if not is_sudo(event):
            return
        await event.reply(card("RURAL VC STATUS", [
            ("LOGGER", "MUTED OK" if logger_connected else "RETRYING"),
            ("FIGHTING", "ON" if is_fighting else "OFF"),
            ("TARGET", settings["target_chat"] or "NONE"),
            ("RECORDING", "ON" if rec_state["active"] else "OFF"),
            ("REC DATA", f"{round(rec_state['bytes_len']/1024/1024, 2)} MB"),
            ("BOOST", settings["boost"]),
            ("GAINDRIVE", settings["gaindrive"]),
            ("TREBLEEDGE", settings["trebleedge"]),
            ("SHRILL 8K", settings["shrill"]),
            ("HELLBASS", settings["hellbass"]),
            ("EXTREME", settings["extreme"]),
            ("ECHO", settings["echo"]),
            ("NOISEGATE", settings["noisegate"]),
            ("LIMITER", "ON" if settings["limiter"] else "OFF"),
            ("SUDO COUNT", len(settings["sudo_users"])),
        ]))

    @app.on(events.NewMessage(pattern=r"^\.addsudo\s+(-?\d+)$"))
    async def addsudo_cmd(event):
        if not is_owner(event.sender_id):
            await event.reply("`⛔ Sirf Owner (8707203035) sudo add kar sakta hai.`")
            return
        uid = int(event.pattern_match.group(1))
        sudos = set(settings.get("sudo_users", [OWNER_ID]))
        sudos.add(uid)
        settings["sudo_users"] = sorted(sudos)
        save_settings()
        await event.reply(card("SUDO GRANTED", [
            ("USER ID", uid),
            ("TOTAL SUDO", len(settings["sudo_users"])),
            ("PERSISTENCE", "SAVED"),
        ]))

    @app.on(events.NewMessage(pattern=r"^\.delsudo\s+(-?\d+)$"))
    async def delsudo_cmd(event):
        if not is_owner(event.sender_id):
            await event.reply("`⛔ Sirf Owner (8707203035) sudo remove kar sakta hai.`")
            return
        uid = int(event.pattern_match.group(1))
        if uid == int(OWNER_ID):
            await event.reply("`⚠️ Owner ID remove nahi ho sakti.`")
            return
        sudos = set(settings.get("sudo_users", [OWNER_ID]))
        sudos.discard(uid)
        settings["sudo_users"] = sorted(sudos)
        save_settings()
        await event.reply(card("SUDO REVOKED", [
            ("USER ID", uid),
            ("TOTAL SUDO", len(settings["sudo_users"])),
            ("PERSISTENCE", "SAVED"),
        ]))

    @app.on(events.NewMessage(pattern=r"^\.sudolist$"))
    async def sudolist_cmd(event):
        if not is_sudo(event):
            return
        rows = [("OWNER", OWNER_ID)]
        for uid in settings.get("sudo_users", []):
            if uid != OWNER_ID:
                rows.append(("SUDO", uid))
        await event.reply(card("SUDO ROSTER", rows))

    @app.on(events.NewMessage(pattern=r"^\.recstart$"))
    async def rec_start_cmd(event):
        if not is_sudo(event):
            return
        _reset_recording()
        with _rec_lock:
            rec_state["active"] = True
            rec_state["chat_id"] = event.chat_id
            rec_state["started_at"] = time.time()
        await event.reply(card("VC RECORDING ON", [
            ("STATUS", "RECORDING PCM"),
            ("CHANNELS", "STEREO (48KHZ)"),
            ("LIMIT", "20 MINUTES"),
        ]))

    @app.on(events.NewMessage(pattern=r"^\.recstop$"))
    async def rec_stop_cmd(event):
        if not is_sudo(event):
            return
        with _rec_lock:
            if not rec_state["active"]:
                await event.reply("`⚠️ Recording pehle se active nahi hai.`")
                return
            rec_state["active"] = False
            target_chat = rec_state["chat_id"] or event.chat_id
            started_at = rec_state["started_at"]
            pcm_bytes = b"".join(rec_state["chunks"])

        wait_msg = await event.reply("`🔄 Encoding PCM chunks to MP3...`")
        try:
            file_path = _pcm_to_mp3_file(pcm_bytes)
            await app.send_file(
                target_chat,
                file_path,
                caption="**[RURAL VC FIGHT]** Recorded Voice Chat Audio",
                reply_to=event.message,
            )
            await wait_msg.edit(card("RECORDING SENT", [
                ("FORMAT", "MP3 / AAC"),
                ("DURATION", f"{round(max(0.0, time.time() - started_at), 1)}s"),
                ("SIZE", f"{round(os.path.getsize(file_path)/1024/1024, 2)} MB"),
            ]))
            safe_remove(file_path)
        except Exception as e:
            traceback.print_exc()
            await wait_msg.edit(f"`❌ Record Encode Error: {type(e).__name__}: {repr(e)}`")
        finally:
            _reset_recording()

    @app.on(events.NewMessage(pattern=r"^\.setchat\s+(-?\d+)$"))
    async def setchat_cmd(event):
        if not is_sudo(event):
            return
        chat_id = int(event.pattern_match.group(1))
        settings["target_chat"] = chat_id
        save_settings()
        wait_msg = await event.reply(f"`🎯 Joining Target VC {chat_id}...`")
        try:
            await start_target_stream(chat_id)
            await wait_msg.edit(card("TARGET LOCKED", [
                ("CHAT ID", chat_id),
                ("STREAM", "LIVE AUDIO"),
            ]))
        except Exception as e:
            traceback.print_exc()
            await wait_msg.edit(f"`❌ Setchat Error: {type(e).__name__}: {repr(e)}`")

    @app.on(events.NewMessage(pattern=r"^\.end$"))
    async def end_cmd(event):
        global is_fighting
        if not is_sudo(event):
            return
        is_fighting = False
        target = settings["target_chat"]
        if target:
            try:
                await call_py.leave_call(target)
            except Exception:
                pass
        await event.reply(card("FIGHT ENDED", [
            ("TARGET VC", "LEFT"),
            ("LOGGER VC", "MUTED OK" if logger_connected else "OFFLINE"),
        ]))

    @app.on(events.NewMessage(pattern=r"^\.reconnect$"))
    async def reconnect_cmd(event):
        if not is_sudo(event):
            return
        msg = await event.reply("`🔄 Reconnecting Logger GC & Target VC...`")
        ok_logger = await join_logger_muted()
        target_status = "SKIPPED"
        if settings["target_chat"]:
            try:
                await start_target_stream(settings["target_chat"])
                target_status = "CONNECTED"
            except Exception as e:
                target_status = f"ERR: {type(e).__name__}"
        await msg.edit(card("RECONNECT", [
            ("LOGGER VC", "CONNECTED" if ok_logger else "FAILED"),
            ("TARGET VC", target_status),
        ]))

    def register_num(cmd, key):
        @app.on(events.NewMessage(pattern=rf"^\.{cmd}\s+([\d.]+)$"))
        async def _handler(event):
            if not is_sudo(event):
                return
            val = float(event.pattern_match.group(1))
            settings[key] = int(val) if key == "echo" and val.is_integer() else val
            save_settings()
            live_state = "SAVED"
            if is_fighting and settings["target_chat"]:
                try:
                    await start_target_stream(settings["target_chat"])
                    live_state = "APPLIED LIVE"
                except Exception as e:
                    await event.reply(f"`❌ Audio Error: {type(e).__name__}: {repr(e)}`")
                    return
            await event.reply(card("AUDIO TUNED", [
                ("PARAM", key.upper()),
                ("VALUE", settings[key]),
                ("STATE", live_state),
            ]))

    for _cmd, _key in [
        ("boost", "boost"),
        ("echo", "echo"),
        ("extreme", "extreme"),
        ("gaindrive", "gaindrive"),
        ("trebleedge", "trebleedge"),
        ("shrill", "shrill"),
        ("hellbass", "hellbass"),
        ("noisegate", "noisegate"),
    ]:
        register_num(_cmd, _key)

    @app.on(events.NewMessage(pattern=r"^\.limiter\s+(on|off)$"))
    async def limiter_cmd(event):
        if not is_sudo(event):
            return
        settings["limiter"] = event.pattern_match.group(1).lower() == "on"
        save_settings()
        if is_fighting and settings["target_chat"]:
            try:
                await start_target_stream(settings["target_chat"])
            except Exception as e:
                await event.reply(f"`❌ Limiter Error: {type(e).__name__}: {repr(e)}`")
                return
        await event.reply(card("LIMITER", [
            ("STATE", "ON" if settings["limiter"] else "OFF"),
            ("STREAM", "UPDATED" if is_fighting else "SAVED"),
        ]))


async def main():
    global app, call_py, stream_lock, watchdog_task
    ensure_fallback_wav()

    stream_lock = asyncio.Lock()

    app = TelegramClient(StringSession(STRING_SESSION), API_ID, API_HASH)
    call_py = PyTgCalls(app)
    register_handlers()

    await app.start()
    await call_py.start()

    print(f">> RURAL VC FIGHT BOT READY (OWNER: {OWNER_ID})")
    await join_logger_muted()
    watchdog_task = asyncio.create_task(logger_watchdog())
    await app.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
