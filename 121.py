import os

# Reduce thread creation overhead in restricted containers before importing NumPy / BLAS / FFmpeg
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")
os.environ.setdefault("FFMPEG_THREADS", "1")

import re
import sys
import time
import stat
import json
import asyncio
import inspect
import logging
import subprocess
from datetime import datetime, timezone, timedelta

import numpy as np
from aiohttp import web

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

# 16:9 Screenshare loop config: 7s source -> 15 min (900s) WebRTC-safe H.264 MP4
SS_HTML_PATH = os.getenv("SS_HTML_PATH", "rural_ss_ui.html")
SS_FRAME_PATH = os.getenv("SS_FRAME_PATH", "rural_ss_frame.png")
SS_SOURCE_LOOP_PATH = os.getenv("SS_SOURCE_LOOP_PATH", "rural_ss_loop.mp4")
SS_LOOP_SECONDS = int(os.getenv("SS_LOOP_SECONDS", "7"))
SS_TARGET_SECONDS = int(os.getenv("SS_TARGET_SECONDS", "900"))  # 15 minutes
SS_VIDEO_PATH = os.getenv("SS_VIDEO_PATH", "rural_ss_15min.mp4")
SS_WIDTH = 1280
SS_HEIGHT = 720
SS_FPS = 15
SS_DURATION_SEC = SS_TARGET_SECONDS

OWNER_SESSION = os.getenv(
    "OWNER_SESSION",
    "1BVtsOIEBu58r73WTfVTDPVaX1LUZ8B9Hi_YjZ58bdtLiJoRHywZTso8Jh9mMr816zqq_NUwPdvKS4sx3eq0xEmHN4H5w6hbOzDr7AHmxDrfGGWgXV2uYZX_AWc_dQks0VxDsWb-mG7-wkW41d922D94fP4bY13kRTkQIf6LDm4kawDxe0YS2p_wFXIwiiAdrTCmT4UeeK7knRBWK5p72cb6rpvmxPDm11uTPSym_8S5Nzbi6MtHZvZ05t6-dxuU1ahRDFKwvbWmTl8T9jZlNXGor6nPyfk198thZl6RLEMrp8YLE-ku44e9L6iRsgC9Nb0MRUEQ76lbgWdg9S-exnOzAHkfNavs=",
).strip()
SESSION_FILE = os.getenv("SESSION_FILE", "user_session.txt")

DEFAULT_VOLUME = 180
DEFAULT_LOUD_DB = 70.0
MIN_LOUD_DB = 0.0
MAX_LOUD_DB = 80.0

DEFAULT_LOUDNESS_MULT = 15.0
MIN_LOUDNESS_MULT = 0.1
MAX_LOUDNESS_MULT = 80.0

DEFAULT_BOOST_MULT = 5.0
MIN_BOOST_MULT = 0.1
MAX_BOOST_MULT = 25.0

DEFAULT_PUNCH_LEVEL = 5
MIN_PUNCH_LEVEL = 1
MAX_PUNCH_LEVEL = 5

DEFAULT_MOTA_LEVEL = 5
MIN_MOTA_LEVEL = 1
MAX_MOTA_LEVEL = 5

DEFAULT_CLARITY_LEVEL = 5
MIN_CLARITY_LEVEL = 1
MAX_CLARITY_LEVEL = 5

DEFAULT_PRESENCE_LEVEL = 4
MIN_PRESENCE_LEVEL = 1
MAX_PRESENCE_LEVEL = 5

DEFAULT_BASS_LEVEL = 4
MIN_BASS_LEVEL = 1
MAX_BASS_LEVEL = 5

DEFAULT_SAT_LEVEL = 2
MIN_SAT_LEVEL = 1
MAX_SAT_LEVEL = 5

DEFAULT_ECHO_LEVEL = 1
MIN_ECHO_LEVEL = 1
MAX_ECHO_LEVEL = 2

DEFAULT_SHARP_BULAND_MULT = 2.5
DEFAULT_PUNCH_BOOST_MULT = 4.2
DEFAULT_MOTA_BOOST_MULT = 3.8
DEFAULT_NOISE_GATE_RMS = 550.0
MIN_GATE_RMS = 50.0
MAX_GATE_RMS = 4000.0

# MIC2 defaults
MIN_MIC2_1KHZ_DB = -24.0
MAX_MIC2_1KHZ_DB = 36.0
MIN_MIC2_8KHZ_DB = -24.0
MAX_MIC2_8KHZ_DB = 36.0
MIN_MIC2_UNLIMITED_MULT = 0.1
MIN_MIC2_PITCH_SEMITONES = -24.0
MIC2_ECHO_DELAY_MS = 110

MIC2_PRESET = {
    "compressor_limiter": True,
    "gain_db": 80.00,
    "gain_drive": 1000.0,
    "sub_crush_db": 3.0,
    "treble_edge_db": 6.0,
    "bass_eq_db": 26.0,
    "loudness_trim": 24.60,
    "loudness_mult": 1.0,
    "punch_mult": 1.0,
    "boost_mult": 1.0,
    "pitch_semitones": 0.0,
    "shrill_mult": 1.0,
    "bhari_mult": 1.0,
    "mota_mult": 1.0,
    "echo_enabled": True,
    "echo_mix": 0.10,
    "echo_fb": 0.06,
    "saturation_drive": 1.00,
    "distortion": 100.00,
    "noise_gate": 0.00,
    "noise_reduction": 100.00,
    "mid_1khz_eq_db": 18.00,
    "presence_eq_db": 18.00,
    "treble_eq_db": 18.00,
    "treble_8khz_eq_db": 18.00,
}

DEFAULT_MIC3_LOUD_MULT = 12.0
MIN_MIC3_LOUD_MULT = 0.1
MAX_MIC3_LOUD_MULT = 500.0
DEFAULT_MIC3_BOOST_MULT = 1.0
MIN_MIC3_UNLIMITED_MULT = 0.1

MIC3_PRESET = {
    "base_mic_gain_db": 14.0,
    "compressor_ratio": 5.5,
    "noise_gate": "Off",
    "attack_ms": 4.0,
    "release_ms": 65.0,
    "limiter": True,
    "reverb": False,
    "echo_cancellation": False,
    "eq_db": {
        "100Hz": 6.5,
        "200Hz": 6.0,
        "500Hz": 2.5,
        "1kHz": 4.5,
        "2kHz": 6.0,
        "4kHz": 7.5,
        "8kHz": 6.5,
    },
    "khatarnak_drive_mult": 5.80,
    "khatarnak_bass_punch": 6.20,
    "khatarnak_presence_bite": 5.60,
    "khatarnak_treble_edge": 5.40,
    "dj10_deck_mix": 0.68,
    "dj10_echo_mix": 0.45,
    "dj10_echo_fb": 0.36,
}

# MIC4 preset: Tagda + Loud + Teekhi
MIC4_ECHO_DELAY_MS = 105
MIC4_EQ_FREQS = (35.0, 70.0, 140.0, 280.0, 560.0, 1100.0, 2200.0, 4500.0, 9000.0, 14000.0)
MIC4_PRESET = {
    "limiter": False,
    "boost_level": 14.0,
    "loud_level": 34.0,
    "shrill_level": 14.5,
    "mota_level": 1.4,
    "bhari_level": 1.1,
    "echo_level": 1.25,
    "noisegate_level": 0.0,
    "pitch_semitones": 11.5,
    "thin_shift_ratio": 1.38,
    "air_sparkle": 2.65,
    "teekhi_bite": 3.4,
    "ring_hz": 2850.0,
    "ring_mix": 0.24,
    "hard_clip_mix": 0.55,
    "eq_db": {
        "35Hz": 8.0,
        "70Hz": 12.0,
        "140Hz": 10.0,
        "280Hz": 16.0,
        "560Hz": 26.0,
        "1100Hz": 36.0,
        "2200Hz": 42.0,
        "4500Hz": 46.0,
        "9000Hz": 48.0,
        "14000Hz": 45.0,
    },
    "eq_drive": 24.0,
}

SAMPLE_RATE = 48000
CHANNELS = 2

HPF_CUTOFF = 75.0
SUB_CRUSH_CUTOFF = 85.0
MOTA_CUTOFF = 145.0
PUNCH_CUTOFF = 230.0
CLARITY_CUTOFF = 2650.0
PRESENCE_CUTOFF = 3800.0
BASS_DEEP_CUTOFF = 110.0

SHRILL_CUTOFF = 1600.0
ROBOT_EFFECT_ENABLED = False
ROBOT_FREQ_HZ = 165.0
ROBOT_MIX = 0.40

ECHO1_DELAY_MS = 85
ECHO2_DELAY_MS = 195
SMOOTH_ECHO_CUTOFF = 2400.0

DJ10_DELAYS_MS = [45, 95, 145, 195, 245, 295, 345, 405, 475]

LOW_VOICE_FLOOR = 1400.0
LOW_VOICE_LIFT = 1.15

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
    "mic2": False,
    "mic3": False,
    "mic4": False,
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
    "punch": True,
    "punch_level": DEFAULT_PUNCH_LEVEL,
    "mota": True,
    "mota_level": DEFAULT_MOTA_LEVEL,
    "clarity": True,
    "clarity_level": DEFAULT_CLARITY_LEVEL,
    "presence": True,
    "presence_level": DEFAULT_PRESENCE_LEVEL,
    "bass": True,
    "bass_level": DEFAULT_BASS_LEVEL,
    "softsaturation": True,
    "sat_level": DEFAULT_SAT_LEVEL,
    "echo_level": DEFAULT_ECHO_LEVEL,
    "shrill": False,
    "robot": ROBOT_EFFECT_ENABLED,
    "echo": True,
}

telemetry = {
    "name": "RURAL MIC",
    "mic_enabled": False,
    "speaking": False,
    "active_speaker": "RURAL MIC",
    "rms": 0.0,
    "last_voice_ts": 0.0,
    "last_frame_ts": 0.0,
}

hpf_low_previous = np.zeros(CHANNELS, dtype=np.float32)
mota_low_previous = np.zeros(CHANNELS, dtype=np.float32)
punch_low_previous = np.zeros(CHANNELS, dtype=np.float32)
clarity_low_previous = np.zeros(CHANNELS, dtype=np.float32)
presence_low_previous = np.zeros(CHANNELS, dtype=np.float32)
bass_deep_low_previous = np.zeros(CHANNELS, dtype=np.float32)
shrill_low_previous = np.zeros(CHANNELS, dtype=np.float32)
ultra_sharp_low_previous = np.zeros(CHANNELS, dtype=np.float32)

mic2_sub_low_prev = np.zeros(CHANNELS, dtype=np.float32)
mic2_bhari_low_prev = np.zeros(CHANNELS, dtype=np.float32)
mic2_mota_low_prev = np.zeros(CHANNELS, dtype=np.float32)
mic2_punch_low_prev = np.zeros(CHANNELS, dtype=np.float32)
mic2_1k_low_prev = np.zeros(CHANNELS, dtype=np.float32)
mic2_mid_low_prev = np.zeros(CHANNELS, dtype=np.float32)
mic2_shrill_low_prev = np.zeros(CHANNELS, dtype=np.float32)
mic2_treble_low_prev = np.zeros(CHANNELS, dtype=np.float32)
mic2_8k_low_prev = np.zeros(CHANNELS, dtype=np.float32)
mic2_nr_low_prev = np.zeros(CHANNELS, dtype=np.float32)
mic2_pitch_phase = 0.0
MIC2_ECHO_SAMPLES = max(1, int(SAMPLE_RATE * MIC2_ECHO_DELAY_MS / 1000))
mic2_echo_buffer = np.zeros((MIC2_ECHO_SAMPLES, CHANNELS), dtype=np.float32)
mic2_echo_smooth_prev = np.zeros(CHANNELS, dtype=np.float32)
mic2_echo_pos = 0
mic2_env_state = 0.0

mic3_b100_prev = np.zeros(CHANNELS, dtype=np.float32)
mic3_b200_prev = np.zeros(CHANNELS, dtype=np.float32)
mic3_b500_prev = np.zeros(CHANNELS, dtype=np.float32)
mic3_b1k_prev = np.zeros(CHANNELS, dtype=np.float32)
mic3_b2k_prev = np.zeros(CHANNELS, dtype=np.float32)
mic3_b4k_prev = np.zeros(CHANNELS, dtype=np.float32)
mic3_b8k_prev = np.zeros(CHANNELS, dtype=np.float32)
mic3_env_gain = 1.0

DJ10_DECK_BUFFERS = []
DJ10_DECK_PREV = []
DJ10_DECK_POS = []
for _ms in DJ10_DELAYS_MS:
    _sz = max(1, int(SAMPLE_RATE * _ms / 1000))
    DJ10_DECK_BUFFERS.append(np.zeros((_sz, CHANNELS), dtype=np.float32))
    DJ10_DECK_PREV.append(np.zeros(CHANNELS, dtype=np.float32))
    DJ10_DECK_POS.append(0)
mic3_dj_phase = 0.0

MIC4_ECHO_SAMPLES = max(1, int(SAMPLE_RATE * MIC4_ECHO_DELAY_MS / 1000))
mic4_echo_buffer = np.zeros((MIC4_ECHO_SAMPLES, CHANNELS), dtype=np.float32)
mic4_echo_smooth_prev = np.zeros(CHANNELS, dtype=np.float32)
mic4_echo_pos = 0
mic4_shrill_prev = np.zeros(CHANNELS, dtype=np.float32)
mic4_mota_prev = np.zeros(CHANNELS, dtype=np.float32)
mic4_bhari_prev = np.zeros(CHANNELS, dtype=np.float32)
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

_robot_phase = 0.0
audio_lock = asyncio.Lock()
user_lock = asyncio.Lock()
frame_counter = 0


def current_date_label() -> str:
    return datetime.now(IST_OFFSET).strftime("%d %b").upper()


# ==========================================
# EXACT RURAL VC UI (NO PARTICIPANTS)
# ==========================================

RURAL_VC_UI_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>RURAL VC | Ultimate Audio System</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{background:#07000e;min-height:100vh;display:grid;place-items:center;font-family:Arial,sans-serif}
.scene{width:1280px;height:720px;position:relative;overflow:hidden;background:radial-gradient(ellipse at 55% 45%,#40105e,#180528 55%,#07000e);border:1px solid #8a35b8}
.heading{position:absolute;top:5%;left:0;width:100%;text-align:center}
.heading h1{font-size:76px;font-weight:1000;letter-spacing:12px;color:#fff}
.footer{position:absolute;bottom:5%;left:0;width:100%;text-align:center;color:#e4c4ff;font-size:17px;letter-spacing:5px}
</style>
</head>
<body>
<div class="scene">
  <div class="heading"><h1>RURAL VC</h1></div>
  <div class="footer">VOICE FIGHT • LIVE SPEAKING</div>
</div>
</body>
</html>
"""


def active_mic_mode_label() -> str:
    if state["mic4"]:
        return "MIC4 TEEKHI-MAX"
    if state["mic3"]:
        return "MIC3 DJ10"
    if state["mic2"]:
        return "MIC2 DRIVE"
    return "RURAL CORE"


def ui_metrics() -> dict:
    loud_pct = int(max(0, min(100, round(state["loudness"] * 4))))
    bass_pct = int(max(0, min(100, round(state["bass_level"] * 20))))
    treble_pct = int(max(0, min(100, round((MIC2_PRESET["treble_edge_db"] + 12) * 3))))
    clarity_pct = int(max(0, min(100, round(state["clarity_level"] * 20))))
    return {
        "loud_pct": loud_pct,
        "bass_pct": bass_pct,
        "treble_pct": treble_pct,
        "clarity_pct": clarity_pct,
    }


async def handle_index(_request):
    return web.Response(text=RURAL_VC_UI_HTML, content_type="text/html")


async def handle_api_status(_request):
    m = ui_metrics()
    return web.json_response({
        "active": state["active"],
        "date_label": current_date_label(),
        "mic_mode": active_mic_mode_label(),
        "speaking": telemetry["speaking"],
        "active_speaker": telemetry["active_speaker"],
        "rms": telemetry["rms"],
        **m,
    })


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_get("/api/status", handle_api_status)
    runner = web.AppRunner(app)
    await runner.setup()

    env_port = os.getenv("PORT") or os.getenv("WEB_PORT")
    candidates = []
    if env_port:
        try:
            candidates.append((WEB_HOST, int(env_port)))
        except ValueError:
            pass
    candidates.extend([
        (WEB_HOST, WEB_PORT),
        ("127.0.0.1", WEB_PORT),
        ("0.0.0.0", 41927),
        ("127.0.0.1", 41927),
    ])

    seen = set()
    for host, port in candidates:
        if (host, port) in seen:
            continue
        seen.add((host, port))
        try:
            site = web.TCPSite(runner, host, port)
            await site.start()
            log.info("RURAL VC UI running on %s:%d", host, port)
            return
        except OSError as e:
            log.warning("Web bind failed on %s:%d (%s)", host, port, e)
    log.warning("Web UI skipped (no bindable port).")


# ==========================================
# FFMPEG / FFPROBE & WEBRTC-SAFE 15min LOOP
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
w, h, fps, dur, has_audio = DEF_W, DEF_H, DEF_FPS, DEF_DUR, False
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
        has_audio = "Audio:" in err
    except Exception:
        pass
fps_int = max(1, int(round(fps)))
streams = [{{"index": 0, "codec_type": "video", "codec_name": "h264", "width": w, "height": h, "r_frame_rate": f"{{fps_int}}/1", "duration": f"{{dur:.3f}}"}}]
if has_audio:
    streams.append({{"index": 1, "codec_type": "audio", "codec_name": "aac", "sample_rate": "48000", "channels": 2, "duration": f"{{dur:.3f}}"}})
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


def _draw_pillow_frame(frame_idx: int, total_frames: int) -> np.ndarray:
    """Fallback 7s loop frame generator if rural_ss_loop.mp4 is not present."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGBA", (SS_WIDTH, SS_HEIGHT), (7, 0, 14, 255))
    draw = ImageDraw.Draw(img, "RGBA")
    for r, a in ((340, 26), (240, 38), (150, 52)):
        draw.ellipse((640 - r, 340 - r, 640 + r, 340 + r), fill=(160, 0, 255, a))
    for x in range(0, SS_WIDTH, 45):
        draw.line((x, 0, x, SS_HEIGHT), fill=(183, 74, 255, 22), width=1)
    for y in range(0, SS_HEIGHT, 45):
        draw.line((0, y, SS_WIDTH, y), fill=(183, 74, 255, 22), width=1)
    draw.rectangle((1, 1, SS_WIDTH - 2, SS_HEIGHT - 2), outline=(138, 53, 184, 230), width=2)

    try:
        f_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 68)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
        f_foot = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
        f_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
    except Exception:
        f_title = f_sub = f_foot = f_small = ImageFont.load_default()

    draw.text((640, 58), "RURAL VC", fill=(255, 255, 255, 255), font=f_title, anchor="mm")
    draw.text((640, 114), "VOICE • CONNECT • SPEAK", fill=(217, 166, 255, 255), font=f_sub, anchor="mm")
    draw.rounded_rectangle((1150, 16, 1264, 46), radius=12, fill=(230, 0, 72, 255))
    draw.text((1207, 31), f"● {current_date_label()}", fill=(255, 255, 255, 255), font=f_small, anchor="mm")

    phase = (2.0 * np.pi * frame_idx) / max(1, total_frames)
    for i in range(24):
        amp = 18 + 68 * abs(np.sin(phase * 2.0 + i * 0.45))
        wx = 260 + i * 32
        draw.rounded_rectangle((wx, 385 - amp, wx + 6, 385 + amp), radius=3, fill=(220, 139, 255, 230))

    draw.ellipse((545, 265, 735, 455), fill=(177, 0, 255, 75))
    draw.rounded_rectangle((602, 250, 678, 392), radius=36, fill=(212, 106, 255, 255), outline=(242, 213, 255, 255), width=3)
    draw.text((640, 668), "VOICE FIGHT • LIVE SPEAKING", fill=(228, 196, 255, 255), font=f_foot, anchor="mm")
    return np.array(img.convert("RGB"), dtype=np.uint8)


def _ensure_7s_source_loop(ffmpeg_bin: str) -> str:
    if os.path.exists(SS_SOURCE_LOOP_PATH) and os.path.getsize(SS_SOURCE_LOOP_PATH) > 10000:
        return SS_SOURCE_LOOP_PATH

    from PIL import Image  # noqa: F401
    total_frames = SS_FPS * SS_LOOP_SECONDS
    cmd = [
        ffmpeg_bin, "-y", "-loglevel", "error", "-threads", "1",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{SS_WIDTH}x{SS_HEIGHT}", "-r", str(SS_FPS),
        "-i", "-",
        "-c:v", "libx264", "-profile:v", "baseline", "-level", "3.1",
        "-preset", "veryfast", "-tune", "zerolatency",
        "-g", str(SS_FPS * 2), "-keyint_min", str(SS_FPS * 2),
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        SS_SOURCE_LOOP_PATH,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for idx in range(total_frames):
            proc.stdin.write(_draw_pillow_frame(idx, total_frames).tobytes())
    finally:
        if proc.stdin:
            proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
        rc = proc.wait(timeout=180)
    if rc != 0 or not os.path.exists(SS_SOURCE_LOOP_PATH):
        raise RuntimeError(f"7s fallback encode failed: {stderr.strip()}")
    return SS_SOURCE_LOOP_PATH


def _build_15min_loop_video_sync(output_path: str) -> str:
    """Loops the 7s rural_ss_loop.mp4 into a WebRTC-safe 15-minute (900s) H.264 Baseline MP4."""
    ffmpeg_bin = setup_ffmpeg_binaries()
    with open(SS_HTML_PATH, "w", encoding="utf-8") as f:
        f.write(RURAL_VC_UI_HTML)

    src_loop = _ensure_7s_source_loop(ffmpeg_bin)

    if os.path.exists(output_path) and os.path.getsize(output_path) > 50000:
        return output_path

    tmp_path = output_path + ".tmp.mp4"
    cmd = [
        ffmpeg_bin, "-y", "-loglevel", "error", "-threads", "1",
        "-stream_loop", "-1", "-i", src_loop,
        "-t", str(SS_TARGET_SECONDS),
        "-vf", f"scale={SS_WIDTH}:{SS_HEIGHT}:flags=lanczos,fps={SS_FPS},format=yuv420p",
        "-an",
        "-c:v", "libx264", "-profile:v", "baseline", "-level", "3.1",
        "-preset", "veryfast", "-tune", "zerolatency",
        "-g", str(SS_FPS * 2), "-keyint_min", str(SS_FPS * 2),
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        tmp_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if res.returncode != 0 or not os.path.exists(tmp_path):
        raise RuntimeError(f"15min SS loop encode failed: {(res.stderr or '').strip()}")
    os.replace(tmp_path, output_path)
    log.info("Built WebRTC-safe 15-min SS video from %s -> %s (%ds)", src_loop, output_path, SS_TARGET_SECONDS)
    return output_path


async def ensure_ss_video() -> str:
    return await asyncio.get_running_loop().run_in_executor(None, _build_15min_loop_video_sync, SS_VIDEO_PATH)


def build_target_stream(with_ss: bool, video_path: str = SS_VIDEO_PATH) -> MediaStream:
    """IMPORTANT: Always keep audio_path=ExternalMedia.AUDIO so live voice relay continues during screenshare."""
    if with_ss:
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
                pass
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
    global hpf_low_previous, mota_low_previous, punch_low_previous, clarity_low_previous
    global presence_low_previous, bass_deep_low_previous, shrill_low_previous, ultra_sharp_low_previous
    global mic2_sub_low_prev, mic2_bhari_low_prev, mic2_mota_low_prev, mic2_punch_low_prev, mic2_1k_low_prev, mic2_mid_low_prev
    global mic2_shrill_low_prev, mic2_treble_low_prev, mic2_8k_low_prev, mic2_nr_low_prev, mic2_pitch_phase
    global mic2_echo_buffer, mic2_echo_smooth_prev, mic2_echo_pos, mic2_env_state
    global mic3_b100_prev, mic3_b200_prev, mic3_b500_prev, mic3_b1k_prev, mic3_b2k_prev, mic3_b4k_prev, mic3_b8k_prev, mic3_env_gain
    global DJ10_DECK_BUFFERS, DJ10_DECK_PREV, DJ10_DECK_POS, mic3_dj_phase
    global mic4_echo_buffer, mic4_echo_smooth_prev, mic4_echo_pos, mic4_shrill_prev, mic4_mota_prev, mic4_bhari_prev, mic4_eq_prev
    global mic4_pitch_phase, mic4_ring_phase, mic4_thin_tail
    global echo1_buffer, echo2_buffer, echo1_smooth_prev, echo2_smooth_prev, echo1_position, echo2_position
    global frame_counter, _robot_phase

    for arr in (
        hpf_low_previous, mota_low_previous, punch_low_previous, clarity_low_previous,
        presence_low_previous, bass_deep_low_previous, shrill_low_previous, ultra_sharp_low_previous,
        mic2_sub_low_prev, mic2_bhari_low_prev, mic2_mota_low_prev, mic2_punch_low_prev,
        mic2_1k_low_prev, mic2_mid_low_prev, mic2_shrill_low_prev, mic2_treble_low_prev,
        mic2_8k_low_prev, mic2_nr_low_prev, mic2_echo_smooth_prev,
        mic3_b100_prev, mic3_b200_prev, mic3_b500_prev, mic3_b1k_prev, mic3_b2k_prev, mic3_b4k_prev, mic3_b8k_prev,
        mic4_echo_smooth_prev, mic4_shrill_prev, mic4_mota_prev, mic4_bhari_prev, mic4_thin_tail,
        echo1_smooth_prev, echo2_smooth_prev,
        *mic4_eq_prev,
    ):
        arr.fill(0.0)
    mic2_echo_buffer.fill(0.0)
    mic4_echo_buffer.fill(0.0)
    echo1_buffer.fill(0.0)
    echo2_buffer.fill(0.0)
    mic2_echo_pos = mic4_echo_pos = echo1_position = echo2_position = 0
    mic2_pitch_phase = mic2_env_state = mic3_dj_phase = mic4_pitch_phase = mic4_ring_phase = _robot_phase = 0.0
    mic3_env_gain = 1.0
    for i in range(len(DJ10_DECK_BUFFERS)):
        DJ10_DECK_BUFFERS[i].fill(0.0)
        DJ10_DECK_PREV[i].fill(0.0)
        DJ10_DECK_POS[i] = 0
    frame_counter = 0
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


def _thin_resample_pitch(audio: np.ndarray, ratio: float) -> np.ndarray:
    global mic4_thin_tail
    n = len(audio)
    if n == 0 or abs(ratio - 1.0) < 1e-3:
        return audio
    ratio = max(0.65, min(1.95, float(ratio)))
    combined = np.vstack((mic4_thin_tail, audio))
    tail_len = len(mic4_thin_tail)
    src_pos = tail_len + (np.arange(n, dtype=np.float32) * ratio)
    max_idx = len(combined) - 1
    src_pos = np.clip(src_pos, 0.0, float(max_idx) - 1e-3)
    idx0 = np.floor(src_pos).astype(np.int32)
    idx1 = np.minimum(idx0 + 1, max_idx)
    frac = (src_pos - idx0)[:, None]
    out = (combined[idx0] * (1.0 - frac)) + (combined[idx1] * frac)
    mic4_thin_tail = combined[-tail_len:].copy()
    return out


def process_mic4_audio(audio: np.ndarray, rms: float) -> bytes:
    """MIC4: Ultra-tagda, loud & teekhi."""
    global mic4_echo_buffer, mic4_echo_smooth_prev, mic4_echo_pos
    global mic4_shrill_prev, mic4_mota_prev, mic4_bhari_prev, mic4_eq_prev, mic4_pitch_phase, mic4_ring_phase

    n = len(audio)
    if n == 0:
        return audio.astype(np.int16).tobytes()

    ng = float(MIC4_PRESET["noisegate_level"])
    if ng > 0.0 and rms < (ng * 220.0):
        return np.zeros((n, CHANNELS), dtype=np.int16).tobytes()

    thin_ratio = float(MIC4_PRESET.get("thin_shift_ratio", 1.38))
    semi = float(MIC4_PRESET.get("pitch_semitones", 11.5))
    pitch_ratio = float(2.0 ** (semi / 12.0))
    x = _thin_resample_pitch(audio, thin_ratio)

    t_arr = np.arange(n, dtype=np.float32) / float(SAMPLE_RATE)
    shift_hz = max(60.0, min(850.0, 220.0 * pitch_ratio))
    phases = mic4_pitch_phase + (2.0 * np.pi * shift_hz * t_arr)
    x = (0.62 * x) + (0.38 * x * np.sin(phases)[:, None])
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
    air_sparkle = float(MIC4_PRESET.get("air_sparkle", 2.65))
    teekhi_bite = float(MIC4_PRESET.get("teekhi_bite", 3.4))
    for idx, k in enumerate(eq_keys):
        db = float(eq_map.get(k, 0.0))
        gain_delta = min(32.0, (10.0 ** (db / 20.0)) - 1.0)
        if idx < 3:
            band_sig = bands[idx] * 0.25
        elif idx < 7:
            band_sig = (bands[idx] - bands[idx - 2]) * (1.0 + 0.15 * teekhi_bite)
        else:
            band_sig = (x - bands[idx]) * air_sparkle
        eq_out = eq_out + (band_sig * gain_delta * 0.65)

    ring_hz = float(MIC4_PRESET.get("ring_hz", 2850.0))
    ring_mix = float(MIC4_PRESET.get("ring_mix", 0.24))
    if ring_mix > 0.0:
        r_phases = mic4_ring_phase + (2.0 * np.pi * ring_hz * t_arr)
        ring_sig = eq_out * np.sin(r_phases)[:, None]
        eq_out = ((1.0 - ring_mix) * eq_out) + (ring_mix * ring_sig * 2.2)
        mic4_ring_phase = float((r_phases[-1] + (2.0 * np.pi * ring_hz / SAMPLE_RATE)) % (2.0 * np.pi))

    eq_drive = max(1.0, float(MIC4_PRESET.get("eq_drive", 24.0)))
    soft_stage = np.tanh((eq_out / 5500.0) * (1.15 * eq_drive)) * 32767.0
    hard_mix = max(0.0, min(1.0, float(MIC4_PRESET.get("hard_clip_mix", 0.55))))
    hard_stage = np.clip(eq_out * (eq_drive * 0.45), -32768.0, 32767.0)
    eq_out = ((1.0 - hard_mix) * soft_stage) + (hard_mix * hard_stage)

    a_bhari = alphas[1]
    a_mota = alphas[2]
    a_shrill = alphas[6]
    bhari_low = np.empty_like(eq_out)
    mota_low = np.empty_like(eq_out)
    shrill_low = np.empty_like(eq_out)
    for ch in range(CHANNELS):
        pb, pm, ps = mic4_bhari_prev[ch], mic4_mota_prev[ch], mic4_shrill_prev[ch]
        for i in range(n):
            s = eq_out[i, ch]
            pb += a_bhari * (s - pb)
            pm += a_mota * (s - pm)
            ps += a_shrill * (s - ps)
            bhari_low[i, ch], mota_low[i, ch], shrill_low[i, ch] = pb, pm, ps
        mic4_bhari_prev[ch], mic4_mota_prev[ch], mic4_shrill_prev[ch] = pb, pm, ps

    x = (
        eq_out
        + bhari_low * (max(0.0, float(MIC4_PRESET["bhari_level"])) - 1.0)
        + mota_low * (max(0.0, float(MIC4_PRESET["mota_level"])) - 1.0)
        + (eq_out - shrill_low) * (max(0.0, float(MIC4_PRESET["shrill_level"])) - 1.0)
    ) * max(0.0, float(MIC4_PRESET["boost_level"])) * max(0.0, float(MIC4_PRESET["loud_level"]))

    echo_level = float(MIC4_PRESET["echo_level"])
    if echo_level > 0.0:
        alpha_echo = 1.0 - np.exp(-2.0 * np.pi * SMOOTH_ECHO_CUTOFF / SAMPLE_RATE)
        x, mic4_echo_pos = _apply_smooth_layer(
            x, mic4_echo_buffer, MIC4_ECHO_SAMPLES, mic4_echo_pos, mic4_echo_smooth_prev,
            min(0.94, echo_level * 0.30), echo_level * 0.48, alpha_echo,
        )

    if MIC4_PRESET["limiter"]:
        x = np.tanh(x / 32000.0) * 32750.0
    return np.clip(x, -32768.0, 32767.0).astype(np.int16).tobytes()


def process_mic2_audio(audio: np.ndarray, rms: float) -> bytes:
    global mic2_sub_low_prev, mic2_bhari_low_prev, mic2_mota_low_prev, mic2_punch_low_prev, mic2_1k_low_prev, mic2_mid_low_prev
    global mic2_shrill_low_prev, mic2_treble_low_prev, mic2_8k_low_prev, mic2_nr_low_prev, mic2_pitch_phase
    global mic2_echo_buffer, mic2_echo_smooth_prev, mic2_echo_pos, mic2_env_state

    n = len(audio)
    if n == 0:
        return audio.astype(np.int16).tobytes()

    ng = float(MIC2_PRESET["noise_gate"])
    if ng > 0.0 and rms < (ng * 180.0):
        return np.zeros((n, CHANNELS), dtype=np.int16).tobytes()

    nr_ratio = MIC2_PRESET["noise_reduction"] / 100.0
    alpha_nr = 1.0 - np.exp(-2.0 * np.pi * 650.0 / SAMPLE_RATE)
    nr_low = np.empty_like(audio)
    for ch in range(CHANNELS):
        p = mic2_nr_low_prev[ch]
        for i in range(n):
            p += alpha_nr * (audio[i, ch] - p)
            nr_low[i, ch] = p
        mic2_nr_low_prev[ch] = p
    x = nr_low + ((audio - nr_low) * (1.0 - 0.35 * nr_ratio))

    alpha_sub = 1.0 - np.exp(-2.0 * np.pi * SUB_CRUSH_CUTOFF / SAMPLE_RATE)
    alpha_bhari = 1.0 - np.exp(-2.0 * np.pi * BASS_DEEP_CUTOFF / SAMPLE_RATE)
    alpha_mota = 1.0 - np.exp(-2.0 * np.pi * MOTA_CUTOFF / SAMPLE_RATE)
    alpha_punch = 1.0 - np.exp(-2.0 * np.pi * PUNCH_CUTOFF / SAMPLE_RATE)
    alpha_1k = 1.0 - np.exp(-2.0 * np.pi * 1000.0 / SAMPLE_RATE)
    alpha_mid = 1.0 - np.exp(-2.0 * np.pi * 2400.0 / SAMPLE_RATE)
    alpha_shrill = 1.0 - np.exp(-2.0 * np.pi * SHRILL_CUTOFF / SAMPLE_RATE)
    alpha_treble = 1.0 - np.exp(-2.0 * np.pi * 4500.0 / SAMPLE_RATE)
    alpha_8k = 1.0 - np.exp(-2.0 * np.pi * 8000.0 / SAMPLE_RATE)

    sub_low, bhari_low, mota_low, punch_low, k1_low = (np.empty_like(x) for _ in range(5))
    mid_low, shrill_low, treble_low, k8_low = (np.empty_like(x) for _ in range(4))
    for ch in range(CHANNELS):
        psub, pbh, pmo, ppu, p1k = mic2_sub_low_prev[ch], mic2_bhari_low_prev[ch], mic2_mota_low_prev[ch], mic2_punch_low_prev[ch], mic2_1k_low_prev[ch]
        pmi, psh, ptr, p8k = mic2_mid_low_prev[ch], mic2_shrill_low_prev[ch], mic2_treble_low_prev[ch], mic2_8k_low_prev[ch]
        for i in range(n):
            s = x[i, ch]
            psub += alpha_sub * (s - psub)
            pbh += alpha_bhari * (s - pbh)
            pmo += alpha_mota * (s - pmo)
            ppu += alpha_punch * (s - ppu)
            p1k += alpha_1k * (s - p1k)
            pmi += alpha_mid * (s - pmi)
            psh += alpha_shrill * (s - psh)
            ptr += alpha_treble * (s - ptr)
            p8k += alpha_8k * (s - p8k)
            sub_low[i, ch], bhari_low[i, ch], mota_low[i, ch], punch_low[i, ch], k1_low[i, ch] = psub, pbh, pmo, ppu, p1k
            mid_low[i, ch], shrill_low[i, ch], treble_low[i, ch], k8_low[i, ch] = pmi, psh, ptr, p8k
        mic2_sub_low_prev[ch], mic2_bhari_low_prev[ch], mic2_mota_low_prev[ch], mic2_punch_low_prev[ch], mic2_1k_low_prev[ch] = psub, pbh, pmo, ppu, p1k
        mic2_mid_low_prev[ch], mic2_shrill_low_prev[ch], mic2_treble_low_prev[ch], mic2_8k_low_prev[ch] = pmi, psh, ptr, p8k

    sub_crush_mult = float(10.0 ** (float(MIC2_PRESET["sub_crush_db"]) / 20.0))
    treble_edge_mult = float(10.0 ** (float(MIC2_PRESET["treble_edge_db"]) / 20.0))
    bass_mult = float(10.0 ** (float(MIC2_PRESET["bass_eq_db"]) / 20.0))
    k1_mult = float(10.0 ** (float(MIC2_PRESET["mid_1khz_eq_db"]) / 20.0))
    presence_mult = float(10.0 ** (float(MIC2_PRESET["presence_eq_db"]) / 20.0))
    treble_mult = float(10.0 ** (float(MIC2_PRESET["treble_eq_db"]) / 20.0))
    k8_mult = float(10.0 ** (float(MIC2_PRESET["treble_8khz_eq_db"]) / 20.0))

    x = (
        x
        + sub_low * ((sub_crush_mult - 1.0) * 0.85)
        + bhari_low * (min(8.0, (bass_mult - 1.0) * 0.45) + (max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["bhari_mult"])) - 1.0))
        + mota_low * (max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["mota_mult"])) - 1.0)
        + punch_low * (max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["punch_mult"])) - 1.0)
        + (k1_low - mota_low) * min(4.5, (k1_mult - 1.0) * 0.45)
        + (mid_low - k1_low) * min(4.0, (presence_mult - 1.0) * 0.40)
        + (x - shrill_low) * (max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["shrill_mult"])) - 1.0)
        + (x - treble_low) * (min(4.0, (treble_mult - 1.0) * 0.40) + (treble_edge_mult - 1.0) * 0.75)
        + (x - k8_low) * min(4.5, (k8_mult - 1.0) * 0.45)
    )

    pitch_semi = max(MIN_MIC2_PITCH_SEMITONES, float(MIC2_PRESET["pitch_semitones"]))
    if abs(pitch_semi) > 1e-4:
        t_arr = np.arange(n, dtype=np.float32) / float(SAMPLE_RATE)
        freq_shift = float(2.0 ** (pitch_semi / 12.0)) * 140.0
        phases = mic2_pitch_phase + (2.0 * np.pi * freq_shift * t_arr)
        x = (0.72 * x) + (0.28 * x * np.sin(phases)[:, None])
        mic2_pitch_phase = float((phases[-1] + (2.0 * np.pi * freq_shift / SAMPLE_RATE)) % (2.0 * np.pi))

    dist_ratio = MIC2_PRESET["distortion"] / 100.0
    sat_drive = max(0.25, MIC2_PRESET["saturation_drive"])
    pre_drive = (
        (1.0 + (MIC2_PRESET["gain_db"] * 0.045) + (MIC2_PRESET["loudness_trim"] * 0.08))
        * max(0.1, float(MIC2_PRESET["gain_drive"]))
        * max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["loudness_mult"]))
        * max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["boost_mult"]))
    )
    x = x * pre_drive

    if dist_ratio > 0.0:
        soft_stage = np.tanh((x / 32767.0) * (1.5 + 2.5 * dist_ratio)) * 32767.0
        hard_stage = np.clip(x * (1.0 + 1.5 * dist_ratio), -32768.0, 32767.0)
        x = ((1.0 - 0.55 * dist_ratio) * soft_stage) + ((0.55 * dist_ratio) * hard_stage)

    x = (np.tanh((x / 32767.0) * sat_drive) / np.tanh(sat_drive)) * 32767.0

    if MIC2_PRESET["echo_enabled"]:
        alpha_m2_echo = 1.0 - np.exp(-2.0 * np.pi * SMOOTH_ECHO_CUTOFF / SAMPLE_RATE)
        x, mic2_echo_pos = _apply_smooth_layer(
            x, mic2_echo_buffer, MIC2_ECHO_SAMPLES, mic2_echo_pos, mic2_echo_smooth_prev,
            max(0.0, float(MIC2_PRESET["echo_fb"])), max(0.0, float(MIC2_PRESET["echo_mix"])), alpha_m2_echo,
        )

    if MIC2_PRESET["compressor_limiter"]:
        peak_abs = float(np.max(np.abs(x))) if n > 0 else 0.0
        threshold = 18000.0
        if peak_abs > threshold:
            mic2_env_state = (threshold + (peak_abs - threshold) * 0.25) / max(1.0, peak_abs)
        else:
            mic2_env_state = mic2_env_state * 0.85 + 0.15
        x = x * mic2_env_state

    return np.clip(x, -32768.0, 32767.0).astype(np.int16).tobytes()


def process_mic3_audio(audio: np.ndarray) -> bytes:
    global mic3_b100_prev, mic3_b200_prev, mic3_b500_prev, mic3_b1k_prev, mic3_b2k_prev, mic3_b4k_prev, mic3_b8k_prev, mic3_env_gain
    global DJ10_DECK_BUFFERS, DJ10_DECK_PREV, DJ10_DECK_POS, mic3_dj_phase

    n = len(audio)
    if n == 0:
        return audio.astype(np.int16).tobytes()

    x = audio * float(10.0 ** (MIC3_PRESET["base_mic_gain_db"] / 20.0))
    alphas = [1.0 - np.exp(-2.0 * np.pi * f / SAMPLE_RATE) for f in (100.0, 200.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0)]
    prevs = [mic3_b100_prev, mic3_b200_prev, mic3_b500_prev, mic3_b1k_prev, mic3_b2k_prev, mic3_b4k_prev, mic3_b8k_prev]
    bands = [np.empty_like(x) for _ in range(7)]
    for ch in range(CHANNELS):
        ps = [pv[ch] for pv in prevs]
        for i in range(n):
            s = x[i, ch]
            for b in range(7):
                ps[b] += alphas[b] * (s - ps[b])
                bands[b][i, ch] = ps[b]
        for b in range(7):
            prevs[b][ch] = ps[b]

    l100, l200, l500, l1k, l2k, l4k, l8k = bands
    eq = MIC3_PRESET["eq_db"]
    db_delta = lambda d: float(10.0 ** (d / 20.0)) - 1.0
    dj1 = (
        x
        + l100 * (db_delta(eq["100Hz"]) + 1.35 * MIC3_PRESET["khatarnak_bass_punch"])
        + np.clip(l200 - l100 * 0.75, -393216.0, 393204.0) * (db_delta(eq["200Hz"]) + 1.55 * MIC3_PRESET["khatarnak_bass_punch"])
        + np.clip(l500 - l200 * 0.75, -393216.0, 393204.0) * (db_delta(eq["500Hz"]) + 0.90)
        + np.clip(l1k - l500 * 0.75, -393216.0, 393204.0) * (db_delta(eq["1kHz"]) + 1.25)
        + np.clip(l2k - l1k * 0.75, -393216.0, 393204.0) * (db_delta(eq["2kHz"]) + 1.55 * MIC3_PRESET["khatarnak_presence_bite"])
        + np.clip(l4k - l2k * 0.75, -393216.0, 393204.0) * (db_delta(eq["4kHz"]) + 1.75 * MIC3_PRESET["khatarnak_treble_edge"])
        + np.clip(x - l8k * 0.65, -393216.0, 393204.0) * (db_delta(eq["8kHz"]) + 1.50 * MIC3_PRESET["khatarnak_treble_edge"])
    ) * MIC3_PRESET["khatarnak_drive_mult"]
    dj1 = np.tanh(dj1 / 12000.0) * 32200.0

    t_idx = np.arange(n, dtype=np.float32)
    alpha_dj = 1.0 - np.exp(-2.0 * np.pi * 3800.0 / SAMPLE_RATE)
    stack_mix = dj1.copy()
    for idx in range(len(DJ10_DECK_BUFFERS)):
        w = MIC3_PRESET["dj10_deck_mix"] * (0.95 ** idx)
        tap_out, new_pos = _apply_smooth_layer(
            dj1, DJ10_DECK_BUFFERS[idx], len(DJ10_DECK_BUFFERS[idx]), DJ10_DECK_POS[idx], DJ10_DECK_PREV[idx],
            MIC3_PRESET["dj10_echo_fb"], MIC3_PRESET["dj10_echo_mix"] * w, alpha_dj,
        )
        DJ10_DECK_POS[idx] = new_pos
        pan = 0.34 * np.sin(mic3_dj_phase + idx * 0.72 + (2.0 * np.pi * (1.2 + 0.16 * idx) * t_idx / float(SAMPLE_RATE)))
        panned = tap_out.copy()
        panned[:, 0] = tap_out[:, 0] * (1.0 + pan) + tap_out[:, 1] * 0.32
        panned[:, 1] = tap_out[:, 1] * (1.0 - pan) + tap_out[:, 0] * 0.32
        stack_mix = stack_mix + (panned * w)

    mic3_dj_phase = float((mic3_dj_phase + (2.0 * np.pi * 1.45 * n / float(SAMPLE_RATE))) % (2.0 * np.pi))
    x = stack_mix * float(max(MIN_MIC3_LOUD_MULT, min(MAX_MIC3_LOUD_MULT, state["mic3_loud"]))) * float(max(MIN_MIC3_UNLIMITED_MULT, state["mic3_boost"]))

    ratio = max(1.0, MIC3_PRESET["compressor_ratio"])
    attack_coeff = 1.0 - np.exp(-1.0 / max(1.0, (MIC3_PRESET["attack_ms"] / 1000.0) * SAMPLE_RATE))
    release_coeff = 1.0 - np.exp(-1.0 / max(1.0, (MIC3_PRESET["release_ms"] / 1000.0) * SAMPLE_RATE))
    peak_val = float(np.max(np.abs(x))) if n > 0 else 0.0
    desired_gain = (12500.0 + ((peak_val - 12500.0) / ratio)) / max(1.0, peak_val) if peak_val > 12500.0 else 1.0
    block_alpha = min(1.0, (attack_coeff if desired_gain < mic3_env_gain else release_coeff) * max(1.0, n * 0.25))
    mic3_env_gain += block_alpha * (desired_gain - mic3_env_gain)
    x = x * mic3_env_gain
    if MIC3_PRESET["limiter"]:
        x = np.tanh(x / 32000.0) * 32750.0
    return np.clip(x, -32768.0, 32767.0).astype(np.int16).tobytes()


def process_audio(raw_audio: bytes) -> bytes:
    global hpf_low_previous, mota_low_previous, punch_low_previous, clarity_low_previous
    global presence_low_previous, bass_deep_low_previous, shrill_low_previous, ultra_sharp_low_previous
    global echo1_buffer, echo2_buffer, echo1_smooth_prev, echo2_smooth_prev, echo1_position, echo2_position
    global _robot_phase

    samples = np.frombuffer(raw_audio, dtype=np.int16)
    usable = len(samples) - (len(samples) % CHANNELS)
    if usable == 0:
        return raw_audio

    audio = samples[:usable].astype(np.float32).reshape(-1, CHANNELS)
    n = len(audio)
    t = np.arange(n, dtype=np.float32) / float(SAMPLE_RATE)

    rms = float(np.sqrt(np.mean(audio ** 2) + 1e-6))
    now = time.time()
    telemetry["last_frame_ts"] = now
    telemetry["rms"] = round(rms, 2)
    if rms >= VOICE_ACTIVE_THRESHOLD_RMS:
        telemetry["last_voice_ts"] = now
        telemetry["speaking"] = True
    else:
        telemetry["speaking"] = (now - telemetry["last_voice_ts"]) <= VOICE_HOLD_SECONDS

    if state["mic4"]:
        return process_mic4_audio(audio, rms)
    if state["mic3"]:
        return process_mic3_audio(audio)
    if state["mic2"]:
        return process_mic2_audio(audio, rms)

    gate_floor = float(max(MIN_GATE_RMS, min(MAX_GATE_RMS, state["gate_rms"])))
    if state["noise_gate"] and rms < gate_floor:
        return np.zeros((n, CHANNELS), dtype=np.int16).tobytes()
    if 150.0 < rms < LOW_VOICE_FLOOR:
        audio = audio * min(LOW_VOICE_LIFT, LOW_VOICE_FLOOR / rms)

    alphas = [1.0 - np.exp(-2.0 * np.pi * f / SAMPLE_RATE) for f in (HPF_CUTOFF, MOTA_CUTOFF, PUNCH_CUTOFF, CLARITY_CUTOFF, PRESENCE_CUTOFF, BASS_DEEP_CUTOFF)]
    prevs = [hpf_low_previous, mota_low_previous, punch_low_previous, clarity_low_previous, presence_low_previous, bass_deep_low_previous]
    lows = [np.empty_like(audio) for _ in range(6)]
    for ch in range(CHANNELS):
        ps = [pv[ch] for pv in prevs]
        for i in range(n):
            x = audio[i, ch]
            ps[0] += alphas[0] * (x - ps[0])
            cx = x - ps[0]
            for b in range(1, 6):
                ps[b] += alphas[b] * (cx - ps[b])
            for b in range(6):
                lows[b][i, ch] = ps[b]
        for b in range(6):
            prevs[b][ch] = ps[b]

    hpf_low, mota_low, punch_low, clarity_low, presence_low, bass_deep_low = lows
    base_clean = audio - hpf_low
    punch_mult = {1: 2.5, 2: 4.2, 3: 6.0, 4: 8.0, 5: 10.0}[state["punch_level"]]
    mota_mult = {1: 2.0, 2: 3.5, 3: 5.0, 4: 6.5, 5: 8.0}[state["mota_level"]]
    clarity_mult = {1: 1.65, 2: 2.25, 3: 2.95, 4: 3.8, 5: 4.8}[state["clarity_level"]]
    presence_mult = {1: 1.35, 2: 1.85, 3: 2.45, 4: 3.2, 5: 4.1}[state["presence_level"]]
    bass_mult = {1: 1.4, 2: 2.1, 3: 2.9, 4: 3.85, 5: 5.0}[state["bass_level"]]

    audio = (
        base_clean
        + (bass_deep_low * ((bass_mult if state["bass"] else 1.0) - 1.0) * DEFAULT_MOTA_BOOST_MULT)
        + (mota_low * ((mota_mult * DEFAULT_MOTA_BOOST_MULT) if state["mota"] else 0.0))
        + (punch_low * ((punch_mult * DEFAULT_PUNCH_BOOST_MULT) if state["punch"] else 0.0))
        + ((base_clean - clarity_low) * ((clarity_mult * DEFAULT_SHARP_BULAND_MULT) if state["clarity"] else 0.0))
        + ((base_clean - presence_low) * (presence_mult if state["presence"] else 1.0))
    )

    if state["shrill"]:
        a_sh = 1.0 - np.exp(-2.0 * np.pi * SHRILL_CUTOFF / SAMPLE_RATE)
        sh_low = np.empty_like(audio)
        for ch in range(CHANNELS):
            psh = shrill_low_previous[ch]
            for i in range(n):
                psh += a_sh * (audio[i, ch] - psh)
                sh_low[i, ch] = psh
            shrill_low_previous[ch] = psh
        audio = audio + ((audio - sh_low) * 2.4)

    if state["robot"]:
        r_phases = _robot_phase + (2.0 * np.pi * ROBOT_FREQ_HZ * t)
        audio = ((1.0 - ROBOT_MIX) * audio) + (ROBOT_MIX * audio * np.sin(r_phases)[:, None])
        _robot_phase = float((r_phases[-1] + (2.0 * np.pi * ROBOT_FREQ_HZ / SAMPLE_RATE)) % (2.0 * np.pi))

    db_mult = 10.0 ** (max(MIN_LOUD_DB, min(MAX_LOUD_DB, state["loud_db"])) / 20.0)
    audio = audio * (state["volume"] / 100.0) * state["loudness"] * state["boost"] * db_mult * DEFAULT_SHARP_BULAND_MULT

    if state["echo"]:
        alpha_echo = 1.0 - np.exp(-2.0 * np.pi * SMOOTH_ECHO_CUTOFF / SAMPLE_RATE)
        audio, echo1_position = _apply_smooth_layer(audio, echo1_buffer, ECHO1_SAMPLES, echo1_position, echo1_smooth_prev, 0.22, 0.26, alpha_echo)
        if state["echo_level"] >= 2:
            audio, echo2_position = _apply_smooth_layer(audio, echo2_buffer, ECHO2_SAMPLES, echo2_position, echo2_smooth_prev, 0.20, 0.24, alpha_echo)

    if state["softsaturation"]:
        drive = {1: 1.15, 2: 1.35, 3: 1.60, 4: 1.90, 5: 2.25}[state["sat_level"]]
        audio = (np.tanh((audio / 32767.0) * drive) / np.tanh(drive)) * 32767.0

    return np.clip(audio, -32768.0, 32767.0).astype(np.int16).tobytes()


# ==========================================
# USERBOT VC & ALL COMMAND HANDLERS
# ==========================================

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

    # ==========================================
    # CORE MIC COMMANDS
    # ==========================================
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.(?:mic1|core)$"))
    async def mic_core_handler(event):
        state["mic2"] = state["mic3"] = state["mic4"] = False
        await event.reply("Mic Mode: `RURAL CORE`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.vol(?:\s+(\d+(?:\.\d+)?))?$"))
    async def core_vol_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["volume"] = float(v)
        await event.reply(f"Volume: `{state['volume']}%`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.louddb(?:\s+(\d+(?:\.\d+)?))?$"))
    async def core_louddb_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["loud_db"] = max(MIN_LOUD_DB, min(MAX_LOUD_DB, float(v)))
        await event.reply(f"Loud dB: `{state['loud_db']:.1f} dB`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.loudness(?:\s+(\d+(?:\.\d+)?))?$"))
    async def core_loudness_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["loudness"] = max(MIN_LOUDNESS_MULT, min(MAX_LOUDNESS_MULT, float(v)))
        await event.reply(f"Loudness: `{state['loudness']:.1f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.boost(?:\s+(\d+(?:\.\d+)?))?$"))
    async def core_boost_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["boost"] = max(MIN_BOOST_MULT, min(MAX_BOOST_MULT, float(v)))
        await event.reply(f"Boost: `{state['boost']:.1f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.punch(?:\s+(on|off|[1-5]))?$"))
    async def core_punch_handler(event):
        v = event.pattern_match.group(1)
        if v in ("on", "off"):
            state["punch"] = (v == "on")
        elif v:
            state["punch"] = True
            state["punch_level"] = int(v)
        await event.reply(f"Punch: `{'ON' if state['punch'] else 'OFF'}` (L{state['punch_level']})")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mota(?:\s+(on|off|[1-5]))?$"))
    async def core_mota_handler(event):
        v = event.pattern_match.group(1)
        if v in ("on", "off"):
            state["mota"] = (v == "on")
        elif v:
            state["mota"] = True
            state["mota_level"] = int(v)
        await event.reply(f"Mota: `{'ON' if state['mota'] else 'OFF'}` (L{state['mota_level']})")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.clarity(?:\s+(on|off|[1-5]))?$"))
    async def core_clarity_handler(event):
        v = event.pattern_match.group(1)
        if v in ("on", "off"):
            state["clarity"] = (v == "on")
        elif v:
            state["clarity"] = True
            state["clarity_level"] = int(v)
        await event.reply(f"Clarity: `{'ON' if state['clarity'] else 'OFF'}` (L{state['clarity_level']})")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.presence(?:\s+(on|off|[1-5]))?$"))
    async def core_presence_handler(event):
        v = event.pattern_match.group(1)
        if v in ("on", "off"):
            state["presence"] = (v == "on")
        elif v:
            state["presence"] = True
            state["presence_level"] = int(v)
        await event.reply(f"Presence: `{'ON' if state['presence'] else 'OFF'}` (L{state['presence_level']})")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.bass(?:\s+(on|off|[1-5]))?$"))
    async def core_bass_handler(event):
        v = event.pattern_match.group(1)
        if v in ("on", "off"):
            state["bass"] = (v == "on")
        elif v:
            state["bass"] = True
            state["bass_level"] = int(v)
        await event.reply(f"Bass: `{'ON' if state['bass'] else 'OFF'}` (L{state['bass_level']})")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.sat(?:\s+(on|off|[1-5]))?$"))
    async def core_sat_handler(event):
        v = event.pattern_match.group(1)
        if v in ("on", "off"):
            state["softsaturation"] = (v == "on")
        elif v:
            state["softsaturation"] = True
            state["sat_level"] = int(v)
        await event.reply(f"Saturation: `{'ON' if state['softsaturation'] else 'OFF'}` (L{state['sat_level']})")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.echo(?:\s+(on|off|[1-2]))?$"))
    async def core_echo_handler(event):
        v = event.pattern_match.group(1)
        if v in ("on", "off"):
            state["echo"] = (v == "on")
        elif v:
            state["echo"] = True
            state["echo_level"] = int(v)
        await event.reply(f"Echo: `{'ON' if state['echo'] else 'OFF'}` (L{state['echo_level']})")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.shrill(?:\s+(on|off))?$"))
    async def core_shrill_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["shrill"] = (v == "on")
        await event.reply(f"Core Shrill: `{'ON' if state['shrill'] else 'OFF'}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.robot(?:\s+(on|off))?$"))
    async def core_robot_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["robot"] = (v == "on")
        await event.reply(f"Robot: `{'ON' if state['robot'] else 'OFF'}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.gate(?:\s+(on|off))?$"))
    async def core_gate_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["noise_gate"] = (v == "on")
        await event.reply(f"Noise Gate: `{'ON' if state['noise_gate'] else 'OFF'}` ({state['gate_rms']:.0f} RMS)")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.gaterms(?:\s+(\d+(?:\.\d+)?))?$"))
    async def core_gaterms_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["gate_rms"] = max(MIN_GATE_RMS, min(MAX_GATE_RMS, float(v)))
        await event.reply(f"Gate RMS: `{state['gate_rms']:.0f}`")

    # ==========================================
    # LIMITER TOGGLES (.limiter2 / .limiter3 / .limiter4)
    # ==========================================
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.limiter2(?:\s+(on|off))?$"))
    async def limiter2_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["compressor_limiter"] = (v == "on")
        await event.reply(f"Limiter2: `{'ON' if MIC2_PRESET['compressor_limiter'] else 'OFF'}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.limiter3(?:\s+(on|off))?$"))
    async def limiter3_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC3_PRESET["limiter"] = (v == "on")
        await event.reply(f"Limiter3: `{'ON' if MIC3_PRESET['limiter'] else 'OFF'}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.limiter4(?:\s+(on|off))?$"))
    async def limiter4_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC4_PRESET["limiter"] = (v == "on")
        await event.reply(f"Limiter4: `{'ON' if MIC4_PRESET['limiter'] else 'OFF'}`")

    # ==========================================
    # ALL MIC2 COMMANDS
    # ==========================================
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2(?:\s+(on|off))?$"))
    async def mic2_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["mic2"] = v == "on"
            if state["mic2"]:
                state["mic3"] = state["mic4"] = False
        await event.reply(f"Mic2: `{'ON' if state['mic2'] else 'OFF'}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2gain(?:\s+(-?\d+(?:\.\d+)?))?$"))
    async def mic2gain_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["gain_db"] = float(v)
        await event.reply(f"Mic2 Gain: `{MIC2_PRESET['gain_db']:+.1f} dB`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2gaindrive(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2gaindrive_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["gain_drive"] = max(0.1, float(v))
        await event.reply(f"Mic2 Gain Drive: `{MIC2_PRESET['gain_drive']:.1f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2subcrush(?:\s+(-?\d+(?:\.\d+)?))?$"))
    async def mic2subcrush_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["sub_crush_db"] = float(v)
        await event.reply(f"Mic2 Sub Crush: `{MIC2_PRESET['sub_crush_db']:+.1f} dB`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2trebleedge(?:\s+(-?\d+(?:\.\d+)?))?$"))
    async def mic2trebleedge_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["treble_edge_db"] = float(v)
        await event.reply(f"Mic2 Treble Edge: `{MIC2_PRESET['treble_edge_db']:+.1f} dB`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2bass(?:\s+(-?\d+(?:\.\d+)?))?$"))
    async def mic2bass_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["bass_eq_db"] = float(v)
        await event.reply(f"Mic2 Bass EQ: `{MIC2_PRESET['bass_eq_db']:+.1f} dB`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2trim(?:\s+(-?\d+(?:\.\d+)?))?$"))
    async def mic2trim_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["loudness_trim"] = float(v)
        await event.reply(f"Mic2 Trim: `{MIC2_PRESET['loudness_trim']:.2f}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2loud(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2loud_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["loudness_mult"] = max(MIN_MIC2_UNLIMITED_MULT, float(v))
        await event.reply(f"Mic2 Loud: `{MIC2_PRESET['loudness_mult']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2punch(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2punch_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["punch_mult"] = max(MIN_MIC2_UNLIMITED_MULT, float(v))
        await event.reply(f"Mic2 Punch: `{MIC2_PRESET['punch_mult']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2boost(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2boost_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["boost_mult"] = max(MIN_MIC2_UNLIMITED_MULT, float(v))
        await event.reply(f"Mic2 Boost: `{MIC2_PRESET['boost_mult']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2pitch(?:\s+(-?\d+(?:\.\d+)?))?$"))
    async def mic2pitch_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["pitch_semitones"] = float(v)
        await event.reply(f"Mic2 Pitch: `{MIC2_PRESET['pitch_semitones']:+.1f} st`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2shrill(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2shrill_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["shrill_mult"] = max(MIN_MIC2_UNLIMITED_MULT, float(v))
        await event.reply(f"Mic2 Shrill: `{MIC2_PRESET['shrill_mult']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2bhari(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2bhari_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["bhari_mult"] = max(MIN_MIC2_UNLIMITED_MULT, float(v))
        await event.reply(f"Mic2 Bhari: `{MIC2_PRESET['bhari_mult']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2mota(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2mota_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["mota_mult"] = max(MIN_MIC2_UNLIMITED_MULT, float(v))
        await event.reply(f"Mic2 Mota: `{MIC2_PRESET['mota_mult']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2_1khz(?:\s+(-?\d+(?:\.\d+)?))?$"))
    async def mic2_1khz_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["mid_1khz_eq_db"] = max(MIN_MIC2_1KHZ_DB, min(MAX_MIC2_1KHZ_DB, float(v)))
        await event.reply(f"Mic2 1kHz: `{MIC2_PRESET['mid_1khz_eq_db']:+.1f} dB`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2_8khz(?:\s+(-?\d+(?:\.\d+)?))?$"))
    async def mic2_8khz_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["treble_8khz_eq_db"] = max(MIN_MIC2_8KHZ_DB, min(MAX_MIC2_8KHZ_DB, float(v)))
        await event.reply(f"Mic2 8kHz: `{MIC2_PRESET['treble_8khz_eq_db']:+.1f} dB`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2sat(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2sat_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["saturation_drive"] = float(v)
        await event.reply(f"Mic2 Sat Drive: `{MIC2_PRESET['saturation_drive']:.2f}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2dist(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2dist_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["distortion"] = float(v)
        await event.reply(f"Mic2 Distortion: `{MIC2_PRESET['distortion']:.1f}%`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2ng(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2ng_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["noise_gate"] = float(v)
        await event.reply(f"Mic2 Noise Gate: `{MIC2_PRESET['noise_gate']:.2f}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2nr(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2nr_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["noise_reduction"] = float(v)
        await event.reply(f"Mic2 Noise Reduction: `{MIC2_PRESET['noise_reduction']:.1f}%`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2echo(?:\s+(on|off|\d+(?:\.\d+)?))?(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2echo_handler(event):
        a = event.pattern_match.group(1)
        b = event.pattern_match.group(2)
        if a in ("on", "off"):
            MIC2_PRESET["echo_enabled"] = (a == "on")
        elif a:
            MIC2_PRESET["echo_enabled"] = True
            MIC2_PRESET["echo_mix"] = float(a)
        if b:
            MIC2_PRESET["echo_fb"] = float(b)
        await event.reply(
            f"Mic2 Echo: `{'ON' if MIC2_PRESET['echo_enabled'] else 'OFF'}` | mix `{MIC2_PRESET['echo_mix']:.2f}` | fb `{MIC2_PRESET['echo_fb']:.2f}`"
        )

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2status$"))
    async def mic2status_handler(event):
        await event.reply(
            "**MIC2 STATUS**\n"
            f"• Active: `{'ON' if state['mic2'] else 'OFF'}` | Limiter2: `{'ON' if MIC2_PRESET['compressor_limiter'] else 'OFF'}`\n"
            f"• Gain: `{MIC2_PRESET['gain_db']}dB` | Drive: `{MIC2_PRESET['gain_drive']}x` | Trim: `{MIC2_PRESET['loudness_trim']}`\n"
            f"• Loud/Boost/Punch: `{MIC2_PRESET['loudness_mult']}x` / `{MIC2_PRESET['boost_mult']}x` / `{MIC2_PRESET['punch_mult']}x`\n"
            f"• Bass/Sub/Edge: `{MIC2_PRESET['bass_eq_db']}dB` / `{MIC2_PRESET['sub_crush_db']}dB` / `{MIC2_PRESET['treble_edge_db']}dB`\n"
            f"• 1kHz/8kHz: `{MIC2_PRESET['mid_1khz_eq_db']}dB` / `{MIC2_PRESET['treble_8khz_eq_db']}dB` | Pitch: `{MIC2_PRESET['pitch_semitones']}st`\n"
            f"• Shrill/Bhari/Mota: `{MIC2_PRESET['shrill_mult']}x` / `{MIC2_PRESET['bhari_mult']}x` / `{MIC2_PRESET['mota_mult']}x`"
        )

    # ==========================================
    # ALL MIC3 (DJ10) COMMANDS
    # ==========================================
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3(?:\s+(on|off))?$"))
    async def mic3_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["mic3"] = v == "on"
            if state["mic3"]:
                state["mic2"] = state["mic4"] = False
        await event.reply(f"Mic3: `{'ON' if state['mic3'] else 'OFF'}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3loud(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic3loud_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["mic3_loud"] = max(MIN_MIC3_LOUD_MULT, min(MAX_MIC3_LOUD_MULT, float(v)))
        await event.reply(f"Mic3 Loud: `{state['mic3_loud']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3boost(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic3boost_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["mic3_boost"] = max(MIN_MIC3_UNLIMITED_MULT, float(v))
        await event.reply(f"Mic3 Boost: `{state['mic3_boost']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3drive(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic3drive_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC3_PRESET["khatarnak_drive_mult"] = float(v)
        await event.reply(f"Mic3 Drive: `{MIC3_PRESET['khatarnak_drive_mult']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3punch(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic3punch_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC3_PRESET["khatarnak_bass_punch"] = float(v)
        await event.reply(f"Mic3 Punch: `{MIC3_PRESET['khatarnak_bass_punch']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3bite(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic3bite_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC3_PRESET["khatarnak_presence_bite"] = float(v)
        await event.reply(f"Mic3 Bite: `{MIC3_PRESET['khatarnak_presence_bite']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3edge(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic3edge_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC3_PRESET["khatarnak_treble_edge"] = float(v)
        await event.reply(f"Mic3 Edge: `{MIC3_PRESET['khatarnak_treble_edge']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3deck(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic3deck_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC3_PRESET["dj10_deck_mix"] = float(v)
        await event.reply(f"Mic3 DJ10 Deck Mix: `{MIC3_PRESET['dj10_deck_mix']:.2f}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3echo(?:\s+(\d+(?:\.\d+)?)(?:\s+(\d+(?:\.\d+)?))?)?$"))
    async def mic3echo_handler(event):
        m = event.pattern_match.group(1)
        fb = event.pattern_match.group(2)
        if m:
            MIC3_PRESET["dj10_echo_mix"] = float(m)
        if fb:
            MIC3_PRESET["dj10_echo_fb"] = float(fb)
        await event.reply(f"Mic3 Echo: mix `{MIC3_PRESET['dj10_echo_mix']:.2f}` | fb `{MIC3_PRESET['dj10_echo_fb']:.2f}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3eq\s+(100Hz|200Hz|500Hz|1kHz|2kHz|4kHz|8kHz)\s+(-?\d+(?:\.\d+)?)$"))
    async def mic3eq_handler(event):
        band = event.pattern_match.group(1)
        db = float(event.pattern_match.group(2))
        MIC3_PRESET["eq_db"][band] = db
        await event.reply(f"Mic3 EQ `{band}`: `{db:+.1f} dB`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3status$"))
    async def mic3status_handler(event):
        eq = MIC3_PRESET["eq_db"]
        await event.reply(
            "**MIC3 DJ10 STATUS**\n"
            f"• Active: `{'ON' if state['mic3'] else 'OFF'}` | Limiter3: `{'ON' if MIC3_PRESET['limiter'] else 'OFF'}`\n"
            f"• Loud/Boost/Drive: `{state['mic3_loud']}x` / `{state['mic3_boost']}x` / `{MIC3_PRESET['khatarnak_drive_mult']}x`\n"
            f"• Punch/Bite/Edge: `{MIC3_PRESET['khatarnak_bass_punch']}x` / `{MIC3_PRESET['khatarnak_presence_bite']}x` / `{MIC3_PRESET['khatarnak_treble_edge']}x`\n"
            f"• DJ10 Deck/Echo: `{MIC3_PRESET['dj10_deck_mix']}` / `{MIC3_PRESET['dj10_echo_mix']}` (fb `{MIC3_PRESET['dj10_echo_fb']}`)\n"
            f"• EQ: `100:{eq['100Hz']} 200:{eq['200Hz']} 500:{eq['500Hz']} 1k:{eq['1kHz']} 2k:{eq['2kHz']} 4k:{eq['4kHz']} 8k:{eq['8kHz']}`"
        )

    # ==========================================
    # ALL MIC4 (TEEKHI-MAX) COMMANDS
    # ==========================================
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4(?:\s+(on|off))?$"))
    async def mic4_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["mic4"] = v == "on"
            if state["mic4"]:
                state["mic2"] = state["mic3"] = False
        await event.reply(f"Mic4: `{'ON' if state['mic4'] else 'OFF'}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4pitch(?:\s+(-?\d+(?:\.\d+)?))?$"))
    async def mic4pitch_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC4_PRESET["pitch_semitones"] = float(v)
        await event.reply(f"Mic4 Pitch: `{MIC4_PRESET['pitch_semitones']:+.1f} st`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4thin(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic4thin_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC4_PRESET["thin_shift_ratio"] = float(v)
        await event.reply(f"Mic4 Thin Ratio: `{MIC4_PRESET['thin_shift_ratio']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4bite(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic4bite_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC4_PRESET["teekhi_bite"] = float(v)
        await event.reply(f"Mic4 Teekhi Bite: `{MIC4_PRESET['teekhi_bite']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4ring(?:\s+(\d+(?:\.\d+)?)(?:\s+(\d+(?:\.\d+)?))?)?$"))
    async def mic4ring_handler(event):
        hz = event.pattern_match.group(1)
        mix = event.pattern_match.group(2)
        if hz:
            MIC4_PRESET["ring_hz"] = float(hz)
        if mix:
            MIC4_PRESET["ring_mix"] = float(mix)
        await event.reply(f"Mic4 Ring: `{MIC4_PRESET['ring_hz']:.0f}Hz` | mix `{MIC4_PRESET['ring_mix']:.2f}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4shrill(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic4shrill_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC4_PRESET["shrill_level"] = float(v)
        await event.reply(f"Mic4 Shrill: `{MIC4_PRESET['shrill_level']}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4mota(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic4mota_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC4_PRESET["mota_level"] = float(v)
        await event.reply(f"Mic4 Mota: `{MIC4_PRESET['mota_level']}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4bhari(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic4bhari_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC4_PRESET["bhari_level"] = float(v)
        await event.reply(f"Mic4 Bhari: `{MIC4_PRESET['bhari_level']}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4boost(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic4boost_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC4_PRESET["boost_level"] = float(v)
        await event.reply(f"Mic4 Boost: `{MIC4_PRESET['boost_level']}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4loud(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic4loud_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC4_PRESET["loud_level"] = float(v)
        await event.reply(f"Mic4 Loud: `{MIC4_PRESET['loud_level']}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4echo(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic4echo_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC4_PRESET["echo_level"] = float(v)
        await event.reply(f"Mic4 Echo: `{MIC4_PRESET['echo_level']}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4ng(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic4ng_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC4_PRESET["noisegate_level"] = float(v)
        await event.reply(f"Mic4 Noise Gate: `{MIC4_PRESET['noisegate_level']}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4eqdrive(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic4eqdrive_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC4_PRESET["eq_drive"] = max(1.0, float(v))
        await event.reply(f"Mic4 EQ Drive: `{MIC4_PRESET['eq_drive']:.1f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4eq\s+(35Hz|70Hz|140Hz|280Hz|560Hz|1100Hz|2200Hz|4500Hz|9000Hz|14000Hz)\s+(-?\d+(?:\.\d+)?)$"))
    async def mic4eq_handler(event):
        band = event.pattern_match.group(1)
        db = float(event.pattern_match.group(2))
        MIC4_PRESET["eq_db"][band] = db
        await event.reply(f"Mic4 EQ `{band}`: `{db:+.1f} dB`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4status$"))
    async def mic4status_handler(event):
        eq = MIC4_PRESET["eq_db"]
        await event.reply(
            "**MIC4 STATUS (TEEKHI-MAX)**\n"
            f"• Active: `{'ON' if state['mic4'] else 'OFF'}` | Limiter4: `{'ON' if MIC4_PRESET['limiter'] else 'OFF'}`\n"
            f"• Pitch: `{MIC4_PRESET['pitch_semitones']:+.1f} st` | Thin: `{MIC4_PRESET['thin_shift_ratio']:.2f}x`\n"
            f"• Bite: `{MIC4_PRESET['teekhi_bite']:.2f}x` | Ring: `{MIC4_PRESET['ring_hz']:.0f}Hz` (`{MIC4_PRESET['ring_mix']:.2f}`)\n"
            f"• Loud/Boost/Shrill: `{MIC4_PRESET['loud_level']}` / `{MIC4_PRESET['boost_level']}` / `{MIC4_PRESET['shrill_level']}`\n"
            f"• Mota/Bhari/NG: `{MIC4_PRESET['mota_level']}` / `{MIC4_PRESET['bhari_level']}` / `{MIC4_PRESET['noisegate_level']}`\n"
            f"• Echo: `{MIC4_PRESET['echo_level']}` | EQ Drive: `{MIC4_PRESET['eq_drive']}x`\n"
            f"• EQ: `35:{eq['35Hz']} 70:{eq['70Hz']} 140:{eq['140Hz']} 280:{eq['280Hz']} 560:{eq['560Hz']} 1.1k:{eq['1100Hz']} 2.2k:{eq['2200Hz']} 4.5k:{eq['4500Hz']} 9k:{eq['9000Hz']} 14k:{eq['14000Hz']}`"
        )

    # ==========================================
    # SS (WITH LIVE VOICE RELAY) & FORWARD
    # ==========================================
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.ss(?:\s+(on|off))?$"))
    async def ss_handler(event):
        arg = event.pattern_match.group(1)
        if not arg:
            await event.reply(f"Screen Share: `{'ON' if state['ss_active'] else 'OFF'}`")
            return
        if not state["active"] or state["target"] is None:
            await event.reply("Session inactive.")
            return
        target = state["target"]
        source = state["source"]
        if arg == "off":
            async with audio_lock:
                await _apply_target_stream(u_calls, target, build_target_stream(with_ss=False))
                for chat_id in (target, source):
                    if chat_id is not None:
                        try:
                            await maybe_await(u_calls.record(chat_id, RecordStream(True, AUDIO_PARAMETERS)))
                        except Exception:
                            pass
            state["ss_active"] = False
            await event.reply("Screen Share OFF (Audio Relay Active)")
            return
        msg = await event.reply("Building WebRTC-safe 15-min loop from `rural_ss_loop.mp4`...")
        video_path = await ensure_ss_video()
        async with audio_lock:
            await _apply_target_stream(u_calls, target, build_target_stream(with_ss=True, video_path=video_path))
            for chat_id in (target, source):
                if chat_id is not None:
                    try:
                        await maybe_await(u_calls.record(chat_id, RecordStream(True, AUDIO_PARAMETERS)))
                    except Exception:
                        pass
        state["ss_active"] = True
        await msg.edit("Screen Share ON + Voice Relay LIVE")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.status$"))
    async def user_status_handler(event):
        await event.reply(
            f"RURAL VC • `{current_date_label()}` • `{'LIVE' if state['active'] else 'STANDBY'}` • `{active_mic_mode_label()}` • SS `{'ON' if state['ss_active'] else 'OFF'}`"
        )

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.forward\s+(-?\d+)\s+(-?\d+)$"))
    async def forward_handler(event):
        if state["active"]:
            await event.reply("Already running.")
            return
        target = int(event.pattern_match.group(1))
        source = int(event.pattern_match.group(2))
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
            telemetry["mic_enabled"] = True
            await msg.edit("Connected.")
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
        telemetry["mic_enabled"] = False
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
        state["active"] = state["ss_active"] = state["mic2"] = state["mic3"] = state["mic4"] = False
        state["source"] = state["target"] = None
        telemetry["mic_enabled"] = False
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
