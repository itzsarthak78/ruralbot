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
SS_TARGET_SECONDS = int(os.getenv("SS_TARGET_SECONDS", "600"))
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

MIN_MIC2_1KHZ_DB = -24.0
MAX_MIC2_1KHZ_DB = 36.0
MIN_MIC2_8KHZ_DB = -24.0
MAX_MIC2_8KHZ_DB = 36.0
MIN_MIC2_UNLIMITED_MULT = 0.1
MIC2_ECHO_DELAY_MS = 110

SHARED_PARAM_DEFAULTS = {
    "gain_db": 42.0,
    "gain_drive": 240.0,
    "sub_crush_db": 4.5,
    "treble_edge_db": 16.5,
    "bass_eq_db": 14.0,
    "loudness_trim": 18.0,
    "loudness_mult": 1.6,
    "punch_mult": 1.8,
    "boost_mult": 2.2,
    "pitch_semitones": 0.0,
    "shrill_mult": 1.45,
    "bhari_mult": 1.40,
    "mota_mult": 1.55,
    "echo_enabled": True,
    "echo_mix": 0.10,
    "echo_fb": 0.06,
    "saturation_drive": 1.50,
    "distortion": 60.0,
    "noise_gate": 0.00,
    "noise_reduction": 75.00,
    "mid_1khz_eq_db": 26.0,
    "presence_eq_db": 28.0,
    "treble_eq_db": 24.0,
    "treble_8khz_eq_db": 28.0,
}

CORE_PRESET = {
    "limiter": False,
    **SHARED_PARAM_DEFAULTS,
}

MIC2_PRESET = {
    "compressor_limiter": False,
    **SHARED_PARAM_DEFAULTS,
}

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
        "100Hz": 8.0,
        "200Hz": 8.5,
        "500Hz": 5.5,
        "1kHz": 7.5,
        "2kHz": 9.0,
        "4kHz": 10.5,
        "8kHz": 8.5,
    },
    "khatarnak_drive_mult": 6.50,
    "khatarnak_bass_punch": 7.20,
    "khatarnak_presence_bite": 7.00,
    "khatarnak_treble_edge": 7.20,
    "dj10_deck_mix": 0.65,
    "dj10_echo_mix": 0.35,
    "dj10_echo_fb": 0.25,
    **SHARED_PARAM_DEFAULTS,
}

MIC4_ECHO_DELAY_MS = 90
MIC4_EQ_FREQS = (35.0, 70.0, 140.0, 280.0, 560.0, 1100.0, 2200.0, 4500.0, 9000.0, 14000.0)
MIC4_PRESET = {
    "limiter": False,
    "boost_level": 3.5,
    "loud_level": 4.8,
    "shrill_level": 7.2,
    "mota_level": 6.2,
    "bhari_level": 4.8,
    "echo_level": 0.16,
    "noisegate_level": 0.0,
    "pitch_semitones": 0.0,
    "thin_shift_ratio": 1.0,
    "air_sparkle": 1.25,
    "teekhi_bite": 1.85,
    "ring_hz": 2650.0,
    "ring_mix": 0.05,
    "hard_clip_mix": 0.28,
    "eq_db": {
        "35Hz": 2.5,
        "70Hz": 7.0,
        "140Hz": 10.0,
        "280Hz": 11.0,
        "560Hz": 9.0,
        "1100Hz": 9.5,
        "2200Hz": 12.0,
        "4500Hz": 13.0,
        "9000Hz": 9.0,
        "14000Hz": 4.5,
    },
    "eq_drive": 7.0,
    **SHARED_PARAM_DEFAULTS,
}

MIC5_PRESET = {
    "limiter": False,
    "vol_mult": 10.0,
    "exciter_drive": 2.0,
    "asym_pos": 1.22,
    "asym_neg": 0.96,
    "vc_front": True,
    "exciter": True,
    **SHARED_PARAM_DEFAULTS,
    "echo_enabled": False,
    "echo_mix": 0.0,
    "echo_fb": 0.0,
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
    "mic_mode": "core",  # "core" | "mic2" | "mic3" | "mic4" | "mic5"
    "mic2": False,
    "mic3": False,
    "mic4": False,
    "mic5": False,
    "glitch": False,
    "glitch_level": 7,
    "glitch_mix": 0.85,
    "glitch_strobe": False,
    "glitch_sharp": 1.35,
    "vc_front": True,
    "exciter": True,
    "fight_stack": True,
    "fight_bite": 1.35,
    "fight_fold": 0.18,
    "fight_width": 0.25,
    "god_stack": False,
    "god_air": 1.45,
    "god_comb": 0.14,
    "god_slap": 0.16,
    "god_drive": 1.55,
    "doom_stack": False,
    "doom_growl": 0.25,
    "doom_screech": 0.25,
    "doom_pump": 1.20,
    "doom_shred": 1.5,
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

# DSP buffers
mic2_echo_smooth_prev = np.zeros(CHANNELS, dtype=np.float32)
MIC2_ECHO_SAMPLES = max(1, int(SAMPLE_RATE * MIC2_ECHO_DELAY_MS / 1000))
mic2_echo_buffer = np.zeros((MIC2_ECHO_SAMPLES, CHANNELS), dtype=np.float32)
mic2_echo_pos = 0
mic2_env_state = 0.0
mic2_edge_lp_prev = np.zeros(CHANNELS, dtype=np.float32)

DJ10_DECK_BUFFERS = [np.zeros((max(1, int(SAMPLE_RATE * ms / 1000)), CHANNELS), dtype=np.float32) for ms in DJ10_DELAYS_MS]
DJ10_DECK_PREV = [np.zeros(CHANNELS, dtype=np.float32) for _ in DJ10_DELAYS_MS]
DJ10_DECK_POS = [0 for _ in DJ10_DELAYS_MS]

MIC4_ECHO_SAMPLES = max(1, int(SAMPLE_RATE * MIC4_ECHO_DELAY_MS / 1000))
mic4_echo_buffer = np.zeros((MIC4_ECHO_SAMPLES, CHANNELS), dtype=np.float32)
mic4_echo_smooth_prev = np.zeros(CHANNELS, dtype=np.float32)
mic4_echo_pos = 0
mic4_eq_prev = [np.zeros(CHANNELS, dtype=np.float32) for _ in MIC4_EQ_FREQS]
mic4_pitch_phase = 0.0
mic4_ring_phase = 0.0
mic4_thin_tail = np.zeros((64, CHANNELS), dtype=np.float32)

vc_front_mid_prev = np.zeros(CHANNELS, dtype=np.float32)
vc_front_hi_prev = np.zeros(CHANNELS, dtype=np.float32)
vc_front_env = [1.0]
exciter_lp_prev = np.zeros(CHANNELS, dtype=np.float32)

fight_env_prev = np.zeros(CHANNELS, dtype=np.float32)
fight_wide_buf = np.zeros((48, CHANNELS), dtype=np.float32)
fight_wide_pos = 0

god_shelf_lp_prev = np.zeros(CHANNELS, dtype=np.float32)
god_comb_buf = np.zeros((24, CHANNELS), dtype=np.float32)
god_comb_pos = 0
god_slap_buf = np.zeros((max(1, int(SAMPLE_RATE * 0.024)), CHANNELS), dtype=np.float32)
god_slap_pos = 0

doom_lp_prev = np.zeros(CHANNELS, dtype=np.float32)
doom_phase = 0.0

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
glitch_comb_buf = np.zeros((16, CHANNELS), dtype=np.float32)
glitch_pos_a = 0
glitch_pos_b = 0
glitch_comb_pos = 0
glitch_phase = 0.0
glitch_lp_prev = np.zeros(CHANNELS, dtype=np.float32)
glitch_hold_sample = np.zeros(CHANNELS, dtype=np.float32)
glitch_hold_counter = 0
glitch_burst_counter = 0

frame_counter = 0
audio_lock = asyncio.Lock()
user_lock = asyncio.Lock()

MIC2_PARAM_MAP = {
    "gain": "gain_db",
    "gaindrive": "gain_drive",
    "subcrush": "sub_crush_db",
    "trebleedge": "treble_edge_db",
    "bass": "bass_eq_db",
    "trim": "loudness_trim",
    "loud": "loudness_mult",
    "punch": "punch_mult",
    "boost": "boost_mult",
    "pitch": "pitch_semitones",
    "shrill": "shrill_mult",
    "bhari": "bhari_mult",
    "mota": "mota_mult",
    "_1khz": "mid_1khz_eq_db",
    "_8khz": "treble_8khz_eq_db",
    "sat": "saturation_drive",
    "dist": "distortion",
    "ng": "noise_gate",
    "nr": "noise_reduction",
}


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
        "fight_stack": state["fight_stack"],
        "god_stack": state["god_stack"],
        "doom_stack": state["doom_stack"],
        "speaking": telemetry["speaking"],
        "rms": telemetry["rms"],
    })


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_get("/api/status", handle_api_status)
    runner = web.AppRunner(app)
    await runner.setup()

    for host, port in ((WEB_HOST, WEB_PORT), ("127.0.0.1", WEB_PORT), ("0.0.0.0", 41927), ("127.0.0.1", 41927)):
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
    for attempt in (
        lambda: u_calls.send_frame(chat_id, Device.MICROPHONE, pcm_bytes),
        lambda: u_calls.send_frame(chat_id, pcm_bytes),
        lambda: u_calls.send_frame(StreamFrames(chat_id=chat_id, frames=[pcm_bytes])),
    ):
        try:
            return await maybe_await(attempt())
        except TypeError:
            continue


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
    global frame_counter, mic2_echo_pos, mic2_env_state, mic4_echo_pos, mic4_pitch_phase, mic4_ring_phase
    global echo1_position, echo2_position, glitch_pos_a, glitch_pos_b, glitch_comb_pos
    global glitch_phase, glitch_hold_counter, glitch_burst_counter
    global fight_wide_pos, god_comb_pos, god_slap_pos, doom_phase

    for arr in (
        mic2_echo_smooth_prev, mic2_edge_lp_prev, mic4_echo_smooth_prev, mic4_thin_tail,
        vc_front_mid_prev, vc_front_hi_prev, exciter_lp_prev,
        fight_env_prev, god_shelf_lp_prev, doom_lp_prev,
        echo1_smooth_prev, echo2_smooth_prev, glitch_hold_sample, glitch_lp_prev,
        *mic4_eq_prev, *DJ10_DECK_PREV,
    ):
        arr.fill(0.0)
    for buf in (
        mic2_echo_buffer, mic4_echo_buffer, echo1_buffer, echo2_buffer,
        fight_wide_buf, god_comb_buf, god_slap_buf,
        glitch_buf_a, glitch_buf_b, glitch_comb_buf, *DJ10_DECK_BUFFERS,
    ):
        buf.fill(0.0)
    for i in range(len(DJ10_DECK_POS)):
        DJ10_DECK_POS[i] = 0
    mic2_echo_pos = mic4_echo_pos = echo1_position = echo2_position = 0
    fight_wide_pos = god_comb_pos = god_slap_pos = 0
    glitch_pos_a = glitch_pos_b = glitch_comb_pos = glitch_hold_counter = glitch_burst_counter = frame_counter = 0
    mic2_env_state = mic4_pitch_phase = mic4_ring_phase = glitch_phase = doom_phase = 0.0
    vc_front_env[0] = 1.0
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


def apply_exciter_and_asym_clip(audio: np.ndarray, drive: float = 2.2, pos_mult: float = 1.25, neg_mult: float = 0.95) -> np.ndarray:
    n = len(audio)
    if n == 0:
        return audio
    alpha = 1.0 - np.exp(-2.0 * np.pi * 2400.0 / SAMPLE_RATE)
    low = np.empty_like(audio)
    for ch in range(CHANNELS):
        lp = exciter_lp_prev[ch]
        for i in range(n):
            lp += alpha * (audio[i, ch] - lp)
            low[i, ch] = lp
        exciter_lp_prev[ch] = lp
    high = audio - low
    exciter = np.tanh((high / 12000.0) * (2.5 * drive)) * 18000.0
    mixed = (low * 1.05) + high + (exciter * 0.45)
    pos = np.clip(mixed * pos_mult, 0.0, 32767.0)
    neg = np.clip(mixed * neg_mult, -32768.0, 0.0)
    return np.nan_to_num(pos + neg, nan=0.0, posinf=32767.0, neginf=-32768.0)


def pc_grade_vc_front(audio: np.ndarray) -> np.ndarray:
    n = len(audio)
    if n == 0:
        return audio
    a_mid = 1.0 - np.exp(-2.0 * np.pi * 1200.0 / SAMPLE_RATE)
    a_hi = 1.0 - np.exp(-2.0 * np.pi * 4800.0 / SAMPLE_RATE)
    low_mid = np.empty_like(audio)
    mid_hi = np.empty_like(audio)
    for ch in range(CHANNELS):
        pm, ph = vc_front_mid_prev[ch], vc_front_hi_prev[ch]
        for i in range(n):
            s = audio[i, ch]
            pm += a_mid * (s - pm)
            ph += a_hi * (s - ph)
            low_mid[i, ch] = pm
            mid_hi[i, ch] = ph
        vc_front_mid_prev[ch], vc_front_hi_prev[ch] = pm, ph
    mix = (low_mid * 0.88) + ((mid_hi - low_mid) * 2.05) + ((audio - mid_hi) * 1.35)
    peak = float(np.max(np.abs(mix)))
    target_peak = 27500.0
    if peak > 1.0:
        desired = min(2.4, target_peak / peak) if peak < target_peak else max(0.55, target_peak / peak)
    else:
        desired = 1.0
    cur = vc_front_env[0]
    cur += (0.35 if desired < cur else 0.10) * (desired - cur)
    vc_front_env[0] = cur
    out = np.tanh((mix * cur) / 26500.0) * 32740.0
    return np.nan_to_num(out, nan=0.0, posinf=32767.0, neginf=-32768.0)


def apply_fight_stack_ultra(audio: np.ndarray) -> np.ndarray:
    global fight_wide_pos
    n = len(audio)
    if n == 0:
        return audio
    bite = max(0.2, min(3.0, float(state.get("fight_bite", 1.35))))
    fold = max(0.0, min(1.0, float(state.get("fight_fold", 0.18))))
    width = max(0.0, min(1.0, float(state.get("fight_width", 0.25))))

    abs_a = np.abs(audio)
    env = np.empty_like(abs_a)
    a_atk = 1.0 - np.exp(-1.0 / (0.002 * SAMPLE_RATE))
    a_rel = 1.0 - np.exp(-1.0 / (0.045 * SAMPLE_RATE))
    for ch in range(CHANNELS):
        e = fight_env_prev[ch]
        for i in range(n):
            target = abs_a[i, ch]
            e += (a_atk if target > e else a_rel) * (target - e)
            env[i, ch] = e
        fight_env_prev[ch] = e

    x = audio * (1.0 + np.clip((abs_a - env) / 14000.0, 0.0, 1.4) * (0.65 * bite))
    if fold > 0.0:
        folded = np.sin((x / 18000.0) * (1.5 + 3.5 * fold)) * 28000.0
        x = ((1.0 - 0.45 * fold) * x) + (0.45 * fold * folded)
    if width > 0.0:
        buf_len = len(fight_wide_buf)
        pos = fight_wide_pos
        delayed = np.empty_like(x)
        for i in range(n):
            delayed[i] = fight_wide_buf[pos]
            fight_wide_buf[pos] = x[i]
            pos = (pos + 1) % buf_len
        fight_wide_pos = pos
        x[:, 0] = x[:, 0] + (delayed[:, 1] * 0.25 * width)
        x[:, 1] = x[:, 1] + (delayed[:, 0] * 0.25 * width)
    out = np.tanh((x / 26000.0) * (1.20 + 0.35 * bite)) * 32740.0
    return np.nan_to_num(out, nan=0.0, posinf=32767.0, neginf=-32768.0)


def apply_god_stack_ultra(audio: np.ndarray) -> np.ndarray:
    global god_comb_pos, god_slap_pos
    n = len(audio)
    if n == 0:
        return audio
    air = max(0.2, min(4.0, float(state.get("god_air", 1.45))))
    comb_amt = max(0.0, min(0.9, float(state.get("god_comb", 0.14))))
    slap_amt = max(0.0, min(0.85, float(state.get("god_slap", 0.16))))
    drive = max(0.5, min(5.0, float(state.get("god_drive", 1.55))))

    alpha = 1.0 - np.exp(-2.0 * np.pi * 3100.0 / SAMPLE_RATE)
    low = np.empty_like(audio)
    for ch in range(CHANNELS):
        lp = god_shelf_lp_prev[ch]
        for i in range(n):
            lp += alpha * (audio[i, ch] - lp)
            low[i, ch] = lp
        god_shelf_lp_prev[ch] = lp
    x = (low * 0.92) + ((audio - low) * air)

    if comb_amt > 0.0:
        c_len, c_pos = len(god_comb_buf), god_comb_pos
        comb_out = np.empty_like(x)
        for i in range(n):
            d = god_comb_buf[c_pos]
            god_comb_buf[c_pos] = np.clip((x[i] * 0.55) - (d * 0.30), -32768.0 * 8.0, 32767.0 * 8.0)
            comb_out[i] = x[i] + (d * comb_amt)
            c_pos = (c_pos + 1) % c_len
        god_comb_pos = c_pos
        x = comb_out

    if slap_amt > 0.0:
        s_len, s_pos = len(god_slap_buf), god_slap_pos
        slap_out = np.empty_like(x)
        for i in range(n):
            d = god_slap_buf[s_pos]
            god_slap_buf[s_pos] = np.clip(x[i], -32768.0 * 8.0, 32767.0 * 8.0)
            slap_out[i] = x[i] + (d * slap_amt)
            s_pos = (s_pos + 1) % s_len
        god_slap_pos = s_pos
        x = slap_out

    x = np.tanh((x / 22000.0) * drive) * 32767.0
    pos = np.clip(x * 1.08, 0.0, 32767.0)
    neg = np.clip(x * 0.96, -32768.0, 0.0)
    return np.nan_to_num(pos + neg, nan=0.0, posinf=32767.0, neginf=-32768.0)


def apply_doom_stack_ultra(audio: np.ndarray, rms: float = 0.0) -> np.ndarray:
    global doom_phase
    n = len(audio)
    if n == 0:
        return audio
    growl = max(0.0, min(1.0, float(state.get("doom_growl", 0.25))))
    screech = max(0.0, min(1.2, float(state.get("doom_screech", 0.25))))
    pump = max(0.5, min(3.0, float(state.get("doom_pump", 1.20))))
    shred = max(0.5, min(6.0, float(state.get("doom_shred", 1.5))))

    alpha = 1.0 - np.exp(-2.0 * np.pi * 1900.0 / SAMPLE_RATE)
    low = np.empty_like(audio)
    for ch in range(CHANNELS):
        lp = doom_lp_prev[ch]
        for i in range(n):
            lp += alpha * (audio[i, ch] - lp)
            low[i, ch] = lp
        doom_lp_prev[ch] = lp
    high = audio - low

    t = np.arange(n, dtype=np.float32) / float(SAMPLE_RATE)
    carrier_hz = 1650.0 + (shred * 300.0)
    phases = doom_phase + (2.0 * np.pi * carrier_hz * t)
    doom_phase = float((phases[-1] + (2.0 * np.pi * carrier_hz / SAMPLE_RATE)) % (2.0 * np.pi))

    rect_growl = np.abs(low) * np.sign(low + 1e-3) * 1.25
    screech_sig = (high * (1.0 + 0.45 * np.sin(phases)[:, None])) * (1.0 + screech * 0.65)
    # Mild cross-edge without canceling center RMS
    screech_sig[:, 0] = screech_sig[:, 0] + (screech_sig[:, 1] * 0.14 * screech)
    screech_sig[:, 1] = screech_sig[:, 1] + (screech_sig[:, 0] * 0.14 * screech)
    x = (low * (1.0 - growl)) + (rect_growl * growl) + screech_sig
    if rms > float(state.get("gate_rms", 550.0)) * 0.6:
        x = x * pump
    folded = np.sin((x / 14000.0) * shred) * 26000.0
    x = np.tanh((x * 0.75 + folded * 0.25) / 18500.0) * 32767.0
    return np.nan_to_num(x, nan=0.0, posinf=32767.0, neginf=-32768.0)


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
        # Positive-biased feedback prevents phase-cancellation volume drop
        buf[idx] = np.clip((seg * 0.92) + (delayed * fb), -32768.0 * 32.0, 32767.0 * 32.0)
        out[offset:offset + count] = seg + (delayed * mix)
        cur_pos = (cur_pos + count) % buf_len
        offset += count
    return out, cur_pos


def process_glitch_array_ultra(audio: np.ndarray) -> np.ndarray:
    """Loud, piercing, RMS-boosted glitch layer (never attenuates/dulls VC voice)."""
    global glitch_buf_a, glitch_buf_b, glitch_comb_buf, glitch_pos_a, glitch_pos_b, glitch_comb_pos
    global glitch_phase, glitch_lp_prev, glitch_hold_sample, glitch_hold_counter, glitch_burst_counter, frame_counter

    n = len(audio)
    if n == 0:
        return audio
    frame_counter += 1
    glitch_burst_counter += 1

    in_rms = float(np.sqrt(np.mean(audio ** 2) + 1e-6))
    lvl = max(1, min(10, int(state["glitch_level"])))
    t_scale = lvl / 10.0
    sharp = max(0.2, min(3.5, float(state.get("glitch_sharp", 1.35))))

    alpha_body = 1.0 - np.exp(-2.0 * np.pi * 420.0 / SAMPLE_RATE)
    body = np.empty_like(audio)
    for ch in range(CHANNELS):
        lp = glitch_lp_prev[ch]
        for i in range(n):
            lp += alpha_body * (audio[i, ch] - lp)
            body[i, ch] = lp
        glitch_lp_prev[ch] = lp
    edge = audio - body
    base = (body * 1.15) + (edge * (1.45 + 0.75 * sharp))

    # Sample-and-hold stutter without killing energy
    hold_step = max(2, int(2 + t_scale * 16))
    out = np.empty_like(base)
    cur_hold = glitch_hold_sample.copy()
    hc = glitch_hold_counter
    for i in range(n):
        if hc <= 0:
            cur_hold = base[i] * 1.18
            hc = hold_step
        out[i] = cur_hold
        hc -= 1
    glitch_hold_sample = cur_hold
    glitch_hold_counter = hc

    if lvl >= 3 and n >= 16:
        slice_len = max(8, min(n, int(12 + t_scale * 42)))
        for start in range(0, n - slice_len + 1, slice_len * 2):
            if ((frame_counter + start) % max(2, 10 - lvl)) == 0:
                out[start:start + slice_len] = out[start:start + slice_len][::-1]

    t = np.arange(n, dtype=np.float32) / float(SAMPLE_RATE)
    carrier_hz = 650.0 + (240.0 * lvl)
    phases = glitch_phase + (2.0 * np.pi * carrier_hz * t)
    glitch_phase = float((phases[-1] + (2.0 * np.pi * carrier_hz / SAMPLE_RATE)) % (2.0 * np.pi))
    ring_mix = min(0.45, 0.08 + t_scale * 0.30)
    out = ((1.0 - ring_mix) * out) + (ring_mix * out * (1.0 + 0.65 * np.sin(phases)[:, None]))

    comb_len = len(glitch_comb_buf)
    comb_fb = min(0.55, 0.16 + t_scale * 0.32)
    comb_mix = 0.18 + t_scale * 0.38
    c_pos = glitch_comb_pos
    for i in range(n):
        delayed_c = glitch_comb_buf[c_pos]
        glitch_comb_buf[c_pos] = np.clip((out[i] * 0.72) + (delayed_c * comb_fb), -32768.0 * 4.0, 32767.0 * 4.0)
        out[i] = out[i] + (delayed_c * comb_mix)
        c_pos = (c_pos + 1) % comb_len
    glitch_comb_pos = c_pos

    if lvl >= 4:
        bits = max(5.5, 11.5 - (t_scale * 5.0))
        step = 32768.0 / (2.0 ** bits)
        out = (0.55 * out) + (0.45 * (np.round(out / step) * step))

    out, glitch_pos_a = _glitch_tap_step(out, glitch_buf_a, GLITCH_ECHO_A, glitch_pos_a, min(0.65, 0.22 + t_scale * 0.35), 0.25 + t_scale * 0.45)
    out, glitch_pos_b = _glitch_tap_step(out, glitch_buf_b, GLITCH_ECHO_B, glitch_pos_b, min(0.65, 0.25 + t_scale * 0.32), 0.20 + t_scale * 0.40)

    # Micro-slam instead of blackout silence so AGC never ducks
    if state["glitch_strobe"] and lvl >= 8 and (glitch_burst_counter % max(8, 22 - lvl)) == 0:
        out = out * 1.45

    # Upward RMS compensation so glitch always boosts presence
    out_rms = float(np.sqrt(np.mean(out ** 2) + 1e-6))
    if in_rms > 50.0 and out_rms > 1.0:
        target_rms = in_rms * (1.25 + 0.12 * lvl)
        out = out * min(3.5, max(1.0, target_rms / out_rms))

    drive = 1.4 + (t_scale * 2.4)
    out = np.tanh((out / 21000.0) * drive) * 32767.0
    return np.nan_to_num(out, nan=0.0, posinf=32767.0, neginf=-32768.0)


def process_mic5_audio(audio: np.ndarray) -> np.ndarray:
    vol_unlimited = float(state["volume"]) * float(MIC5_PRESET["vol_mult"])
    x = np.clip(audio * vol_unlimited, -1e9, 1e9)
    if state["vc_front"] and MIC5_PRESET["vc_front"]:
        x = pc_grade_vc_front(np.clip(x, -32768.0 * 64.0, 32767.0 * 64.0))
    if state["exciter"] and MIC5_PRESET["exciter"]:
        x = apply_exciter_and_asym_clip(
            x,
            drive=float(MIC5_PRESET["exciter_drive"]),
            pos_mult=float(MIC5_PRESET["asym_pos"]),
            neg_mult=float(MIC5_PRESET["asym_neg"]),
        )
    if MIC5_PRESET["limiter"]:
        x = np.tanh(x / 32000.0) * 32750.0
    return np.nan_to_num(x, nan=0.0, posinf=32767.0, neginf=-32768.0)


def process_mic4_audio(audio: np.ndarray, rms: float) -> np.ndarray:
    global mic4_echo_buffer, mic4_echo_smooth_prev, mic4_echo_pos, mic4_eq_prev, mic4_pitch_phase, mic4_ring_phase, mic4_thin_tail
    n = len(audio)
    if n == 0:
        return audio
    ng = float(MIC4_PRESET["noisegate_level"])
    if ng > 0.0 and rms < (ng * 220.0):
        return np.zeros((n, CHANNELS), dtype=np.float32)

    ratio = max(0.85, min(1.25, float(MIC4_PRESET.get("thin_shift_ratio", 1.0))))
    if abs(ratio - 1.0) > 0.02:
        combined = np.vstack((mic4_thin_tail, audio))
        tail_len = len(mic4_thin_tail)
        src_pos = np.clip(tail_len + np.arange(n, dtype=np.float32) * ratio, 0.0, float(len(combined) - 1) - 1e-3)
        idx0 = np.floor(src_pos).astype(np.int32)
        idx1 = np.minimum(idx0 + 1, len(combined) - 1)
        frac = (src_pos - idx0)[:, None]
        x = (combined[idx0] * (1.0 - frac)) + (combined[idx1] * frac)
        mic4_thin_tail = combined[-tail_len:].copy()
    else:
        x = audio.copy()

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

    mota_factor = max(0.3, min(3.0, float(MIC4_PRESET["mota_level"]) / 6.2))
    bhari_factor = max(0.3, min(3.0, float(MIC4_PRESET["bhari_level"]) / 4.8))
    shrill_factor = max(0.3, min(3.0, float(MIC4_PRESET["shrill_level"]) / 7.2))

    eq_out = x.copy()
    for idx, k in enumerate(eq_keys):
        db = float(eq_map.get(k, 0.0))
        gain_delta = min(8.0, max(-4.0, (10.0 ** (db / 20.0)) - 1.0))
        if idx <= 4:
            band_sig = bands[idx] * (0.58 * mota_factor * bhari_factor)
        elif idx <= 7:
            band_sig = (bands[idx] - bands[idx - 2]) * (0.68 + 0.12 * float(MIC4_PRESET["teekhi_bite"]) * shrill_factor)
        else:
            band_sig = (x - bands[idx]) * (0.30 * float(MIC4_PRESET["air_sparkle"]) * shrill_factor)
        eq_out = eq_out + (band_sig * gain_delta * 0.24)

    ring_hz = max(400.0, min(4200.0, float(MIC4_PRESET["ring_hz"])))
    ring_mix = max(0.0, min(0.35, float(MIC4_PRESET["ring_mix"])))
    if ring_mix > 0.0:
        t_arr = np.arange(n, dtype=np.float32) / float(SAMPLE_RATE)
        r_phases = mic4_ring_phase + (2.0 * np.pi * ring_hz * t_arr)
        eq_out = ((1.0 - ring_mix) * eq_out) + (ring_mix * (eq_out * np.sin(r_phases)[:, None]) * 1.1)
        mic4_ring_phase = float((r_phases[-1] + (2.0 * np.pi * ring_hz / SAMPLE_RATE)) % (2.0 * np.pi))

    eq_drive = max(1.0, min(16.0, float(MIC4_PRESET["eq_drive"])))
    hard_mix = max(0.0, min(0.75, float(MIC4_PRESET["hard_clip_mix"])))
    soft_v = np.tanh((eq_out / 14000.0) * (0.48 * eq_drive)) * 32767.0
    hard_v = np.clip(eq_out * (0.38 * eq_drive), -32768.0, 32767.0)
    vocal = ((1.0 - hard_mix) * soft_v) + (hard_mix * hard_v)

    drive_scale = max(0.2, min(12.0, (float(MIC4_PRESET["boost_level"]) * float(MIC4_PRESET["loud_level"])) / 14.4))
    x = vocal * drive_scale

    if float(MIC4_PRESET["echo_level"]) > 0.0:
        alpha_echo = 1.0 - np.exp(-2.0 * np.pi * SMOOTH_ECHO_CUTOFF / SAMPLE_RATE)
        e_lvl = min(0.65, float(MIC4_PRESET["echo_level"]))
        x, mic4_echo_pos = _apply_smooth_layer(x, mic4_echo_buffer, MIC4_ECHO_SAMPLES, mic4_echo_pos, mic4_echo_smooth_prev, min(0.35, e_lvl * 0.35), e_lvl * 0.45, alpha_echo)
    if MIC4_PRESET["limiter"]:
        x = np.tanh(x / 32000.0) * 32750.0
    return np.nan_to_num(np.clip(x, -32768.0, 32767.0), nan=0.0, posinf=32767.0, neginf=-32768.0)


def process_mic2_audio(audio: np.ndarray, rms: float) -> np.ndarray:
    global mic2_echo_pos, mic2_env_state, mic2_edge_lp_prev
    n = len(audio)
    if n == 0:
        return audio
    if float(MIC2_PRESET["noise_gate"]) > 0.0 and rms < (float(MIC2_PRESET["noise_gate"]) * 180.0):
        return np.zeros((n, CHANNELS), dtype=np.float32)

    alpha_edge = 1.0 - np.exp(-2.0 * np.pi * 1650.0 / SAMPLE_RATE)
    low_body = np.empty_like(audio)
    for ch in range(CHANNELS):
        lp = mic2_edge_lp_prev[ch]
        for i in range(n):
            lp += alpha_edge * (audio[i, ch] - lp)
            low_body[i, ch] = lp
        mic2_edge_lp_prev[ch] = lp
    high_edge = audio - low_body

    edge_gain = (10.0 ** (max(-12.0, min(24.0, float(MIC2_PRESET["treble_edge_db"]))) / 20.0)) * max(0.2, float(MIC2_PRESET["shrill_mult"]))
    band_gain = 10.0 ** (max(-12.0, min(24.0, (float(MIC2_PRESET["mid_1khz_eq_db"]) + float(MIC2_PRESET["treble_8khz_eq_db"])) * 0.12)) / 20.0)
    sub_gain = min(2.2, (10.0 ** (max(-12.0, min(14.0, float(MIC2_PRESET["sub_crush_db"]))) / 20.0)) * 0.65 * float(MIC2_PRESET["mota_mult"]))
    shaped = (low_body * sub_gain) + (high_edge * edge_gain * band_gain * 1.45)

    pre_drive = (
        (1.0 + (float(MIC2_PRESET["gain_db"]) * 0.025) + (float(MIC2_PRESET["loudness_trim"]) * 0.04))
        * max(0.1, min(600.0, float(MIC2_PRESET["gain_drive"]) * 0.15))
        * max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["loudness_mult"]))
        * max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["boost_mult"]))
        * max(0.1, float(MIC2_PRESET["punch_mult"]))
    )
    x = shaped * pre_drive

    dist_ratio = max(0.0, min(1.0, float(MIC2_PRESET["distortion"]) / 100.0))
    if dist_ratio > 0.0:
        soft_sat = np.tanh((x / 24000.0) * (1.5 + 2.2 * dist_ratio)) * 32767.0
        hard_edge = np.clip(x * (0.9 + 1.1 * dist_ratio), -32768.0, 32767.0)
        x = ((1.0 - 0.35 * dist_ratio) * soft_sat) + (0.35 * dist_ratio * hard_edge)

    if MIC2_PRESET["echo_enabled"]:
        alpha_m2_echo = 1.0 - np.exp(-2.0 * np.pi * SMOOTH_ECHO_CUTOFF / SAMPLE_RATE)
        fb = max(0.0, min(0.35, float(MIC2_PRESET["echo_fb"])))
        mix = max(0.0, min(0.45, float(MIC2_PRESET["echo_mix"])))
        x, mic2_echo_pos = _apply_smooth_layer(x, mic2_echo_buffer, MIC2_ECHO_SAMPLES, mic2_echo_pos, mic2_echo_smooth_prev, fb, mix, alpha_m2_echo)

    if MIC2_PRESET["compressor_limiter"]:
        peak_abs = float(np.max(np.abs(x))) if n > 0 else 0.0
        mic2_env_state = (22000.0 + (peak_abs - 22000.0) * 0.25) / max(1.0, peak_abs) if peak_abs > 22000.0 else (mic2_env_state * 0.85 + 0.15)
        x = x * mic2_env_state
    return np.nan_to_num(np.clip(x, -32768.0, 32767.0), nan=0.0, posinf=32767.0, neginf=-32768.0)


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

    if state["mic5"]:
        mic_out = process_mic5_audio(audio)
    elif state["mic4"]:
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
        core_gain = max(0.1, float(CORE_PRESET["boost_mult"]) * 0.45)
        mic_out = audio * (state["volume"] / 100.0) * state["loudness"] * state["boost"] * db_mult * DEFAULT_SHARP_BULAND_MULT * core_gain
        if state["echo"]:
            alpha_echo = 1.0 - np.exp(-2.0 * np.pi * SMOOTH_ECHO_CUTOFF / SAMPLE_RATE)
            mic_out, echo1_position = _apply_smooth_layer(mic_out, echo1_buffer, ECHO1_SAMPLES, echo1_position, echo1_smooth_prev, 0.24, 0.30, alpha_echo)
            if state["echo_level"] >= 2:
                mic_out, echo2_position = _apply_smooth_layer(mic_out, echo2_buffer, ECHO2_SAMPLES, echo2_position, echo2_smooth_prev, 0.22, 0.26, alpha_echo)
        if state["softsaturation"]:
            drive = {1: 1.25, 2: 1.55, 3: 1.90, 4: 2.30, 5: 2.80}[state["sat_level"]]
            mic_out = (np.tanh((mic_out / 32767.0) * drive) / np.tanh(drive)) * 32767.0
        if state["vc_front"]:
            mic_out = pc_grade_vc_front(mic_out)
        if state["exciter"]:
            mic_out = apply_exciter_and_asym_clip(mic_out)

    if state.get("fight_stack", False):
        mic_out = apply_fight_stack_ultra(mic_out)
    if state.get("god_stack", False):
        mic_out = apply_god_stack_ultra(mic_out)
    if state.get("doom_stack", False):
        mic_out = apply_doom_stack_ultra(mic_out, rms)

    if state["glitch"] and rms >= 50.0:
        glitch_out = process_glitch_array_ultra(mic_out)
        lvl = max(1, min(10, int(state["glitch_level"])))
        mix = max(0.15, min(2.0, float(state["glitch_mix"]) * 0.95))
        keep = 1.0 + (lvl * 0.05)  # Never attenuate mic_out below 1.0
        combined = (mic_out * keep) + (glitch_out * mix)
        final_out = np.tanh(combined / 22000.0) * 32767.0
        final_out = np.nan_to_num(final_out, nan=0.0, posinf=32767.0, neginf=-32768.0)
        return np.clip(final_out, -32768.0, 32767.0).astype(np.int16).tobytes()

    return np.clip(mic_out, -32768.0, 32767.0).astype(np.int16).tobytes()


# ==========================================
# USERBOT VC & FULL COMMAND HANDLERS
# ==========================================

def _set_mic_mode(mode: str):
    state["mic_mode"] = mode
    state["mic2"] = (mode == "mic2")
    state["mic3"] = (mode == "mic3")
    state["mic4"] = (mode == "mic4")
    state["mic5"] = (mode == "mic5")


def _preset_for_mode(mode: str) -> dict:
    return {
        "core": CORE_PRESET,
        "mic2": MIC2_PRESET,
        "mic3": MIC3_PRESET,
        "mic4": MIC4_PRESET,
        "mic5": MIC5_PRESET,
    }.get(mode, MIC2_PRESET)


def _apply_shared_param(target_mode: str, key: str, val: float) -> str:
    preset = _preset_for_mode(target_mode)
    mapped = MIC2_PARAM_MAP.get(key, key)
    if key == "_1khz":
        val = max(MIN_MIC2_1KHZ_DB, min(MAX_MIC2_1KHZ_DB, val))
    elif key == "_8khz":
        val = max(MIN_MIC2_8KHZ_DB, min(MAX_MIC2_8KHZ_DB, val))
    preset[mapped] = val
    if target_mode == "core":
        if mapped == "boost_mult":
            state["boost"] = max(MIN_BOOST_MULT, min(MAX_BOOST_MULT, val))
        elif mapped == "loudness_mult":
            state["loudness"] = max(MIN_LOUDNESS_MULT, min(MAX_LOUDNESS_MULT, val))
        elif mapped == "gain_db":
            state["loud_db"] = max(MIN_LOUD_DB, min(MAX_LOUD_DB, val))
    elif target_mode == "mic3":
        if mapped == "loudness_mult":
            state["mic3_loud"] = max(MIN_MIC3_LOUD_MULT, min(MAX_MIC3_LOUD_MULT, val))
        elif mapped == "boost_mult":
            state["mic3_boost"] = max(MIN_MIC3_UNLIMITED_MULT, val)
        elif mapped == "gain_drive":
            MIC3_PRESET["khatarnak_drive_mult"] = max(0.5, min(25.0, val * 0.05))
        elif mapped == "echo_mix":
            MIC3_PRESET["dj10_echo_mix"] = max(0.0, min(1.0, val))
    elif target_mode == "mic4":
        if mapped == "boost_mult":
            MIC4_PRESET["boost_level"] = max(0.1, min(25.0, val))
        elif mapped == "loudness_mult":
            MIC4_PRESET["loud_level"] = max(0.1, min(25.0, val))
        elif mapped == "shrill_mult":
            MIC4_PRESET["shrill_level"] = max(0.1, min(15.0, val * 4.5))
        elif mapped == "mota_mult":
            MIC4_PRESET["mota_level"] = max(0.1, min(15.0, val * 3.8))
        elif mapped == "bhari_mult":
            MIC4_PRESET["bhari_level"] = max(0.1, min(15.0, val * 3.2))
        elif mapped == "echo_mix":
            MIC4_PRESET["echo_level"] = max(0.0, min(1.0, val))
    return f"{target_mode.upper()}.{mapped}={val}"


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

    # ---- Mode switches ----
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.(?:core|mic1)$"))
    async def core_handler(event):
        _set_mic_mode("core")
        await event.reply("Mic Mode: `RURAL CORE`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2(?:\s+(on|off))?$"))
    async def mic2_handler(event):
        _set_mic_mode("mic2" if event.pattern_match.group(1) != "off" else "core")
        await event.reply(f"Mic Mode: `{state['mic_mode'].upper()}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3(?:\s+(on|off))?$"))
    async def mic3_handler(event):
        _set_mic_mode("mic3" if event.pattern_match.group(1) != "off" else "core")
        await event.reply(f"Mic Mode: `{state['mic_mode'].upper()}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4(?:\s+(on|off))?$"))
    async def mic4_handler(event):
        _set_mic_mode("mic4" if event.pattern_match.group(1) != "off" else "core")
        await event.reply(f"Mic Mode: `{state['mic_mode'].upper()}` (Human+Mota+Shrill)")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic5(?:\s+(on|off))?$"))
    async def mic5_handler(event):
        _set_mic_mode("mic5" if event.pattern_match.group(1) != "off" else "core")
        await event.reply(f"Mic Mode: `MIC5` (limiter=`{MIC5_PRESET['limiter']}`, vol=`{state['volume']}`)")

    # ---- Unified cross-mode commands (.mset / .msetall) ----
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mset\s+(gain|gaindrive|subcrush|trebleedge|bass|trim|loud|punch|boost|pitch|shrill|bhari|mota|_1khz|_8khz|sat|dist|ng|nr)\s+(-?\d+(?:\.\d+)?)$"))
    async def mset_active_handler(event):
        k, v = event.pattern_match.group(1), float(event.pattern_match.group(2))
        info = _apply_shared_param(state["mic_mode"], k, v)
        await event.reply(f"Applied: `{info}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.msetall\s+(gain|gaindrive|subcrush|trebleedge|bass|trim|loud|punch|boost|pitch|shrill|bhari|mota|_1khz|_8khz|sat|dist|ng|nr)\s+(-?\d+(?:\.\d+)?)$"))
    async def mset_all_handler(event):
        k, v = event.pattern_match.group(1), float(event.pattern_match.group(2))
        results = [_apply_shared_param(m, k, v) for m in ("core", "mic2", "mic3", "mic4", "mic5")]
        await event.reply("Applied ALL: " + ", ".join(f"`{r}`" for r in results))

    # ---- Unlimited .vol & CORE commands ----
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.vol\s+(-?\d+(?:\.\d+)?)$"))
    async def vol_handler(event):
        state["volume"] = float(event.pattern_match.group(1))
        await event.reply(f"Volume (unlimited): `{state['volume']}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.(loud|loudness|boost|gate|ng|echo|sat)\s+(-?\d+(?:\.\d+)?|on|off)$"))
    async def core_tune_handler(event):
        cmd, val = event.pattern_match.group(1), event.pattern_match.group(2)
        if cmd == "loud":
            state["loud_db"] = max(MIN_LOUD_DB, min(MAX_LOUD_DB, float(val)))
        elif cmd == "loudness":
            state["loudness"] = max(MIN_LOUDNESS_MULT, min(MAX_LOUDNESS_MULT, float(val)))
        elif cmd == "boost":
            state["boost"] = max(MIN_BOOST_MULT, min(MAX_BOOST_MULT, float(val)))
        elif cmd in ("gate", "ng"):
            state["noise_gate"] = (val == "on") if val in ("on", "off") else state["noise_gate"]
            if val not in ("on", "off"):
                state["gate_rms"] = max(MIN_GATE_RMS, min(MAX_GATE_RMS, float(val)))
        elif cmd == "echo":
            if val in ("on", "off"):
                state["echo"] = (val == "on")
            else:
                state["echo_level"] = int(float(val))
        elif cmd == "sat":
            if val in ("on", "off"):
                state["softsaturation"] = (val == "on")
            else:
                state["sat_level"] = max(1, min(5, int(float(val))))
        await event.reply(f"CORE `{cmd}` -> `{val}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.(vcfront|exciter)\s+(on|off)$"))
    async def front_exciter_handler(event):
        cmd, val = event.pattern_match.group(1), (event.pattern_match.group(2) == "on")
        state["vc_front" if cmd == "vcfront" else "exciter"] = val
        await event.reply(f"`{cmd}` -> `{'ON' if val else 'OFF'}`")

    # ---- MIC5 commands ----
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic5(mult|drive|pos|neg)\s+(-?\d+(?:\.\d+)?)$"))
    async def mic5_params_handler(event):
        k, v = event.pattern_match.group(1), float(event.pattern_match.group(2))
        keymap = {"mult": "vol_mult", "drive": "exciter_drive", "pos": "asym_pos", "neg": "asym_neg"}
        MIC5_PRESET[keymap[k]] = v
        await event.reply(f"MIC5 `{k}` -> `{v}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.limiter5\s+(on|off)$"))
    async def limiter5_handler(event):
        MIC5_PRESET["limiter"] = (event.pattern_match.group(1) == "on")
        await event.reply(f"Limiter5: `{'ON' if MIC5_PRESET['limiter'] else 'OFF'}`")

    # ---- Fight / God / Doom stacks ----
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.fightstack(?:\s+(on|off))?$"))
    async def fightstack_handler(event):
        arg = event.pattern_match.group(1)
        if arg:
            state["fight_stack"] = (arg == "on")
        await event.reply(f"Fight Stack: `{'ON' if state['fight_stack'] else 'OFF'}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.fight(bite|fold|width)\s+(-?\d+(?:\.\d+)?)$"))
    async def fight_params_handler(event):
        k, v = event.pattern_match.group(1), float(event.pattern_match.group(2))
        bounds = {"bite": (0.2, 3.0), "fold": (0.0, 1.0), "width": (0.0, 1.0)}
        lo, hi = bounds[k]
        state[f"fight_{k}"] = max(lo, min(hi, v))
        await event.reply(f"Fight `{k}` -> `{state['fight_' + k]:.2f}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.godstack(?:\s+(on|off))?$"))
    async def godstack_handler(event):
        arg = event.pattern_match.group(1)
        if arg:
            state["god_stack"] = (arg == "on")
        await event.reply(f"God Stack: `{'ON' if state['god_stack'] else 'OFF'}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.god(air|comb|slap|drive)\s+(-?\d+(?:\.\d+)?)$"))
    async def god_params_handler(event):
        k, v = event.pattern_match.group(1), float(event.pattern_match.group(2))
        bounds = {"air": (0.2, 4.0), "comb": (0.0, 0.9), "slap": (0.0, 0.85), "drive": (0.5, 5.0)}
        lo, hi = bounds[k]
        state[f"god_{k}"] = max(lo, min(hi, v))
        await event.reply(f"God `{k}` -> `{state['god_' + k]:.2f}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.doomstack(?:\s+(on|off))?$"))
    async def doomstack_handler(event):
        arg = event.pattern_match.group(1)
        if arg:
            state["doom_stack"] = (arg == "on")
        await event.reply(f"Doom Stack: `{'ON' if state['doom_stack'] else 'OFF'}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.doom(growl|screech|pump|shred)\s+(-?\d+(?:\.\d+)?)$"))
    async def doom_params_handler(event):
        k, v = event.pattern_match.group(1), float(event.pattern_match.group(2))
        bounds = {"growl": (0.0, 1.0), "screech": (0.0, 1.2), "pump": (0.5, 3.0), "shred": (0.5, 6.0)}
        lo, hi = bounds[k]
        state[f"doom_{k}"] = max(lo, min(hi, v))
        await event.reply(f"Doom `{k}` -> `{state['doom_' + k]:.2f}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.maxfight$"))
    async def maxfight_handler(event):
        _set_mic_mode("mic5")
        MIC5_PRESET["limiter"] = False
        state.update({"fight_stack": True, "god_stack": True, "doom_stack": True, "glitch": True, "glitch_level": 7})
        await event.reply("MAXFIGHT ON (MIC5 + Lim5 OFF + Fight/God/Doom + Glitch L7)")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.allstackoff$"))
    async def allstackoff_handler(event):
        state.update({"fight_stack": False, "god_stack": False, "doom_stack": False, "glitch": False})
        await event.reply("All stacks & glitch OFF")

    # ---- Cross-mode CORE/MIC2/3/4/5 parameter commands ----
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.(?:core|mic[2345])(gain|gaindrive|subcrush|trebleedge|bass|trim|loud|punch|boost|pitch|shrill|bhari|mota|_1khz|_8khz|sat|dist|ng|nr)\s+(-?\d+(?:\.\d+)?)$"))
    async def mic_cross_params_handler(event):
        full_cmd = event.raw_text.split()[0].lstrip(".")
        prefix = "core" if full_cmd.startswith("core") else full_cmd[:4]
        k, v = event.pattern_match.group(1), float(event.pattern_match.group(2))
        info = _apply_shared_param(prefix, k, v)
        await event.reply(f"Applied: `{info}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3(dj|echo)\s+(-?\d+(?:\.\d+)?)$"))
    async def mic3_extra_handler(event):
        k, v = event.pattern_match.group(1), float(event.pattern_match.group(2))
        if k == "dj":
            MIC3_PRESET["dj10_deck_mix"] = v
        else:
            MIC3_PRESET["dj10_echo_mix"] = v
        await event.reply(f"MIC3 `{k}` -> `{v}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4(bite|air|ring|clip|shift)\s+(-?\d+(?:\.\d+)?)$"))
    async def mic4_extra_handler(event):
        k, v = event.pattern_match.group(1), float(event.pattern_match.group(2))
        keymap = {"bite": "teekhi_bite", "air": "air_sparkle", "ring": "ring_mix", "clip": "hard_clip_mix", "shift": "thin_shift_ratio"}
        MIC4_PRESET[keymap[k]] = v
        await event.reply(f"MIC4 `{k}` -> `{v}`")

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

    # ---- Glitch controls ----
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
        await event.reply(f"Glitch: `{'ON' if state['glitch'] else 'OFF'}` • L`{state['glitch_level']}/10`")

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

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.glitchsharp(?:\s+(\d+(?:\.\d+)?))?$"))
    async def glitchsharp_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["glitch_sharp"] = max(0.1, min(3.5, float(v)))
        await event.reply(f"Glitch Sharp: `{state['glitch_sharp']:.2f}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.glitchreset$"))
    async def glitchreset_handler(event):
        reset_audio_effects()
        state["glitch_level"] = 7
        state["glitch_mix"] = 0.85
        state["glitch_sharp"] = 1.35
        state["glitch_strobe"] = False
        await event.reply("Glitch & DSP buffers reset")

    # ---- Screenshare (10-min image URL loop) + Status + Forward ----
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
            f"Vol `{state['volume']}` • Fight/God/Doom `{state['fight_stack']}/{state['god_stack']}/{state['doom_stack']}` • "
            f"Glitch `{'ON' if state['glitch'] else 'OFF'}` L{state['glitch_level']}/10 • "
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
