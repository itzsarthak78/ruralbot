import os

# Reduce thread creation overhead in restricted containers before importing NumPy / BLAS / FFmpeg
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")
os.environ.setdefault("FFMPEG_THREADS", "1")

import sys
import time
import stat
import asyncio
import inspect
import logging
import subprocess
from datetime import datetime, timezone, timedelta

import numpy as np
from aiohttp import web, ClientSession

try:
    import imageio_ffmpeg
except Exception:
    imageio_ffmpeg = None

from telethon import TelegramClient, events
from telethon.sessions import StringSession
from telethon.errors import SessionPasswordNeededError, PhoneCodeInvalidError

from pytgcalls import PyTgCalls, filters
from pytgcalls.types import (
    Device,
    Direction,
    ExternalMedia,
    MediaStream,
    RecordStream,
    StreamFrames,
)
from pytgcalls.types.raw import AudioParameters, VideoParameters


# ==========================================
# CONFIGURATION
# ==========================================

API_ID = int(os.getenv("API_ID", "33847972"))
API_HASH = os.getenv("API_HASH", "a3497ce74ac32988fc5e94b1bf04f3df")
BOT_TOKEN = os.getenv("BOT_TOKEN", "9150837871:AAFikQPC1fQi4K16pOnoqYzYC4pu3WKocBk")

WEB_HOST = os.getenv("WEB_HOST", "0.0.0.0")
WEB_PORT = int(os.getenv("PORT", os.getenv("WEB_PORT", "38472")))
IST_OFFSET = timezone(timedelta(hours=5, minutes=30))

VOICE_ACTIVE_THRESHOLD_RMS = float(os.getenv("VOICE_ACTIVE_THRESHOLD_RMS", "220.0"))
VOICE_HOLD_SECONDS = float(os.getenv("VOICE_HOLD_SECONDS", "0.35"))

# 16:9 Screenshare config: Image URL -> 10-min (600s) loop H.264 MP4
SS_DEFAULT_IMAGE_URL = os.getenv("SS_IMAGE_URL", "https://i.ibb.co/Ffkjmym/blob.jpg").strip()
SS_IMAGE_PATH = os.getenv("SS_IMAGE_PATH", "rural_ss_image.jpg")
SS_TARGET_SECONDS = int(os.getenv("SS_TARGET_SECONDS", "600"))  # 10 minutes
SS_VIDEO_PATH = os.getenv("SS_VIDEO_PATH", "rural_ss_10min.mp4")
SS_WIDTH = 1280
SS_HEIGHT = 720
SS_FPS = 15
SS_DURATION_SEC = SS_TARGET_SECONDS

OWNER_SESSION = os.getenv(
    "OWNER_SESSION",
    "1BVtsOIEBu58r73WTfVTDPVaX1LUZ8B9Hi_YjZ58bdtLiJoRHywZTso8Jh9mMr816zqq_NUwPdvKS4sx3eq0xEmHN4H5w6hbOzDr7AHmxDrfGGWgXV2uYZX_AWc_dQks0VxDsWb-mG7-wkW41d922D94fP4bY13kRTkQIf6LDm4kawDxe0YS2p_wFXIwiiAdrTCmT4UeeK7knRBWK5p72cb6rpvmxPDm11uTPSym_8S5Nzbi6MtHZvZ05t6-dxuU1ahRDFKwvbWmTl8T9jZlNXGor6nPyfk198thZl6RLEMrp8YLE-ku44e9L6iRsgC9Nb0MRUEQ76lbgWdg9S-exnOzAHkfNavs=",
).strip()
SESSION_FILE = os.getenv("SESSION_FILE", "user_session.txt")

DEFAULT_VOLUME = 200
DEFAULT_LOUD_DB = 74.0
MIN_LOUD_DB = 0.0
MAX_LOUD_DB = 80.0

DEFAULT_LOUDNESS_MULT = 22.0
MIN_LOUDNESS_MULT = 0.1
MAX_LOUDNESS_MULT = 80.0

DEFAULT_BOOST_MULT = 8.0
MIN_BOOST_MULT = 0.1
MAX_BOOST_MULT = 25.0

DEFAULT_PUNCH_LEVEL = 5
DEFAULT_MOTA_LEVEL = 5
DEFAULT_CLARITY_LEVEL = 5
DEFAULT_PRESENCE_LEVEL = 4
DEFAULT_BASS_LEVEL = 4
DEFAULT_SAT_LEVEL = 3
DEFAULT_ECHO_LEVEL = 1

DEFAULT_SHARP_BULAND_MULT = 2.8
DEFAULT_NOISE_GATE_RMS = 550.0
MIN_GATE_RMS = 50.0
MAX_GATE_RMS = 4000.0

# MIC2 defaults
MIN_MIC2_UNLIMITED_MULT = 0.1
MIC2_ECHO_DELAY_MS = 110

MIC2_PRESET = {
    "compressor_limiter": False,
    "gain_db": 80.00,
    "gain_drive": 1800.0,
    "sub_crush_db": 6.0,
    "treble_edge_db": 10.0,
    "bass_eq_db": 26.0,
    "loudness_trim": 30.0,
    "loudness_mult": 1.2,
    "punch_mult": 1.4,
    "boost_mult": 1.4,
    "pitch_semitones": 0.0,
    "shrill_mult": 1.4,
    "bhari_mult": 1.2,
    "mota_mult": 1.2,
    "echo_enabled": True,
    "echo_mix": 0.18,
    "echo_fb": 0.12,
    "saturation_drive": 1.50,
    "distortion": 100.00,
    "noise_gate": 0.00,
    "noise_reduction": 75.00,
    "mid_1khz_eq_db": 22.00,
    "presence_eq_db": 22.00,
    "treble_eq_db": 24.00,
    "treble_8khz_eq_db": 26.00,
}

# MIC3 (DJ10) defaults
DEFAULT_MIC3_LOUD_MULT = 20.0
MIN_MIC3_LOUD_MULT = 0.1
MAX_MIC3_LOUD_MULT = 500.0
DEFAULT_MIC3_BOOST_MULT = 1.6
MIN_MIC3_UNLIMITED_MULT = 0.1

MIC3_PRESET = {
    "base_mic_gain_db": 18.0,
    "compressor_ratio": 5.5,
    "attack_ms": 4.0,
    "release_ms": 65.0,
    "limiter": False,
    "eq_db": {
        "100Hz": 7.5,
        "200Hz": 7.0,
        "500Hz": 4.0,
        "1kHz": 6.5,
        "2kHz": 8.5,
        "4kHz": 10.5,
        "8kHz": 10.0,
    },
    "khatarnak_drive_mult": 8.50,
    "khatarnak_bass_punch": 7.20,
    "khatarnak_presence_bite": 7.00,
    "khatarnak_treble_edge": 7.40,
    "dj10_deck_mix": 0.82,
    "dj10_echo_mix": 0.55,
    "dj10_echo_fb": 0.45,
}

# MIC4 (Teekhi-Max) defaults
MIC4_ECHO_DELAY_MS = 105
MIC4_EQ_FREQS = (35.0, 70.0, 140.0, 280.0, 560.0, 1100.0, 2200.0, 4500.0, 9000.0, 14000.0)
MIC4_PRESET = {
    "limiter": False,
    "boost_level": 20.0,
    "loud_level": 45.0,
    "shrill_level": 17.0,
    "mota_level": 1.6,
    "bhari_level": 1.2,
    "echo_level": 1.45,
    "noisegate_level": 0.0,
    "pitch_semitones": 12.5,
    "thin_shift_ratio": 1.44,
    "air_sparkle": 3.10,
    "teekhi_bite": 4.20,
    "ring_hz": 3100.0,
    "ring_mix": 0.34,
    "hard_clip_mix": 0.72,
    "eq_db": {
        "35Hz": 8.0,
        "70Hz": 12.0,
        "140Hz": 12.0,
        "280Hz": 18.0,
        "560Hz": 28.0,
        "1100Hz": 38.0,
        "2200Hz": 44.0,
        "4500Hz": 48.0,
        "9000Hz": 50.0,
        "14000Hz": 48.0,
    },
    "eq_drive": 32.0,
}

SAMPLE_RATE = 48000
CHANNELS = 2

ECHO1_DELAY_MS = 85
ECHO2_DELAY_MS = 195
SMOOTH_ECHO_CUTOFF = 2400.0
DJ10_DELAYS_MS = [45, 95, 145, 195, 245, 295, 345, 405, 475]

AUDIO_PARAMETERS = AudioParameters(bitrate=SAMPLE_RATE, channels=CHANNELS)
VIDEO_PARAMETERS = VideoParameters(width=SS_WIDTH, height=SS_HEIGHT, frame_rate=SS_FPS)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("RURAL-VC")

if not API_ID or not API_HASH or not BOT_TOKEN:
    raise SystemExit("Missing API_ID, API_HASH or BOT_TOKEN environment variable.")


# ==========================================
# CLIENTS & STATE
# ==========================================

bot = TelegramClient("login_bot_session", API_ID, API_HASH)
user_client: TelegramClient | None = None
calls: PyTgCalls | None = None
_handlers_attached = False
login_states: dict[int, dict] = {}

state = {
    "active": False,
    "ss_active": False,
    "ss_url": SS_DEFAULT_IMAGE_URL,
    "mic_mode": "core",  # "core" | "mic2" | "mic3" | "mic4"
    "mic2": False,
    "mic3": False,
    "mic4": False,
    "glitch": True,         # Independent dhamakedaar overlay on top of active mic
    "glitch_level": 10,     # 1..10
    "glitch_mix": 1.25,     # 0.0..2.0
    "glitch_strobe": True,  # Blackout + rail slam bursts (levels 7+)
    "mic3_loud": DEFAULT_MIC3_LOUD_MULT,
    "mic3_boost": DEFAULT_MIC3_BOOST_MULT,
    "noise_gate": True,
    "gate_rms": DEFAULT_NOISE_GATE_RMS,
    "source": None,
    "target": None,
    "volume": DEFAULT_VOLUME,
    "loud_db": DEFAULT_LOUD_DB,
    "loudness": DEFAULT_LOUDNESS_MULT,
    "boost": DEFAULT_BOOST_MULT,
    "punch_level": DEFAULT_PUNCH_LEVEL,
    "mota_level": DEFAULT_MOTA_LEVEL,
    "clarity_level": DEFAULT_CLARITY_LEVEL,
    "presence_level": DEFAULT_PRESENCE_LEVEL,
    "bass_level": DEFAULT_BASS_LEVEL,
    "softsaturation": True,
    "sat_level": DEFAULT_SAT_LEVEL,
    "echo_level": DEFAULT_ECHO_LEVEL,
    "echo": True,
}

telemetry = {
    "speaking": False,
    "rms": 0.0,
    "last_voice_ts": 0.0,
    "last_frame_ts": 0.0,
}

# DSP state
mic2_echo_smooth_prev = np.zeros(CHANNELS, dtype=np.float32)
MIC2_ECHO_SAMPLES = max(1, int(SAMPLE_RATE * MIC2_ECHO_DELAY_MS / 1000))
mic2_echo_buffer = np.zeros((MIC2_ECHO_SAMPLES, CHANNELS), dtype=np.float32)
mic2_echo_pos = 0
mic2_env_state = 0.0

mic3_env_gain = 1.0
DJ10_DECK_BUFFERS = [np.zeros((max(1, int(SAMPLE_RATE * ms / 1000)), CHANNELS), dtype=np.float32) for ms in DJ10_DELAYS_MS]
DJ10_DECK_PREV = [np.zeros(CHANNELS, dtype=np.float32) for _ in DJ10_DELAYS_MS]
DJ10_DECK_POS = [0 for _ in DJ10_DELAYS_MS]
mic3_dj_phase = 0.0

MIC4_ECHO_SAMPLES = max(1, int(SAMPLE_RATE * MIC4_ECHO_DELAY_MS / 1000))
mic4_echo_buffer = np.zeros((MIC4_ECHO_SAMPLES, CHANNELS), dtype=np.float32)
mic4_echo_smooth_prev = np.zeros(CHANNELS, dtype=np.float32)
mic4_echo_pos = 0
mic4_eq_prev = [np.zeros(CHANNELS, dtype=np.float32) for _ in MIC4_EQ_FREQS]
mic4_pitch_phase = 0.0
mic4_ring_phase = 0.0
mic4_thin_tail = np.zeros((64, CHANNELS), dtype=np.float32)

ECHO1_SAMPLES = max(1, int(SAMPLE_RATE * ECHO1_DELAY_MS / 1000))
ECHO2_SAMPLES = max(1, int(SAMPLE_RATE * ECHO2_DELAY_MS / 1000))
echo1_buffer = np.zeros((ECHO1_SAMPLES, CHANNELS), dtype=np.float32)
echo2_buffer = np.zeros((ECHO2_SAMPLES, CHANNELS), dtype=np.float32)
echo1_smooth_prev = np.zeros(CHANNELS, dtype=np.float32)
echo2_smooth_prev = np.zeros(CHANNELS, dtype=np.float32)
echo1_position = 0
echo2_position = 0

GLITCH_ECHO_A = max(1, int(SAMPLE_RATE * 0.037))
GLITCH_ECHO_B = max(1, int(SAMPLE_RATE * 0.143))
glitch_buf_a = np.zeros((GLITCH_ECHO_A, CHANNELS), dtype=np.float32)
glitch_buf_b = np.zeros((GLITCH_ECHO_B, CHANNELS), dtype=np.float32)
glitch_comb_buf = np.zeros((24, CHANNELS), dtype=np.float32)
glitch_pos_a = 0
glitch_pos_b = 0
glitch_comb_pos = 0
glitch_phase = 0.0
glitch_hold_sample = np.zeros(CHANNELS, dtype=np.float32)
glitch_hold_counter = 0
glitch_burst_counter = 0
glitch_rng_state = 0x5A17C3D9

frame_counter = 0
audio_lock = asyncio.Lock()
user_lock = asyncio.Lock()


def current_date_label() -> str:
    return datetime.now(IST_OFFSET).strftime("%d %b").upper()


# ==========================================
# WEB SERVER
# ==========================================

async def handle_index(_request):
    return web.Response(text="RURAL VC ACTIVE", content_type="text/plain")


async def handle_api_status(_request):
    return web.json_response({
        "active": state["active"],
        "ss_active": state["ss_active"],
        "mic_mode": state["mic_mode"],
        "glitch": state["glitch"],
        "glitch_level": state["glitch_level"],
        "glitch_mix": state["glitch_mix"],
        "glitch_strobe": state["glitch_strobe"],
        "speaking": telemetry["speaking"],
        "rms": telemetry["rms"],
    })


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_get("/api/status", handle_api_status)
    runner = web.AppRunner(app)
    await runner.setup()

    candidates = [
        (WEB_HOST, WEB_PORT),
        ("127.0.0.1", WEB_PORT),
        ("0.0.0.0", 41927),
        ("127.0.0.1", 41927),
    ]
    seen = set()
    for host, port in candidates:
        if (host, port) in seen:
            continue
        seen.add((host, port))
        try:
            site = web.TCPSite(runner, host, port)
            await site.start()
            return
        except OSError:
            continue


# ==========================================
# FFMPEG / FFPROBE & IMAGE -> 10MIN LOOP
# ==========================================

def _find_raw_ffmpeg() -> str | None:
    shim_dir = os.path.abspath("bin")
    shim_ff = os.path.join(shim_dir, "ffmpeg")
    for env_key in ("FFMPEG_PATH", "FFMPEG_BINARY"):
        val = os.getenv(env_key, "").strip()
        if val and os.path.abspath(val) != shim_ff and os.path.isfile(val):
            return val
    for path_part in os.environ.get("PATH", "").split(os.pathsep):
        if not path_part:
            continue
        candidate = os.path.join(path_part, "ffmpeg")
        if os.path.abspath(candidate) != shim_ff and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    if imageio_ffmpeg is not None:
        try:
            exe = imageio_ffmpeg.get_ffmpeg_exe()
            if exe and os.path.isfile(exe):
                return exe
        except Exception:
            pass
    return None


def setup_ffmpeg_binaries() -> str:
    raw_ff = _find_raw_ffmpeg()
    if not raw_ff:
        raise FileNotFoundError("ffmpeg binary not found.")

    shim_dir = os.path.abspath("bin")
    os.makedirs(shim_dir, exist_ok=True)
    ff_wrapper = os.path.join(shim_dir, "ffmpeg")
    with open(ff_wrapper, "w", encoding="utf-8") as f:
        f.write(f'#!/bin/sh\nexec "{raw_ff}" "$@"\n')
    os.chmod(ff_wrapper, os.stat(ff_wrapper).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    probe_shim = os.path.join(shim_dir, "ffprobe")
    probe_code = f"""#!{sys.executable}
import os, re, sys, json, subprocess
FFMPEG = {raw_ff!r}
DEF_W, DEF_H, DEF_FPS, DEF_DUR = {SS_WIDTH}, {SS_HEIGHT}, {SS_FPS}, {float(SS_DURATION_SEC)}
args = sys.argv[1:]
target = next((a for a in reversed(args) if not a.startswith("-") and os.path.exists(a)), None)
w, h, fps, dur = DEF_W, DEF_H, DEF_FPS, DEF_DUR
if target and FFMPEG:
    try:
        p = subprocess.run([FFMPEG, "-hide_banner", "-i", target], capture_output=True, text=True, timeout=5)
        err = (p.stderr or "") + (p.stdout or "")
        m_res = re.search(r"(\\d{{2,5}})x(\\d{{2,5}})", err)
        if m_res: w, h = int(m_res.group(1)), int(m_res.group(2))
        m_fps = re.search(r"(\\d+(?:\\.\\d+)?)\\s*fps", err)
        if m_fps: fps = float(m_fps.group(1))
        m_dur = re.search(r"Duration:\\s*(\\d+):(\\d+):(\\d+(?:\\.\\d+)?)", err)
        if m_dur: dur = int(m_dur.group(1))*3600 + int(m_dur.group(2))*60 + float(m_dur.group(3))
    except Exception:
        pass
fps_int = max(1, int(round(fps)))
streams = [{{"index": 0, "codec_type": "video", "codec_name": "h264", "width": w, "height": h, "r_frame_rate": f"{{fps_int}}/1", "duration": f"{{dur:.3f}}"}}]
sys.stdout.write(json.dumps({{"streams": streams, "format": {{"duration": f"{{dur:.3f}}"}}}}))
"""
    with open(probe_shim, "w", encoding="utf-8") as f:
        f.write(probe_code)
    os.chmod(probe_shim, os.stat(probe_shim).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    parts = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p and os.path.abspath(p) != shim_dir]
    os.environ["PATH"] = os.pathsep.join([shim_dir] + parts)
    os.environ["FFMPEG_PATH"] = raw_ff
    os.environ["FFMPEG_BINARY"] = raw_ff
    return raw_ff


async def download_image_from_url(url: str, dest_path: str = SS_IMAGE_PATH) -> str:
    if not url.startswith(("http://", "https://")):
        raise ValueError("Image URL http:// ya https:// se start hona chahiye.")
    tmp_path = dest_path + ".tmp"
    async with ClientSession() as session:
        async with session.get(url, timeout=30) as resp:
            if resp.status != 200:
                raise RuntimeError(f"Image download failed (HTTP {resp.status}).")
            data = await resp.read()
    if len(data) < 256:
        raise RuntimeError("Downloaded image empty ya invalid hai.")
    with open(tmp_path, "wb") as f:
        f.write(data)
    os.replace(tmp_path, dest_path)
    return dest_path


def _build_10min_video_from_image_sync(image_path: str, output_path: str) -> str:
    ffmpeg_bin = setup_ffmpeg_binaries()
    tmp_path = output_path + ".tmp.mp4"
    cmd = [
        ffmpeg_bin, "-y", "-loglevel", "error", "-threads", "1",
        "-loop", "1", "-framerate", str(SS_FPS), "-i", image_path,
        "-t", str(SS_TARGET_SECONDS),
        "-vf", f"scale={SS_WIDTH}:{SS_HEIGHT}:force_original_aspect_ratio=decrease,pad={SS_WIDTH}:{SS_HEIGHT}:(ow-iw)/2:(oh-ih)/2:black,format=yuv420p",
        "-an",
        "-c:v", "libx264", "-profile:v", "baseline", "-level", "3.1",
        "-preset", "veryfast", "-tune", "zerolatency",
        "-g", str(SS_FPS * 2), "-keyint_min", str(SS_FPS * 2),
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        tmp_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if res.returncode != 0 or not os.path.exists(tmp_path):
        raise RuntimeError(f"10min video encode failed: {(res.stderr or '').strip()}")
    os.replace(tmp_path, output_path)
    return output_path


async def build_10min_ss_from_url(url: str) -> str:
    img_path = await download_image_from_url(url, SS_IMAGE_PATH)
    return await asyncio.get_running_loop().run_in_executor(
        None, _build_10min_video_from_image_sync, img_path, SS_VIDEO_PATH
    )


def build_target_stream(with_ss: bool, video_path: str = SS_VIDEO_PATH) -> MediaStream:
    if with_ss and os.path.exists(video_path):
        for extra_kwargs in ({"repeat": True}, {}):
            try:
                return MediaStream(
                    video_path,
                    audio_path=ExternalMedia.AUDIO,
                    audio_parameters=AUDIO_PARAMETERS,
                    video_parameters=VIDEO_PARAMETERS,
                    **extra_kwargs,
                )
            except TypeError:
                continue
    return MediaStream(ExternalMedia.AUDIO, AUDIO_PARAMETERS)


async def _apply_target_stream(u_calls: PyTgCalls, target: int, stream: MediaStream):
    change_fn = getattr(u_calls, "change_stream", None)
    if callable(change_fn):
        try:
            await maybe_await(change_fn(target, stream))
            return
        except Exception:
            pass
    await maybe_await(u_calls.play(target, stream))


# ==========================================
# COMPATIBILITY & SESSION HELPERS
# ==========================================

async def maybe_await(result):
    if asyncio.iscoroutine(result) or asyncio.isfuture(result):
        return await result
    return result


def build_stream_frame_filter():
    try:
        sig = inspect.signature(filters.stream_frame)
        if len(list(sig.parameters.keys())) >= 2:
            return filters.stream_frame(Direction.INCOMING, Device.MICROPHONE)
        return filters.stream_frame()
    except Exception:
        return filters.stream_frame()


def extract_pcm_bytes(item) -> bytes | None:
    if isinstance(item, (bytes, bytearray, memoryview)):
        return bytes(item)
    for attr in ("frame", "data", "pcm", "buffer"):
        val = getattr(item, attr, None)
        if isinstance(val, (bytes, bytearray, memoryview)):
            return bytes(val)
    return None


async def push_audio_frame(u_calls: PyTgCalls, chat_id: int, pcm_bytes: bytes):
    try:
        return await maybe_await(u_calls.send_frame(chat_id, Device.MICROPHONE, pcm_bytes))
    except TypeError:
        pass
    try:
        return await maybe_await(u_calls.send_frame(chat_id, pcm_bytes))
    except TypeError:
        return await maybe_await(u_calls.send_frame(StreamFrames(chat_id=chat_id, frames=[pcm_bytes])))


async def leave_vc_safely(u_calls: PyTgCalls | None, chat_id: int | None):
    if u_calls is None or chat_id is None:
        return
    try:
        await maybe_await(u_calls.leave_call(chat_id))
    except Exception:
        pass


def load_saved_session() -> str:
    if OWNER_SESSION:
        return OWNER_SESSION
    env_sess = os.getenv("SESSION_STRING", "").strip()
    if env_sess:
        return env_sess
    if os.path.exists(SESSION_FILE):
        with open(SESSION_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    return ""


def save_session_string(sess: str) -> None:
    with open(SESSION_FILE, "w", encoding="utf-8") as f:
        f.write(sess.strip())


# ==========================================
# AUDIO RESET & DSP
# ==========================================

def reset_audio_effects():
    global frame_counter, mic2_echo_pos, mic2_env_state, mic3_env_gain, mic3_dj_phase
    global mic4_echo_pos, mic4_pitch_phase, mic4_ring_phase, echo1_position, echo2_position
    global glitch_pos_a, glitch_pos_b, glitch_comb_pos, glitch_phase, glitch_hold_counter, glitch_burst_counter

    for arr in (
        mic2_echo_smooth_prev, mic4_echo_smooth_prev, mic4_thin_tail,
        echo1_smooth_prev, echo2_smooth_prev, glitch_hold_sample,
        *mic4_eq_prev, *DJ10_DECK_PREV,
    ):
        arr.fill(0.0)
    for buf in (mic2_echo_buffer, mic4_echo_buffer, echo1_buffer, echo2_buffer, glitch_buf_a, glitch_buf_b, glitch_comb_buf, *DJ10_DECK_BUFFERS):
        buf.fill(0.0)
    for i in range(len(DJ10_DECK_POS)):
        DJ10_DECK_POS[i] = 0
    mic2_echo_pos = mic4_echo_pos = echo1_position = echo2_position = 0
    glitch_pos_a = glitch_pos_b = glitch_comb_pos = glitch_hold_counter = glitch_burst_counter = frame_counter = 0
    mic2_pitch_phase = mic2_env_state = mic3_dj_phase = mic4_pitch_phase = mic4_ring_phase = glitch_phase = 0.0
    mic3_env_gain = 1.0
    telemetry["speaking"] = False
    telemetry["rms"] = 0.0


def _apply_smooth_layer(dry, buf, buf_len, pos, smooth_prev, feedback, mix, alpha_echo):
    out = dry.copy()
    total = len(dry)
    offset = 0
    cur_pos = pos
    while offset < total:
        count = min(total - offset, buf_len)
        positions = (cur_pos + np.arange(count)) % buf_len
        seg = out[offset:offset + count]
        delayed = buf[positions].copy()
        smooth_tap = np.empty_like(delayed)
        for ch in range(CHANNELS):
            ps = smooth_prev[ch]
            for i in range(count):
                ps += alpha_echo * (delayed[i, ch] - ps)
                smooth_tap[i, ch] = ps
            smooth_prev[ch] = ps
        buf[positions] = np.clip(seg + (smooth_tap * feedback), -32768.0 * 16.0, 32767.0 * 16.0)
        out[offset:offset + count] = seg + (smooth_tap * mix)
        cur_pos = (cur_pos + count) % buf_len
        offset += count
    return out, cur_pos


def _glitch_tap_step(src: np.ndarray, buf: np.ndarray, buf_len: int, pos: int, fb: float, mix: float) -> tuple[np.ndarray, int]:
    n = len(src)
    out = np.empty_like(src)
    offset = 0
    cur_pos = pos
    while offset < n:
        count = min(n - offset, buf_len)
        idx = (cur_pos + np.arange(count)) % buf_len
        seg = src[offset:offset + count]
        delayed = buf[idx]
        buf[idx] = np.clip((seg * -1.0) + (delayed * fb), -32768.0 * 32.0, 32767.0 * 32.0)
        out[offset:offset + count] = seg + (delayed * mix)
        cur_pos = (cur_pos + count) % buf_len
        offset += count
    return out, cur_pos


def _next_glitch_rand(n: int) -> np.ndarray:
    global glitch_rng_state
    vals = np.empty(n, dtype=np.float32)
    s = glitch_rng_state
    for i in range(n):
        s = (1664525 * s + 1013904223) & 0xFFFFFFFF
        vals[i] = ((s >> 8) & 0xFFFFFF) / 16777216.0
    glitch_rng_state = s
    return vals


def process_glitch_array_ultra(audio: np.ndarray) -> np.ndarray:
    """Dhamakedaar VC glitch (levels 1..10): hold, tear, ring, comb, bit-crush, DC+noise, dual-tap, strobe."""
    global glitch_buf_a, glitch_buf_b, glitch_comb_buf, glitch_pos_a, glitch_pos_b, glitch_comb_pos
    global glitch_phase, glitch_hold_sample, glitch_hold_counter, glitch_burst_counter, frame_counter

    n = len(audio)
    if n == 0:
        return audio
    frame_counter += 1
    glitch_burst_counter += 1

    lvl = max(1, min(10, int(state["glitch_level"])))
    t_scale = lvl / 10.0

    hold_step = int(3 + t_scale * 84)
    drive = (7.0 + (lvl ** 1.85) * 10.5) * 3.0
    ring_mix = min(1.0, 0.28 + t_scale * 1.15)
    fb_a = min(0.996, 0.48 + t_scale * 0.51)
    fb_b = min(0.996, 0.54 + t_scale * 0.45)
    mix_a = 0.65 + t_scale * 1.35
    mix_b = 0.75 + t_scale * 1.55
    dc_amp = (4200.0 + t_scale * 42000.0) * 3.0
    drop_mod = max(1, 8 - (lvl // 2))

    # 1) Harsh sample-and-hold crush
    out = np.empty_like(audio)
    cur_hold = glitch_hold_sample.copy()
    hc = glitch_hold_counter
    for i in range(n):
        if hc <= 0:
            cur_hold = audio[i]
            hc = hold_step
        out[i] = cur_hold
        hc -= 1
    glitch_hold_sample = cur_hold
    glitch_hold_counter = hc

    # 2) Frame tear / reverse stutter (levels 3+)
    if lvl >= 3 and n >= 16:
        slice_len = max(8, min(n, int(12 + t_scale * 96)))
        for start in range(0, n - slice_len + 1, slice_len * 2):
            if ((frame_counter + start) % max(2, 11 - lvl)) == 0:
                out[start:start + slice_len] = out[start:start + slice_len][::-1]

    # 3) Dual-carrier square ring + stereo swap/invert
    t = np.arange(n, dtype=np.float32) / float(SAMPLE_RATE)
    carrier_hz = 380.0 * lvl
    phases = glitch_phase + (2.0 * np.pi * carrier_hz * t)
    glitch_phase = float((phases[-1] + (2.0 * np.pi * carrier_hz / SAMPLE_RATE)) % (2.0 * np.pi))
    sq = np.sign(np.sin(phases))[:, None]
    out = ((1.0 - ring_mix) * out) + (ring_mix * out * sq)
    out[:, 0], out[:, 1] = out[:, 1].copy(), -out[:, 0].copy()

    # 4) Metallic comb screech
    comb_len = len(glitch_comb_buf)
    comb_fb = min(0.92, 0.35 + t_scale * 0.57)
    comb_mix = 0.25 + t_scale * 0.85
    c_pos = glitch_comb_pos
    for i in range(n):
        delayed_c = glitch_comb_buf[c_pos]
        glitch_comb_buf[c_pos] = np.clip((out[i] * -0.75) + (delayed_c * comb_fb), -32768.0 * 16.0, 32767.0 * 16.0)
        out[i] = out[i] + (delayed_c * comb_mix)
        c_pos = (c_pos + 1) % comb_len
    glitch_comb_pos = c_pos

    # 5) Bit-crush quantizer (levels 4+)
    if lvl >= 4:
        bits = max(2.0, 9.5 - (t_scale * 7.0))
        step = 32768.0 / (2.0 ** bits)
        out = np.round(out / step) * step

    # 6) DC step spikes + noise crackle burst
    if frame_counter % drop_mod == 0:
        dc_sign = 1.0 if ((frame_counter // drop_mod) % 2 == 0) else -1.0
        noise = (_next_glitch_rand(n)[:, None] * 2.0 - 1.0) * (dc_amp * 0.55)
        out = out + (dc_sign * dc_amp) + noise

    # 7) Dual-tap feedback overload
    out, glitch_pos_a = _glitch_tap_step(out, glitch_buf_a, GLITCH_ECHO_A, glitch_pos_a, fb_a, mix_a)
    out, glitch_pos_b = _glitch_tap_step(out, glitch_buf_b, GLITCH_ECHO_B, glitch_pos_b, fb_b, mix_b)

    # 8) Strobe cut-out / rail slam (levels 7+)
    if state["glitch_strobe"] and lvl >= 7:
        period = max(6, 22 - lvl)
        phase_in_period = glitch_burst_counter % period
        if phase_in_period == 0:
            out = out * 0.05
        elif phase_in_period == 1:
            out = np.sign(out + 1e-3) * 32767.0

    # 9) Extreme drive + hard clip
    out = out * drive
    if lvl >= 5:
        out = np.clip(out, -32768.0, 32767.0)
    else:
        out = np.tanh(out / 22000.0) * 32767.0
    return np.nan_to_num(out, nan=0.0, posinf=32767.0, neginf=-32768.0)


def process_mic4_audio(audio: np.ndarray, rms: float) -> np.ndarray:
    global mic4_echo_buffer, mic4_echo_smooth_prev, mic4_echo_pos, mic4_eq_prev, mic4_pitch_phase, mic4_ring_phase, mic4_thin_tail
    n = len(audio)
    if n == 0:
        return audio
    ng = float(MIC4_PRESET["noisegate_level"])
    if ng > 0.0 and rms < (ng * 220.0):
        return np.zeros((n, CHANNELS), dtype=np.float32)

    ratio = max(0.65, min(1.95, float(MIC4_PRESET.get("thin_shift_ratio", 1.44))))
    combined = np.vstack((mic4_thin_tail, audio))
    tail_len = len(mic4_thin_tail)
    src_pos = np.clip(tail_len + np.arange(n, dtype=np.float32) * ratio, 0.0, float(len(combined) - 1) - 1e-3)
    idx0 = np.floor(src_pos).astype(np.int32)
    idx1 = np.minimum(idx0 + 1, len(combined) - 1)
    frac = (src_pos - idx0)[:, None]
    x = (combined[idx0] * (1.0 - frac)) + (combined[idx1] * frac)
    mic4_thin_tail = combined[-tail_len:].copy()

    t_arr = np.arange(n, dtype=np.float32) / float(SAMPLE_RATE)
    shift_hz = max(60.0, min(850.0, 220.0 * float(2.0 ** (float(MIC4_PRESET.get("pitch_semitones", 12.5)) / 12.0))))
    phases = mic4_pitch_phase + (2.0 * np.pi * shift_hz * t_arr)
    x = (0.60 * x) + (0.40 * x * np.sin(phases)[:, None])
    mic4_pitch_phase = float((phases[-1] + (2.0 * np.pi * shift_hz / SAMPLE_RATE)) % (2.0 * np.pi))

    eq_map = MIC4_PRESET["eq_db"]
    eq_keys = ("35Hz", "70Hz", "140Hz", "280Hz", "560Hz", "1100Hz", "2200Hz", "4500Hz", "9000Hz", "14000Hz")
    alphas = [1.0 - np.exp(-2.0 * np.pi * f / SAMPLE_RATE) for f in MIC4_EQ_FREQS]
    bands = [np.empty_like(x) for _ in range(len(MIC4_EQ_FREQS))]
    for ch in range(CHANNELS):
        ps = [pv[ch] for pv in mic4_eq_prev]
        for i in range(n):
            s = x[i, ch]
            for b in range(len(alphas)):
                ps[b] += alphas[b] * (s - ps[b])
                bands[b][i, ch] = ps[b]
        for b in range(len(alphas)):
            mic4_eq_prev[b][ch] = ps[b]

    eq_out = x.copy()
    for idx, k in enumerate(eq_keys):
        db = float(eq_map.get(k, 0.0))
        gain_delta = min(36.0, (10.0 ** (db / 20.0)) - 1.0)
        band_sig = bands[idx] * 0.25 if idx < 3 else ((bands[idx] - bands[idx - 2]) * (1.0 + 0.16 * float(MIC4_PRESET["teekhi_bite"])) if idx < 7 else (x - bands[idx]) * float(MIC4_PRESET["air_sparkle"]))
        eq_out = eq_out + (band_sig * gain_delta * 0.70)

    ring_hz = float(MIC4_PRESET["ring_hz"])
    ring_mix = float(MIC4_PRESET["ring_mix"])
    if ring_mix > 0.0:
        r_phases = mic4_ring_phase + (2.0 * np.pi * ring_hz * t_arr)
        eq_out = ((1.0 - ring_mix) * eq_out) + (ring_mix * (eq_out * np.sin(r_phases)[:, None]) * 2.4)
        mic4_ring_phase = float((r_phases[-1] + (2.0 * np.pi * ring_hz / SAMPLE_RATE)) % (2.0 * np.pi))

    eq_drive = max(1.0, float(MIC4_PRESET["eq_drive"]))
    hard_mix = max(0.0, min(1.0, float(MIC4_PRESET["hard_clip_mix"])))
    eq_out = ((1.0 - hard_mix) * (np.tanh((eq_out / 5200.0) * (1.25 * eq_drive)) * 32767.0)) + (hard_mix * np.clip(eq_out * (eq_drive * 0.55), -32768.0, 32767.0))

    x = eq_out * max(0.0, float(MIC4_PRESET["boost_level"])) * max(0.0, float(MIC4_PRESET["loud_level"]))
    if float(MIC4_PRESET["echo_level"]) > 0.0:
        alpha_echo = 1.0 - np.exp(-2.0 * np.pi * SMOOTH_ECHO_CUTOFF / SAMPLE_RATE)
        x, mic4_echo_pos = _apply_smooth_layer(x, mic4_echo_buffer, MIC4_ECHO_SAMPLES, mic4_echo_pos, mic4_echo_smooth_prev, min(0.95, float(MIC4_PRESET["echo_level"]) * 0.32), float(MIC4_PRESET["echo_level"]) * 0.52, alpha_echo)
    if MIC4_PRESET["limiter"]:
        x = np.tanh(x / 32000.0) * 32750.0
    return np.clip(x, -32768.0, 32767.0)


def process_mic2_audio(audio: np.ndarray, rms: float) -> np.ndarray:
    global mic2_echo_pos, mic2_env_state
    n = len(audio)
    if n == 0:
        return audio
    if float(MIC2_PRESET["noise_gate"]) > 0.0 and rms < (float(MIC2_PRESET["noise_gate"]) * 180.0):
        return np.zeros((n, CHANNELS), dtype=np.float32)

    pre_drive = (1.0 + (MIC2_PRESET["gain_db"] * 0.05) + (MIC2_PRESET["loudness_trim"] * 0.09)) * max(0.1, float(MIC2_PRESET["gain_drive"])) * max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["loudness_mult"])) * max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["boost_mult"]))
    x = audio * pre_drive
    dist_ratio = MIC2_PRESET["distortion"] / 100.0
    if dist_ratio > 0.0:
        x = ((1.0 - 0.55 * dist_ratio) * (np.tanh((x / 32767.0) * (1.8 + 2.8 * dist_ratio)) * 32767.0)) + ((0.55 * dist_ratio) * np.clip(x * (1.2 + 1.8 * dist_ratio), -32768.0, 32767.0))
    if MIC2_PRESET["echo_enabled"]:
        alpha_m2_echo = 1.0 - np.exp(-2.0 * np.pi * SMOOTH_ECHO_CUTOFF / SAMPLE_RATE)
        x, mic2_echo_pos = _apply_smooth_layer(x, mic2_echo_buffer, MIC2_ECHO_SAMPLES, mic2_echo_pos, mic2_echo_smooth_prev, float(MIC2_PRESET["echo_fb"]), float(MIC2_PRESET["echo_mix"]), alpha_m2_echo)
    if MIC2_PRESET["compressor_limiter"]:
        peak_abs = float(np.max(np.abs(x))) if n > 0 else 0.0
        mic2_env_state = (18000.0 + (peak_abs - 18000.0) * 0.25) / max(1.0, peak_abs) if peak_abs > 18000.0 else (mic2_env_state * 0.85 + 0.15)
        x = x * mic2_env_state
    return np.clip(x, -32768.0, 32767.0)


def process_mic3_audio(audio: np.ndarray) -> np.ndarray:
    n = len(audio)
    if n == 0:
        return audio
    dj1 = np.tanh((audio * float(10.0 ** (MIC3_PRESET["base_mic_gain_db"] / 20.0)) * MIC3_PRESET["khatarnak_drive_mult"]) / 11000.0) * 32500.0
    alpha_dj = 1.0 - np.exp(-2.0 * np.pi * 3800.0 / SAMPLE_RATE)
    stack_mix = dj1.copy()
    for idx in range(len(DJ10_DECK_BUFFERS)):
        w = MIC3_PRESET["dj10_deck_mix"] * (0.95 ** idx)
        tap_out, new_pos = _apply_smooth_layer(dj1, DJ10_DECK_BUFFERS[idx], len(DJ10_DECK_BUFFERS[idx]), DJ10_DECK_POS[idx], DJ10_DECK_PREV[idx], MIC3_PRESET["dj10_echo_fb"], MIC3_PRESET["dj10_echo_mix"] * w, alpha_dj)
        DJ10_DECK_POS[idx] = new_pos
        stack_mix = stack_mix + (tap_out * w)
    x = stack_mix * float(max(MIN_MIC3_LOUD_MULT, min(MAX_MIC3_LOUD_MULT, state["mic3_loud"]))) * float(max(MIN_MIC3_UNLIMITED_MULT, state["mic3_boost"]))
    if MIC3_PRESET["limiter"]:
        x = np.tanh(x / 32000.0) * 32750.0
    return np.clip(x, -32768.0, 32767.0)


def process_audio(raw_audio: bytes) -> bytes:
    global echo1_position, echo2_position
    samples = np.frombuffer(raw_audio, dtype=np.int16)
    usable = len(samples) - (len(samples) % CHANNELS)
    if usable == 0:
        return raw_audio
    audio = samples[:usable].astype(np.float32).reshape(-1, CHANNELS)
    n = len(audio)
    rms = float(np.sqrt(np.mean(audio ** 2) + 1e-6))
    now = time.time()
    telemetry["last_frame_ts"] = now
    telemetry["rms"] = round(rms, 2)
    telemetry["speaking"] = (rms >= VOICE_ACTIVE_THRESHOLD_RMS) or ((now - telemetry["last_voice_ts"]) <= VOICE_HOLD_SECONDS)
    if rms >= VOICE_ACTIVE_THRESHOLD_RMS:
        telemetry["last_voice_ts"] = now

    if state["mic4"]:
        mic_out = process_mic4_audio(audio, rms)
    elif state["mic3"]:
        mic_out = process_mic3_audio(audio)
    elif state["mic2"]:
        mic_out = process_mic2_audio(audio, rms)
    else:
        gate_floor = float(max(MIN_GATE_RMS, min(MAX_GATE_RMS, state["gate_rms"])))
        if state["noise_gate"] and rms < gate_floor and not state["glitch"]:
            return np.zeros((n, CHANNELS), dtype=np.int16).tobytes()
        db_mult = 10.0 ** (max(MIN_LOUD_DB, min(MAX_LOUD_DB, state["loud_db"])) / 20.0)
        mic_out = audio * (state["volume"] / 100.0) * state["loudness"] * state["boost"] * db_mult * DEFAULT_SHARP_BULAND_MULT
        if state["echo"]:
            alpha_echo = 1.0 - np.exp(-2.0 * np.pi * SMOOTH_ECHO_CUTOFF / SAMPLE_RATE)
            mic_out, echo1_position = _apply_smooth_layer(mic_out, echo1_buffer, ECHO1_SAMPLES, echo1_position, echo1_smooth_prev, 0.24, 0.30, alpha_echo)
            if state["echo_level"] >= 2:
                mic_out, echo2_position = _apply_smooth_layer(mic_out, echo2_buffer, ECHO2_SAMPLES, echo2_position, echo2_smooth_prev, 0.22, 0.26, alpha_echo)
        if state["softsaturation"]:
            drive = {1: 1.25, 2: 1.55, 3: 1.90, 4: 2.30, 5: 2.80}[state["sat_level"]]
            mic_out = (np.tanh((mic_out / 32767.0) * drive) / np.tanh(drive)) * 32767.0

    # Independent Dhamakedaar Glitch overlay on top of ANY active mic
    if state["glitch"]:
        glitch_out = process_glitch_array_ultra(mic_out if rms >= 50.0 else (mic_out + 2400.0))
        lvl = max(1, min(10, int(state["glitch_level"])))
        mix = max(0.0, min(2.0, float(state["glitch_mix"])))
        keep = max(0.05, 1.0 - (lvl * 0.085))
        final_out = (mic_out * keep) + (glitch_out * mix)
        final_out = np.clip(final_out, -32768.0, 32767.0) if lvl >= 6 else (np.tanh(final_out / 22000.0) * 32767.0)
        final_out = np.nan_to_num(final_out, nan=0.0, posinf=32767.0, neginf=-32768.0)
        return np.clip(final_out, -32768.0, 32767.0).astype(np.int16).tobytes()

    return np.clip(mic_out, -32768.0, 32767.0).astype(np.int16).tobytes()


# ==========================================
# USERBOT VC & COMMAND HANDLERS
# ==========================================

def _set_mic_mode(mode: str):
    state["mic_mode"] = mode
    state["mic2"] = (mode == "mic2")
    state["mic3"] = (mode == "mic3")
    state["mic4"] = (mode == "mic4")


async def attach_user_handlers(u_client: TelegramClient, u_calls: PyTgCalls):
    global _handlers_attached
    if _handlers_attached:
        return
    _handlers_attached = True

    @u_calls.on_update(build_stream_frame_filter())
    async def audio_handler(_: PyTgCalls, update):
        global frame_counter
        if not state["active"]:
            return
        update_chat_id = getattr(update, "chat_id", None)
        if update_chat_id is not None and update_chat_id != state["source"]:
            return
        target = state["target"]
        if target is None:
            return
        frames = getattr(update, "frames", None)
        if frames is None and isinstance(update, (bytes, bytearray, memoryview)):
            frames = [bytes(update)]
        elif not frames:
            single = extract_pcm_bytes(update)
            frames = [single] if single else []
        async with audio_lock:
            try:
                for item in frames:
                    raw_pcm = extract_pcm_bytes(item)
                    if raw_pcm:
                        await push_audio_frame(u_calls, target, process_audio(raw_pcm))
                        frame_counter += 1
            except Exception:
                log.exception("Audio frame processing failed")

    # Mic switches
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.(?:core|mic1)$"))
    async def core_handler(event):
        _set_mic_mode("core")
        await event.reply("Mic Mode: `RURAL CORE`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2(?:\s+(on|off))?$"))
    async def mic2_handler(event):
        v = event.pattern_match.group(1)
        _set_mic_mode("mic2" if v != "off" else "core")
        await event.reply(f"Mic Mode: `{state['mic_mode'].upper()}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3(?:\s+(on|off))?$"))
    async def mic3_handler(event):
        v = event.pattern_match.group(1)
        _set_mic_mode("mic3" if v != "off" else "core")
        await event.reply(f"Mic Mode: `{state['mic_mode'].upper()}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4(?:\s+(on|off))?$"))
    async def mic4_handler(event):
        v = event.pattern_match.group(1)
        _set_mic_mode("mic4" if v != "off" else "core")
        await event.reply(f"Mic Mode: `{state['mic_mode'].upper()}`")

    # Independent Glitch overlay commands
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.glitch(?:\s+(on|off|10|[1-9]))?$"))
    async def glitch_handler(event):
        arg = event.pattern_match.group(1)
        if arg == "off":
            state["glitch"] = False
        elif arg == "on":
            state["glitch"] = True
        elif arg:
            state["glitch_level"] = int(arg)
            state["glitch"] = True
        await event.reply(
            f"Glitch: `{'ON' if state['glitch'] else 'OFF'}` • Level `{state['glitch_level']}/10` • Mic: `{state['mic_mode'].upper()}`"
        )

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.glitchmix(?:\s+(\d+(?:\.\d+)?))?$"))
    async def glitchmix_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["glitch_mix"] = max(0.0, min(2.0, float(v)))
        await event.reply(f"Glitch Mix: `{state['glitch_mix']:.2f}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.glitchstrobe(?:\s+(on|off))?$"))
    async def glitchstrobe_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["glitch_strobe"] = (v == "on")
        await event.reply(f"Glitch Strobe: `{'ON' if state['glitch_strobe'] else 'OFF'}`")

    # Limiters & tuning
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.limiter(2|3|4)\s+(on|off)$"))
    async def limiter_handler(event):
        idx, val = event.pattern_match.group(1), (event.pattern_match.group(2) == "on")
        if idx == "2":
            MIC2_PRESET["compressor_limiter"] = val
        elif idx == "3":
            MIC3_PRESET["limiter"] = val
        else:
            MIC4_PRESET["limiter"] = val
        await event.reply(f"Limiter{idx}: `{'ON' if val else 'OFF'}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2(loud|boost|punch|gain|pitch)\s+(-?\d+(?:\.\d+)?)$"))
    async def mic2_tune_handler(event):
        k, v = event.pattern_match.group(1), float(event.pattern_match.group(2))
        mapping = {"loud": "loudness_mult", "boost": "boost_mult", "punch": "punch_mult", "gain": "gain_db", "pitch": "pitch_semitones"}
        MIC2_PRESET[mapping[k]] = v
        await event.reply(f"MIC2 {k}: `{v}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3(loud|boost|drive)\s+(\d+(?:\.\d+)?)$"))
    async def mic3_tune_handler(event):
        k, v = event.pattern_match.group(1), float(event.pattern_match.group(2))
        if k == "loud":
            state["mic3_loud"] = v
        elif k == "boost":
            state["mic3_boost"] = v
        else:
            MIC3_PRESET["khatarnak_drive_mult"] = v
        await event.reply(f"MIC3 {k}: `{v}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4(loud|boost|bite|pitch|echo)\s+(-?\d+(?:\.\d+)?)$"))
    async def mic4_tune_handler(event):
        k, v = event.pattern_match.group(1), float(event.pattern_match.group(2))
        mapping = {"loud": "loud_level", "boost": "boost_level", "bite": "teekhi_bite", "pitch": "pitch_semitones", "echo": "echo_level"}
        MIC4_PRESET[mapping[k]] = v
        await event.reply(f"MIC4 {k}: `{v}`")

    # Screenshare (10-min image URL loop) + Audio Relay
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.ss(?:\s+(on|off))?(?:\s+(\S+))?$"))
    async def ss_handler(event):
        arg = event.pattern_match.group(1)
        url = (event.pattern_match.group(2) or state["ss_url"] or "").strip()
        if not arg:
            await event.reply(f"SS: `{'ON' if state['ss_active'] else 'OFF'}`")
            return
        if not state["active"] or state["target"] is None:
            await event.reply("Pehle `.forward <target> <source>` chalao.")
            return
        target, source = state["target"], state["source"]
        if arg == "off":
            async with audio_lock:
                await _apply_target_stream(u_calls, target, build_target_stream(with_ss=False))
                for cid in (target, source):
                    if cid is not None:
                        try:
                            await maybe_await(u_calls.record(cid, RecordStream(True, AUDIO_PARAMETERS)))
                        except Exception:
                            pass
            state["ss_active"] = False
            await event.reply("SS OFF")
            return
        if not url:
            await event.reply("Image URL do: `.ss on https://.../img.jpg`")
            return
        msg = await event.reply("Image se 10-min loop video bana raha hoon...")
        try:
            video_path = await build_10min_ss_from_url(url)
            state["ss_url"] = url
            async with audio_lock:
                await _apply_target_stream(u_calls, target, build_target_stream(with_ss=True, video_path=video_path))
                for cid in (target, source):
                    if cid is not None:
                        try:
                            await maybe_await(u_calls.record(cid, RecordStream(True, AUDIO_PARAMETERS)))
                        except Exception:
                            pass
            state["ss_active"] = True
            await msg.edit(f"SS ON (10-min loop + `{state['mic_mode'].upper()}` + Glitch `{'ON' if state['glitch'] else 'OFF'}`)")
        except Exception as err:
            await msg.edit(f"SS failed: `{err}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.status$"))
    async def status_handler(event):
        await event.reply(
            f"RURAL VC • `{'LIVE' if state['active'] else 'STANDBY'}` • Mic `{state['mic_mode'].upper()}` • "
            f"Glitch `{'ON' if state['glitch'] else 'OFF'}` L{state['glitch_level']}/10 (mix {state['glitch_mix']:.2f}, strobe {'ON' if state['glitch_strobe'] else 'OFF'}) • "
            f"SS `{'ON' if state['ss_active'] else 'OFF'}`"
        )

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.forward\s+(-?\d+)\s+(-?\d+)$"))
    async def forward_handler(event):
        if state["active"]:
            await event.reply("Already running.")
            return
        target, source = int(event.pattern_match.group(1)), int(event.pattern_match.group(2))
        if target == source:
            await event.reply("Invalid IDs.")
            return
        msg = await event.reply("Connecting...")
        try:
            reset_audio_effects()
            await maybe_await(u_calls.play(target, build_target_stream(with_ss=False)))
            await maybe_await(u_calls.record(target, RecordStream(True, AUDIO_PARAMETERS)))
            await maybe_await(u_calls.play(source, MediaStream(ExternalMedia.AUDIO, AUDIO_PARAMETERS)))
            await maybe_await(u_calls.record(source, RecordStream(True, AUDIO_PARAMETERS)))
            state["source"], state["target"], state["active"], state["ss_active"] = source, target, True, False
            await msg.edit(f"Connected • Mic `{state['mic_mode'].upper()}` • Glitch L{state['glitch_level']}/10")
        except Exception:
            state["active"] = False
            await leave_vc_safely(u_calls, source)
            await leave_vc_safely(u_calls, target)
            await msg.edit("Connection failed.")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.stopforward$"))
    async def stop_handler(event):
        if not state["active"]:
            await event.reply("Inactive.")
            return
        source, target = state["source"], state["target"]
        state["active"], state["ss_active"] = False, False
        async with audio_lock:
            await leave_vc_safely(u_calls, source)
            await leave_vc_safely(u_calls, target)
        state["source"], state["target"] = None, None
        reset_audio_effects()
        await event.reply("Disconnected.")


# ==========================================
# SESSION & BOT HANDLERS
# ==========================================

async def start_userbot_from_session(session_str: str) -> tuple[bool, str]:
    global user_client, calls
    session_str = (session_str or "").strip()
    if not session_str:
        return False, "Empty session."
    async with user_lock:
        state["active"] = state["ss_active"] = False
        state["source"] = state["target"] = None
        reset_audio_effects()
        if user_client is None:
            u_client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
            try:
                await u_client.connect()
                if not await u_client.is_user_authorized():
                    await u_client.disconnect()
                    return False, "Unauthorized session."
                u_calls = PyTgCalls(u_client)
                await attach_user_handlers(u_client, u_calls)
                await maybe_await(u_calls.start())
                save_session_string(session_str)
                user_client, calls = u_client, u_calls
                me = await u_client.get_me()
                return True, f"Ready (`{me.id}`)"
            except Exception as err:
                try:
                    await u_client.disconnect()
                except Exception:
                    pass
                return False, str(err)
        return True, "Ready."


@bot.on(events.NewMessage(pattern=r"^/start$"))
async def bot_start_handler(event):
    await event.reply(f"RURAL VC Bot ready • {current_date_label()}")


@bot.on(events.NewMessage(pattern=r"^/session(?:\s+(.+))?$"))
async def bot_session_handler(event):
    sess = (event.pattern_match.group(1) or "").strip()
    if not sess:
        await event.reply("Usage: `/session <string>`")
        return
    ok, info = await start_userbot_from_session(sess)
    await event.reply(f"{'OK' if ok else 'Error'}: {info}")


@bot.on(events.NewMessage(pattern=r"^/login$"))
async def bot_login_handler(event):
    login_states[event.chat_id] = {"step": "phone"}
    await event.reply("Phone number:")


@bot.on(events.NewMessage())
async def bot_login_flow_handler(event):
    if event.raw_text.startswith("/"):
        return
    chat_id = event.chat_id
    flow = login_states.get(chat_id)
    if not flow:
        return
    text = event.raw_text.strip()
    step = flow.get("step")
    if step == "phone":
        temp_client = TelegramClient(StringSession(), API_ID, API_HASH)
        try:
            await temp_client.connect()
            sent = await temp_client.send_code_request(text)
            flow.update({"client": temp_client, "phone": text, "phone_code_hash": sent.phone_code_hash, "step": "code"})
            await event.reply("OTP:")
        except Exception as err:
            try:
                await temp_client.disconnect()
            except Exception:
                pass
            login_states.pop(chat_id, None)
            await event.reply(f"Error: `{err}`")
    elif step == "code":
        temp_client = flow["client"]
        try:
            await temp_client.sign_in(phone=flow["phone"], code=text.replace(" ", ""), phone_code_hash=flow["phone_code_hash"])
        except SessionPasswordNeededError:
            flow["step"] = "password"
            await event.reply("2FA Password:")
            return
        except PhoneCodeInvalidError:
            await event.reply("Invalid OTP.")
            return
        except Exception as err:
            login_states.pop(chat_id, None)
            await event.reply(f"Error: `{err}`")
            return
        await _finalize_bot_login(event, chat_id, temp_client)
    elif step == "password":
        temp_client = flow["client"]
        try:
            await temp_client.sign_in(password=text)
        except Exception as err:
            login_states.pop(chat_id, None)
            await event.reply(f"Error: `{err}`")
            return
        await _finalize_bot_login(event, chat_id, temp_client)


async def _finalize_bot_login(event, chat_id: int, temp_client: TelegramClient):
    login_states.pop(chat_id, None)
    session_str = temp_client.session.save()
    try:
        await temp_client.disconnect()
    except Exception:
        pass
    save_session_string(session_str)
    ok, info = await start_userbot_from_session(session_str)
    await event.reply(f"{'Logged in' if ok else 'Failed'}: {info}")


# ==========================================
# MAIN ENTRYPOINT
# ==========================================

async def main():
    setup_ffmpeg_binaries()
    await start_web_server()
    await bot.start(bot_token=BOT_TOKEN)
    saved_session = load_saved_session()
    if saved_session:
        await start_userbot_from_session(saved_session)
    await bot.run_until_disconnected()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("Stopped.")
