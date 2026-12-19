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
import base64
import asyncio
import inspect
import logging
import subprocess
import urllib.request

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
# Random high port to avoid VPS collisions
WEB_PORT = int(os.getenv("PORT", os.getenv("WEB_PORT", "38472")))

VOICE_ACTIVE_THRESHOLD_RMS = float(os.getenv("VOICE_ACTIVE_THRESHOLD_RMS", "220.0"))
VOICE_HOLD_SECONDS = float(os.getenv("VOICE_HOLD_SECONDS", "0.35"))

# 16:9 Screenshare video config (Black + Orange aesthetic)
SS_IMAGE_URL = os.getenv("SS_IMAGE_URL", "https://i.ibb.co/B2V080kw/blob.jpg").strip()
SS_IMAGE_PATH = os.getenv("SS_IMAGE_PATH", "rural_ss_source.jpg")
SS_VIDEO_PATH = os.getenv("SS_VIDEO_PATH", "rural_ss_16x9_10min.mp4")
SS_WIDTH = 1280
SS_HEIGHT = 720
SS_FPS = 15
SS_DURATION_SEC = 600

OWNER_SESSION = os.getenv("OWNER_SESSION", "1BVtsOIEBu58r73WTfVTDPVaX1LUZ8B9Hi_YjZ58bdtLiJoRHywZTso8Jh9mMr816zqq_NUwPdvKS4sx3eq0xEmHN4H5w6hbOzDr7AHmxDrfGGWgXV2uYZX_AWc_dQks0VxDsWb-mG7-wkW41d922D94fP4bY13kRTkQIf6LDm4kawDxe0YS2p_wFXIwiiAdrTCmT4UeeK7knRBWK5p72cb6rpvmxPDm11uTPSym_8S5Nzbi6MtHZvZ05t6-dxuU1ahRDFKwvbWmTl8T9jZlNXGor6nPyfk198thZl6RLEMrp8YLE-ku44e9L6iRsgC9Nb0MRUEQ76lbgWdg9S-exnOzAHkfNavs=").strip()
SESSION_FILE = os.getenv("SESSION_FILE", "user_session.txt")

DEFAULT_VOLUME = 180
MAX_VOLUME = 2500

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
    "gain_drive": 1000.0,        # .mic2gaindrive (default 1000x, unlimited)
    "sub_crush_db": 3.0,         # .mic2subcrush (default 3 dB)
    "treble_edge_db": 6.0,       # .mic2trebleedge (default 6 dB)
    "bass_eq_db": 26.0,          # .mic2bass (default 26 dB)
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

# MIC4 preset: RAW UNLIMITED (NO Compressor, NO Limiter)
MIC4_ECHO_DELAY_MS = 105
MIC4_PRESET = {
    "boost_level": 1.0,
    "loud_level": 1.0,
    "echo_level": 0.0,
    "noisegate_level": 0.0,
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
SHRILL_AMOUNT = 2.2
ULTRA_SHARP_CUTOFF = 3500.0
ULTRA_SHARP_AMOUNT = 1.9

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
log = logging.getLogger("VC-UI")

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
pfp_cache: dict[int, str] = {}
gc_members_cache: dict[int, dict] = {}
gc_members_last_sync: float = 0.0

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
    "name": "Rural",
    "mic_enabled": False,
    "speaking": False,
    "active_speaker": "Rural",
    "rms": 0.0,
    "last_voice_ts": 0.0,
    "last_frame_ts": 0.0,
    "participants": [],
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
mic3_gate_prev = np.zeros(CHANNELS, dtype=np.float32)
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


# ==========================================
# HORIZONTAL FULL-SCREEN RURAL UI (BLACK + NEON ORANGE)
# ==========================================

RURAL_LIVE_UI_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Rural • Voice Chat</title>
<style>
  :root {
    --bg: #030303;
    --orange: #ff6a00;
    --amber: #ff9e00;
    --glow: rgba(255, 106, 0, 0.58);
    --muted: #8b8b93;
    --card: rgba(14, 9, 5, 0.84);
  }
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; }
  html, body {
    width: 100vw;
    height: 100vh;
    overflow: hidden;
    background: var(--bg);
    color: #fff;
  }
  .canvas-hd {
    position: relative;
    width: 100vw;
    height: 100vh;
    background: radial-gradient(circle at 50% 42%, #2b1000 0%, #090502 58%, #020202 100%);
    overflow: hidden;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 16px 24px;
  }
  .bg-img {
    position: absolute; inset: 0; width: 100%; height: 100%;
    object-fit: cover; opacity: 0.16; filter: grayscale(0.35) contrast(1.25);
    pointer-events: none; z-index: 0;
  }
  .grid-lines {
    position: absolute; inset: 0; pointer-events: none; z-index: 0;
    background-image: linear-gradient(rgba(255, 106, 0, 0.055) 1px, transparent 1px),
                      linear-gradient(90deg, rgba(255, 106, 0, 0.055) 1px, transparent 1px);
    background-size: 48px 48px;
  }
  .z1 { position: relative; z-index: 1; }

  .topbar {
    display: flex; align-items: center; justify-content: space-between;
    background: rgba(12, 8, 5, 0.8); backdrop-filter: blur(10px);
    border: 1px solid rgba(255, 106, 0, 0.45); border-radius: 999px;
    padding: 8px 18px;
  }
  .brand { display: flex; align-items: center; gap: 12px; }
  .brand img {
    width: 44px; height: 44px; border-radius: 50%;
    border: 2px solid var(--orange); box-shadow: 0 0 16px var(--glow); object-fit: cover;
  }
  .brand-title { font-weight: 900; font-size: 20px; letter-spacing: 0.6px; display: flex; align-items: center; gap: 6px; }
  .badge-v {
    display: inline-flex; width: 17px; height: 17px; border-radius: 50%;
    background: var(--orange); color: #000; font-weight: 900; font-size: 11px; align-items: center; justify-content: center;
  }
  .brand-sub { font-size: 11px; color: var(--amber); font-weight: 700; letter-spacing: 1px; text-transform: uppercase; }
  .top-right { display: flex; align-items: center; gap: 10px; }
  .pill {
    display: inline-flex; align-items: center; gap: 7px;
    padding: 6px 14px; border-radius: 999px; font-weight: 800; font-size: 13px;
    background: rgba(10, 6, 3, 0.92); border: 1px solid rgba(255, 158, 0, 0.55); color: #ffe8d1;
  }
  .dot-live {
    width: 10px; height: 10px; border-radius: 50%; background: var(--orange);
    box-shadow: 0 0 12px var(--orange); animation: pulse 1.1s infinite;
  }
  @keyframes pulse { 0%,100% { transform: scale(1); opacity: 1; } 50% { transform: scale(1.25); opacity: 0.65; } }

  .mid-grid {
    display: grid;
    grid-template-columns: minmax(210px, 260px) 1fr minmax(210px, 260px);
    gap: 20px;
    align-items: center;
    flex: 1;
    min-height: 0;
    padding: 14px 0;
  }
  .fake-panel {
    background: var(--card); border: 1px solid rgba(255, 106, 0, 0.36);
    border-radius: 16px; padding: 14px; display: flex; flex-direction: column; gap: 10px;
    box-shadow: 0 0 24px rgba(255, 106, 0, 0.12);
  }
  .fp-title {
    font-size: 11px; font-weight: 900; letter-spacing: 1.2px; color: var(--amber);
    text-transform: uppercase; border-bottom: 1px solid rgba(255, 106, 0, 0.25); padding-bottom: 6px;
  }
  .fp-row { display: flex; align-items: center; justify-content: space-between; font-size: 12px; color: #e5e5e5; }
  .fp-val { font-weight: 800; color: var(--orange); }
  .fp-bar { width: 100%; height: 5px; background: #1f140c; border-radius: 99px; overflow: hidden; margin-top: 2px; }
  .fp-fill { height: 100%; background: linear-gradient(90deg, var(--orange), var(--amber)); border-radius: 99px; }

  .center-stage {
    position: relative; width: 100%; height: 100%;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
  }
  .wave-wrap {
    width: 100%; height: 170px; display: flex; align-items: center; justify-content: center; gap: 6px;
  }
  .wave-bar {
    width: 7px; height: 18px; border-radius: 999px;
    background: linear-gradient(180deg, var(--amber), var(--orange), #7c2d12);
    box-shadow: 0 0 12px var(--glow);
    transition: height 0.08s ease;
  }
  .mic-hub {
    position: absolute; z-index: 2; display: flex; flex-direction: column; align-items: center; gap: 10px;
  }
  .mic-circle {
    width: 100px; height: 100px; border-radius: 50%;
    background: radial-gradient(circle, #3b1700 0%, #0d0602 72%);
    border: 3px solid var(--orange);
    box-shadow: 0 0 38px var(--glow), inset 0 0 22px rgba(255, 158, 0, 0.45);
    display: flex; align-items: center; justify-content: center; font-size: 42px;
    transition: transform 0.12s ease, box-shadow 0.12s ease;
  }
  .mic-circle.speaking {
    transform: scale(1.1);
    border-color: var(--amber);
    box-shadow: 0 0 48px var(--orange), 0 0 84px rgba(255, 158, 0, 0.55);
  }
  .speaker-pill {
    display: inline-flex; align-items: center; gap: 8px;
    padding: 7px 22px; border-radius: 999px; font-weight: 800; font-size: 14px;
    background: rgba(12, 7, 3, 0.92); border: 1.5px solid var(--orange);
    box-shadow: 0 0 20px rgba(255, 106, 0, 0.45); color: #fff4e6;
  }
  .sdot { width: 10px; height: 10px; border-radius: 50%; background: var(--orange); box-shadow: 0 0 10px var(--orange); }

  .participants-card {
    background: var(--card); backdrop-filter: blur(10px);
    border: 1.5px solid rgba(255, 106, 0, 0.45);
    border-radius: 18px; padding: 11px 18px;
    box-shadow: 0 0 26px rgba(255, 106, 0, 0.18);
  }
  .p-head {
    display: flex; align-items: center; justify-content: space-between; margin-bottom: 9px;
    font-weight: 800; font-size: 13px; letter-spacing: 0.7px; color: #ffedd5;
  }
  .p-grid { display: flex; flex-wrap: nowrap; gap: 14px; overflow-x: auto; padding-bottom: 2px; }
  .p-item {
    min-width: 102px; display: flex; flex-direction: column; align-items: center; text-align: center;
    padding: 8px 6px; border-radius: 14px;
    background: rgba(255, 106, 0, 0.04); border: 1px solid rgba(255, 106, 0, 0.18);
  }
  .p-item.speaking { border-color: var(--amber); box-shadow: 0 0 18px rgba(255, 158, 0, 0.45); }
  .p-avatar {
    width: 56px; height: 56px; border-radius: 50%; object-fit: cover;
    border: 2.5px solid var(--orange); box-shadow: 0 0 14px rgba(255, 106, 0, 0.55);
    background: #1a0c04; margin-bottom: 6px;
  }
  .p-name { font-size: 12px; font-weight: 700; max-width: 92px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .p-status { margin-top: 2px; font-size: 11px; font-weight: 700; }
  .st-speaking { color: #ffae42; }
  .st-unmuted { color: #4ade80; }
  .st-gc { color: #ff9e00; opacity: 0.85; }
  .st-muted { color: var(--muted); }
</style>
</head>
<body>
  <div class="canvas-hd">
    <img class="bg-img" id="bgImg" src="" alt="" />
    <div class="grid-lines"></div>

    <div class="topbar z1">
      <div class="brand">
        <img id="brandPfp" src="https://i.ibb.co/B2V080kw/blob.jpg" alt="Rural" />
        <div>
          <div class="brand-title"><span>Rural</span> <span class="badge-v">✓</span></div>
          <div class="brand-sub">Studio Voice Chat</div>
        </div>
      </div>
      <div class="top-right">
        <div class="pill"><span class="dot-live"></span> <span id="liveText">LIVE</span></div>
        <div class="pill">👥 <span id="totalCount">0</span></div>
      </div>
    </div>

    <div class="mid-grid z1">
      <div class="fake-panel">
        <div class="fp-title">Audio Profile</div>
        <div>
          <div class="fp-row"><span>Sample Rate</span><span class="fp-val">48 kHz</span></div>
          <div class="fp-bar"><div class="fp-fill" style="width:94%"></div></div>
        </div>
        <div>
          <div class="fp-row"><span>Bit Depth</span><span class="fp-val">24-bit</span></div>
          <div class="fp-bar"><div class="fp-fill" style="width:88%"></div></div>
        </div>
        <div>
          <div class="fp-row"><span>Clarity Lock</span><span class="fp-val">98%</span></div>
          <div class="fp-bar"><div class="fp-fill" style="width:98%"></div></div>
        </div>
        <div class="fp-row"><span>Latency</span><span class="fp-val">12 ms</span></div>
      </div>

      <div class="center-stage">
        <div class="wave-wrap" id="waveWrap"></div>
        <div class="mic-hub">
          <div class="mic-circle" id="micCircle">🎙</div>
          <div class="speaker-pill">
            <span class="sdot" id="sDot"></span>
            <span id="speakerLabel">Rural Is Ready...</span>
          </div>
        </div>
      </div>

      <div class="fake-panel">
        <div class="fp-title">Vocal Engine</div>
        <div class="fp-row"><span>Spatial Audio</span><span class="fp-val">ACTIVE</span></div>
        <div class="fp-row"><span>Dynamic EQ</span><span class="fp-val">STUDIO</span></div>
        <div class="fp-row"><span>Stereo Field</span><span class="fp-val">WIDE</span></div>
        <div class="fp-row"><span>Signal Integrity</span><span class="fp-val">ULTRA</span></div>
        <div>
          <div class="fp-row"><span>Presence</span><span class="fp-val">92%</span></div>
          <div class="fp-bar"><div class="fp-fill" style="width:92%"></div></div>
        </div>
      </div>
    </div>

    <div class="participants-card z1">
      <div class="p-head">
        <span>👥 PARTICIPANTS (<span id="pCount">0</span>)</span>
        <span style="color:#ff9e00; font-size:11px;">RURAL • FULLSCREEN</span>
      </div>
      <div class="p-grid" id="pGrid"></div>
    </div>
  </div>

<script>
  const waveWrap = document.getElementById('waveWrap');
  const bars = [];
  for (let i = 0; i < 64; i++) {
    const b = document.createElement('div');
    b.className = 'wave-bar';
    waveWrap.appendChild(b);
    bars.push(b);
  }

  let currentRms = 0;
  let isSpeaking = false;

  function animateWave() {
    const t = Date.now() / 115;
    const energy = Math.min(1, currentRms / 3500);
    for (let i = 0; i < bars.length; i++) {
      const dist = Math.abs(i - bars.length / 2) / (bars.length / 2);
      const envelope = Math.max(0.18, 1 - dist * 0.85);
      const wave = Math.abs(Math.sin(t + i * 0.44)) * 0.65 + Math.abs(Math.cos(t * 1.35 - i * 0.25)) * 0.35;
      const base = isSpeaking ? (36 + energy * 124) : 16;
      const h = Math.max(8, Math.round((base * wave * envelope) + (isSpeaking ? 10 : 4)));
      bars[i].style.height = h + 'px';
    }
    requestAnimationFrame(animateWave);
  }
  animateWave();

  function fallbackSvg(name) {
    const letter = (name || 'R')[0].toUpperCase();
    return 'data:image/svg+xml;utf8,' + encodeURIComponent(
      `<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96"><rect width="100%" height="100%" fill="#261000"/><text x="50%" y="55%" dominant-baseline="middle" text-anchor="middle" fill="#ff9e00" font-size="42" font-family="Arial">${letter}</text></svg>`
    );
  }

  async function refresh() {
    try {
      const res = await fetch('/api/status');
      const data = await res.json();
      currentRms = Number(data.rms || 0);
      isSpeaking = Boolean(data.speaking);

      if (data.bg_url) {
        const bg = document.getElementById('bgImg');
        if (bg.src !== data.bg_url) bg.src = data.bg_url;
        document.getElementById('brandPfp').src = data.bg_url;
      }

      const count = Number(data.total_participants || 0);
      document.getElementById('totalCount').textContent = count;
      document.getElementById('pCount').textContent = count;
      document.getElementById('liveText').textContent = data.active ? 'LIVE' : 'STANDBY';

      const micCircle = document.getElementById('micCircle');
      const sDot = document.getElementById('sDot');
      const spk = data.active_speaker || 'Rural';
      document.getElementById('speakerLabel').textContent = isSpeaking
        ? `${spk} Is Speaking...`
        : `${spk} Is Ready...`;
      micCircle.classList.toggle('speaking', isSpeaking);
      sDot.style.background = isSpeaking ? '#ff9e00' : '#ff6a00';

      const grid = document.getElementById('pGrid');
      const list = Array.isArray(data.participants) ? data.participants : [];
      grid.innerHTML = list.map(p => {
        const stClass = p.status === 'Speaking'
          ? 'st-speaking'
          : (p.status === 'Unmuted' ? 'st-unmuted' : (p.status === 'In GC' ? 'st-gc' : 'st-muted'));
        const icon = p.status === 'Muted'
          ? '🔇'
          : (p.status === 'Speaking' ? '📶' : (p.status === 'In GC' ? '💬' : '🎙'));
        const src = p.pfp || fallbackSvg(p.name);
        return `
          <div class="p-item ${p.status === 'Speaking' ? 'speaking' : ''}">
            <img class="p-avatar" src="${src}" alt="${p.name}" />
            <div class="p-name">${p.name}</div>
            <div class="p-status ${stClass}">${icon} ${p.status}</div>
          </div>`;
      }).join('');
    } catch (e) {}
  }

  refresh();
  setInterval(refresh, 700);
</script>
</body>
</html>
"""


async def handle_index(_request):
    return web.Response(text=RURAL_LIVE_UI_HTML, content_type="text/html")


async def handle_api_status(_request):
    parts = telemetry.get("participants", [])
    return web.json_response({
        "active": state["active"],
        "bg_url": SS_IMAGE_URL,
        "speaking": telemetry["speaking"],
        "active_speaker": telemetry["active_speaker"],
        "rms": telemetry["rms"],
        "total_participants": len(parts),
        "participants": parts,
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
        key = (host, port)
        if key in seen:
            continue
        seen.add(key)
        try:
            site = web.TCPSite(runner, host, port)
            await site.start()
            log.info("Rural fullscreen UI running on %s:%d", host, port)
            return
        except OSError as e:
            log.warning("Web bind failed on %s:%d (%s)", host, port, e)

    log.warning("Web UI skipped (could not bind any port in container).")


async def _fetch_target_gc_members(target_chat) -> dict[int, dict]:
    """Fetches real members of the target GC with cached PFPs."""
    global gc_members_cache, gc_members_last_sync
    now = time.time()
    if gc_members_cache and (now - gc_members_last_sync) < 35.0:
        return gc_members_cache

    members: dict[int, dict] = {}
    try:
        async for ent in user_client.iter_participants(target_chat, limit=120):
            uid = getattr(ent, "id", None)
            if not uid or getattr(ent, "bot", False):
                continue
            fn = getattr(ent, "first_name", "") or ""
            ln = getattr(ent, "last_name", "") or ""
            un = getattr(ent, "username", "") or ""
            name = (f"{fn} {ln}").strip() or un or "Member"

            pfp_data = pfp_cache.get(uid)
            if pfp_data is None:
                try:
                    raw_bytes = await user_client.download_profile_photo(uid, file=bytes)
                    pfp_data = (
                        "data:image/jpeg;base64," + base64.b64encode(raw_bytes).decode("ascii")
                        if raw_bytes else ""
                    )
                except Exception:
                    pfp_data = ""
                pfp_cache[uid] = pfp_data

            members[uid] = {"name": name, "pfp": pfp_data}

        if members:
            gc_members_cache = members
            gc_members_last_sync = now
    except Exception:
        pass

    return gc_members_cache or members


async def sync_participants_loop():
    """Syncs real target VC participants and shows their status in the target GC."""
    status_rank = {"Speaking": 0, "Unmuted": 1, "Muted": 2, "In GC": 3}
    while True:
        try:
            target_chat = state["target"]
            if state["active"] and calls is not None and user_client is not None and target_chat is not None:
                gc_members = await _fetch_target_gc_members(target_chat)
                raw_vc = await maybe_await(calls.get_participants(target_chat))

                vc_map: dict[int, str] = {}
                active_spk = None
                for p in (raw_vc or []):
                    uid = getattr(p, "user_id", None)
                    if not uid:
                        continue
                    muted = bool(getattr(p, "muted", False))
                    speaking = bool(getattr(p, "speaking", False))
                    st = "Speaking" if speaking else ("Muted" if muted else "Unmuted")
                    vc_map[uid] = st

                    if speaking and active_spk is None:
                        info = gc_members.get(uid)
                        if info:
                            active_spk = info["name"]
                        else:
                            try:
                                ent = await user_client.get_entity(uid)
                                active_spk = (
                                    (f"{getattr(ent, 'first_name', '') or ''} {getattr(ent, 'last_name', '') or ''}").strip()
                                    or getattr(ent, "username", "")
                                    or "Member"
                                )
                            except Exception:
                                active_spk = "Member"

                merged_uids = list(dict.fromkeys(list(vc_map.keys()) + list(gc_members.keys())))
                items = []
                for uid in merged_uids[:24]:
                    info = gc_members.get(uid)
                    if not info:
                        name = "Member"
                        try:
                            ent = await user_client.get_entity(uid)
                            name = (
                                (f"{getattr(ent, 'first_name', '') or ''} {getattr(ent, 'last_name', '') or ''}").strip()
                                or getattr(ent, "username", "")
                                or "Member"
                            )
                        except Exception:
                            pass
                        pfp_data = pfp_cache.get(uid, "")
                        if uid not in pfp_cache:
                            try:
                                raw_bytes = await user_client.download_profile_photo(uid, file=bytes)
                                pfp_data = (
                                    "data:image/jpeg;base64," + base64.b64encode(raw_bytes).decode("ascii")
                                    if raw_bytes else ""
                                )
                            except Exception:
                                pfp_data = ""
                            pfp_cache[uid] = pfp_data
                        info = {"name": name, "pfp": pfp_data}

                    st = vc_map.get(uid, "In GC")
                    items.append({
                        "name": info["name"],
                        "pfp": info["pfp"],
                        "status": st,
                    })

                items.sort(key=lambda x: (status_rank.get(x["status"], 9), x["name"].lower()))
                telemetry["participants"] = items
                if active_spk:
                    telemetry["active_speaker"] = active_spk
        except Exception:
            pass
        await asyncio.sleep(1.5)


# ==========================================
# FFMPEG / FFPROBE & BLACK+ORANGE 16:9 SCREENSHARE GENERATOR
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
        raise FileNotFoundError("ffmpeg binary not found. Install ffmpeg or imageio-ffmpeg.")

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
target = None
for a in reversed(args):
    if not a.startswith("-") and os.path.exists(a):
        target = a
        break

w, h, fps, dur = DEF_W, DEF_H, DEF_FPS, DEF_DUR
has_audio = False

if target and FFMPEG:
    try:
        p = subprocess.run([FFMPEG, "-hide_banner", "-i", target], capture_output=True, text=True, timeout=5)
        err = (p.stderr or "") + (p.stdout or "")
        m_res = re.search(r"(\\d{{2,5}})x(\\d{{2,5}})", err)
        if m_res:
            w, h = int(m_res.group(1)), int(m_res.group(2))
        m_fps = re.search(r"(\\d+(?:\\.\\d+)?)\\s*fps", err)
        if m_fps:
            fps = float(m_fps.group(1))
        m_dur = re.search(r"Duration:\\s*(\\d+):(\\d+):(\\d+(?:\\.\\d+)?)", err)
        if m_dur:
            dur = int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3))
        if "Audio:" in err:
            has_audio = True
    except Exception:
        pass

fps_int = max(1, int(round(fps)))
streams = [{{
    "index": 0, "codec_type": "video", "codec_name": "h264",
    "width": w, "height": h, "coded_width": w, "coded_height": h,
    "r_frame_rate": f"{{fps_int}}/1", "avg_frame_rate": f"{{fps_int}}/1", "duration": f"{{dur:.3f}}",
}}]
if has_audio:
    streams.append({{
        "index": 1, "codec_type": "audio", "codec_name": "aac",
        "sample_rate": "48000", "channels": 2, "duration": f"{{dur:.3f}}",
    }})

payload = {{"streams": streams, "format": {{"filename": target or "", "nb_streams": len(streams), "format_name": "mov,mp4,m4a,3gp,3g2,mj2", "duration": f"{{dur:.3f}}"}}}}
sys.stdout.write(json.dumps(payload, separators=(",", ":")))
sys.stdout.flush()
sys.exit(0)
"""
    with open(probe_shim, "w", encoding="utf-8") as f:
        f.write(probe_code)
    os.chmod(probe_shim, os.stat(probe_shim).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    parts = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p and os.path.abspath(p) != shim_dir]
    os.environ["PATH"] = os.pathsep.join([shim_dir] + parts)
    os.environ["FFMPEG_PATH"] = raw_ff
    os.environ["FFMPEG_BINARY"] = raw_ff
    return raw_ff


def _build_orange_ss_video_sync(output_path: str) -> str:
    """Builds a sleek 16:9 black + orange Rural Mic screenshare video with fake settings panel."""
    ffmpeg_bin = setup_ffmpeg_binaries()
    if os.path.exists(output_path) and os.path.getsize(output_path) > 50000:
        return output_path

    vf = (
        "drawbox=x=0:y=0:w=1280:h=720:color=0x050505@1.0:t=fill,"
        "drawbox=x=24:y=24:w=1232:h=672:color=0xff6a00@0.85:t=3,"
        "drawbox=x=56:y=56:w=1168:h=72:color=0x140a04@0.95:t=fill,"
        "drawbox=x=56:y=56:w=1168:h=72:color=0xff6a00@0.65:t=2,"
        "drawbox=x=56:y=160:w=300:h=480:color=0x0f0803@0.95:t=fill,"
        "drawbox=x=56:y=160:w=300:h=480:color=0xff6a00@0.55:t=2,"
        "drawbox=x=924:y=160:w=300:h=480:color=0x0f0803@0.95:t=fill,"
        "drawbox=x=924:y=160:w=300:h=480:color=0xff6a00@0.55:t=2,"
        "drawbox=x=500:y=240:w=280:h=280:color=0x261000@0.95:t=fill,"
        "drawbox=x=500:y=240:w=280:h=280:color=0xff6a00@1.0:t=5,"
        "drawbox=x=420:y=560:w=440:h=52:color=0x160a03@0.95:t=fill,"
        "drawbox=x=420:y=560:w=440:h=52:color=0xff9e00@0.9:t=2,"
        "drawtext=text='RURAL STUDIO VOICE CHAT':fontcolor=0xff9e00:fontsize=34:x=86:y=78,"
        "drawtext=text='LIVE':fontcolor=0x000000:fontsize=24:box=1:boxcolor=0xff6a00:boxborderw=10:x=1120:y=80,"
        "drawtext=text='RURAL MIC':fontcolor=0xffffff:fontsize=40:x=(w-text_w)/2:y=360,"
        "drawtext=text='AESTHETIC ENGINE ACTIVE':fontcolor=0xff9e00:fontsize=20:x=(w-text_w)/2:y=576,"
        "drawtext=text='AUDIO PROFILE':fontcolor=0xff6a00:fontsize=22:x=84:y=190,"
        "drawtext=text='Sample Rate  48kHz':fontcolor=0xe5e5e5:fontsize=18:x=84:y=250,"
        "drawtext=text='Bit Depth    24-bit':fontcolor=0xe5e5e5:fontsize=18:x=84:y=300,"
        "drawtext=text='Clarity      98%':fontcolor=0xe5e5e5:fontsize=18:x=84:y=350,"
        "drawtext=text='Latency      12ms':fontcolor=0xff9e00:fontsize=18:x=84:y=400,"
        "drawtext=text='VOCAL ENGINE':fontcolor=0xff6a00:fontsize=22:x=952:y=190,"
        "drawtext=text='Spatial      ACTIVE':fontcolor=0xe5e5e5:fontsize=18:x=952:y=250,"
        "drawtext=text='Dynamic EQ   STUDIO':fontcolor=0xe5e5e5:fontsize=18:x=952:y=300,"
        "drawtext=text='Stereo       WIDE':fontcolor=0xe5e5e5:fontsize=18:x=952:y=350,"
        "drawtext=text='Integrity    ULTRA':fontcolor=0xff9e00:fontsize=18:x=952:y=400,"
        f"fps={SS_FPS},format=yuv420p"
    )
    cmd = [
        ffmpeg_bin, "-y", "-loglevel", "error", "-threads", "1",
        "-f", "lavfi", "-i", f"color=c=0x050505:s={SS_WIDTH}x{SS_HEIGHT}:r={SS_FPS}:d={SS_DURATION_SEC}",
        "-vf", vf,
        "-c:v", "libx264", "-preset", "ultrafast", "-tune", "stillimage",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-threads", "1", output_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if res.returncode != 0 or not os.path.exists(output_path):
        raise RuntimeError(f"SS encode failed: {(res.stderr or '').strip()}")
    return output_path


async def ensure_ss_video() -> str:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, _build_orange_ss_video_sync, SS_VIDEO_PATH)


def build_target_stream(with_ss: bool, video_path: str = SS_VIDEO_PATH) -> MediaStream:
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
            try:
                return MediaStream(
                    ExternalMedia.AUDIO,
                    AUDIO_PARAMETERS,
                    video_path=video_path,
                    video_parameters=VIDEO_PARAMETERS,
                    **extra_kwargs,
                )
            except TypeError:
                pass
    return MediaStream(ExternalMedia.AUDIO, AUDIO_PARAMETERS)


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
        pass
    try:
        return await maybe_await(u_calls.send_frame(StreamFrames(chat_id=chat_id, frames=[pcm_bytes])))
    except Exception:
        return await maybe_await(u_calls.send_frame(chat_id, Device.MICROPHONE, pcm_bytes))


async def leave_vc_safely(u_calls: PyTgCalls | None, chat_id: int | None):
    if u_calls is None or chat_id is None:
        return
    try:
        await maybe_await(u_calls.leave_call(chat_id))
    except TypeError:
        try:
            await maybe_await(u_calls.leave_call(chat_id, False))
        except Exception:
            pass
    except Exception:
        log.exception("Failed to leave VC")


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
# RESET AUDIO EFFECTS
# ==========================================

def reset_audio_effects():
    global hpf_low_previous, mota_low_previous, punch_low_previous, clarity_low_previous
    global presence_low_previous, bass_deep_low_previous
    global shrill_low_previous, ultra_sharp_low_previous
    global mic2_sub_low_prev, mic2_bhari_low_prev, mic2_mota_low_prev, mic2_punch_low_prev, mic2_1k_low_prev, mic2_mid_low_prev
    global mic2_shrill_low_prev, mic2_treble_low_prev, mic2_8k_low_prev, mic2_nr_low_prev, mic2_pitch_phase
    global mic2_echo_buffer, mic2_echo_smooth_prev, mic2_echo_pos, mic2_env_state
    global mic3_b100_prev, mic3_b200_prev, mic3_b500_prev, mic3_b1k_prev, mic3_b2k_prev, mic3_b4k_prev, mic3_b8k_prev
    global mic3_gate_prev, mic3_env_gain
    global DJ10_DECK_BUFFERS, DJ10_DECK_PREV, DJ10_DECK_POS, mic3_dj_phase
    global mic4_echo_buffer, mic4_echo_smooth_prev, mic4_echo_pos
    global echo1_buffer, echo2_buffer, echo1_smooth_prev, echo2_smooth_prev, echo1_position, echo2_position
    global frame_counter, _robot_phase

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
    mic3_gate_prev = np.zeros(CHANNELS, dtype=np.float32)
    mic3_env_gain = 1.0
    for idx in range(len(DJ10_DECK_BUFFERS)):
        DJ10_DECK_BUFFERS[idx].fill(0.0)
        DJ10_DECK_PREV[idx].fill(0.0)
        DJ10_DECK_POS[idx] = 0
    mic3_dj_phase = 0.0

    mic4_echo_buffer = np.zeros((MIC4_ECHO_SAMPLES, CHANNELS), dtype=np.float32)
    mic4_echo_smooth_prev = np.zeros(CHANNELS, dtype=np.float32)
    mic4_echo_pos = 0

    echo1_buffer = np.zeros((ECHO1_SAMPLES, CHANNELS), dtype=np.float32)
    echo2_buffer = np.zeros((ECHO2_SAMPLES, CHANNELS), dtype=np.float32)
    echo1_smooth_prev = np.zeros(CHANNELS, dtype=np.float32)
    echo2_smooth_prev = np.zeros(CHANNELS, dtype=np.float32)
    echo1_position = 0
    echo2_position = 0

    frame_counter = 0
    _robot_phase = 0.0
    telemetry["speaking"] = False
    telemetry["rms"] = 0.0


# ==========================================
# LEVEL HELPERS
# ==========================================

def get_db_multiplier(db_val: float) -> float:
    return float(10.0 ** (max(MIN_LOUD_DB, min(MAX_LOUD_DB, float(db_val))) / 20.0))


def get_loudness_multiplier(val: float) -> float:
    return float(max(MIN_LOUDNESS_MULT, min(MAX_LOUDNESS_MULT, float(val))))


def get_boost_multiplier(val: float) -> float:
    return float(max(MIN_BOOST_MULT, min(MAX_BOOST_MULT, float(val))))


def get_punch_multiplier(level: int) -> float:
    return {1: 2.50, 2: 4.20, 3: 6.00, 4: 8.00, 5: 10.00}[max(MIN_PUNCH_LEVEL, min(MAX_PUNCH_LEVEL, int(level)))]


def get_mota_multiplier(level: int) -> float:
    return {1: 2.00, 2: 3.50, 3: 5.00, 4: 6.50, 5: 8.00}[max(MIN_MOTA_LEVEL, min(MAX_MOTA_LEVEL, int(level)))]


def get_clarity_multiplier(level: int) -> float:
    return {1: 1.65, 2: 2.25, 3: 2.95, 4: 3.80, 5: 4.80}[max(MIN_CLARITY_LEVEL, min(MAX_CLARITY_LEVEL, int(level)))]


def get_presence_multiplier(level: int) -> float:
    return {1: 1.35, 2: 1.85, 3: 2.45, 4: 3.20, 5: 4.10}[max(MIN_PRESENCE_LEVEL, min(MAX_PRESENCE_LEVEL, int(level)))]


def get_bass_multiplier(level: int) -> float:
    return {1: 1.40, 2: 2.10, 3: 2.90, 4: 3.85, 5: 5.00}[max(MIN_BASS_LEVEL, min(MAX_BASS_LEVEL, int(level)))]


def get_sat_drive(level: int) -> float:
    return {1: 1.15, 2: 1.35, 3: 1.60, 4: 1.90, 5: 2.25}[max(MIN_SAT_LEVEL, min(MAX_SAT_LEVEL, int(level)))]


def get_double_echo_config(level: int) -> dict:
    lvl = max(MIN_ECHO_LEVEL, min(MAX_ECHO_LEVEL, int(level)))
    if lvl == 1:
        return {"label": "Layer 1", "use_layer2": False, "fb1": 0.22, "mix1": 0.26, "fb2": 0.0, "mix2": 0.0}
    return {"label": "Layer 1 + Layer 2", "use_layer2": True, "fb1": 0.24, "mix1": 0.28, "fb2": 0.20, "mix2": 0.24}


def _apply_smooth_layer(
    dry: np.ndarray, buf: np.ndarray, buf_len: int, pos: int,
    smooth_prev: np.ndarray, feedback: float, mix: float, alpha_echo: float,
) -> tuple[np.ndarray, int]:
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


# ==========================================
# MIC4 AUDIO PROCESSOR (RAW UNLIMITED — NO LIMITER, NO COMPRESSOR)
# ==========================================

def process_mic4_audio(audio: np.ndarray, rms: float) -> bytes:
    global mic4_echo_buffer, mic4_echo_smooth_prev, mic4_echo_pos

    num_samples = len(audio)
    if num_samples == 0:
        return audio.astype(np.int16).tobytes()

    ng_level = float(MIC4_PRESET["noisegate_level"])
    if ng_level > 0.0 and rms < (ng_level * 220.0):
        return np.zeros((num_samples, CHANNELS), dtype=np.int16).tobytes()

    x = audio * max(0.0, float(MIC4_PRESET["boost_level"])) * max(0.0, float(MIC4_PRESET["loud_level"]))

    echo_level = float(MIC4_PRESET["echo_level"])
    if echo_level > 0.0:
        alpha_m4_echo = 1.0 - np.exp(-2.0 * np.pi * SMOOTH_ECHO_CUTOFF / SAMPLE_RATE)
        x, mic4_echo_pos = _apply_smooth_layer(
            x, mic4_echo_buffer, MIC4_ECHO_SAMPLES, mic4_echo_pos, mic4_echo_smooth_prev,
            min(0.85, echo_level * 0.20), echo_level * 0.28, alpha_m4_echo,
        )

    return np.clip(x, -32768.0, 32767.0).astype(np.int16).tobytes()


# ==========================================
# MIC2 AUDIO PROCESSOR
# ==========================================

def process_mic2_audio(audio: np.ndarray) -> bytes:
    global mic2_sub_low_prev, mic2_bhari_low_prev, mic2_mota_low_prev, mic2_punch_low_prev, mic2_1k_low_prev, mic2_mid_low_prev
    global mic2_shrill_low_prev, mic2_treble_low_prev, mic2_8k_low_prev, mic2_nr_low_prev, mic2_pitch_phase
    global mic2_echo_buffer, mic2_echo_smooth_prev, mic2_echo_pos, mic2_env_state

    num_samples = len(audio)
    if num_samples == 0:
        return audio.astype(np.int16).tobytes()

    nr_ratio = MIC2_PRESET["noise_reduction"] / 100.0
    alpha_nr = 1.0 - np.exp(-2.0 * np.pi * 650.0 / SAMPLE_RATE)
    nr_low = np.empty_like(audio)
    for ch in range(CHANNELS):
        p = mic2_nr_low_prev[ch]
        for i in range(num_samples):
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
        psub = mic2_sub_low_prev[ch]
        pbh, pmo, ppu, p1k = mic2_bhari_low_prev[ch], mic2_mota_low_prev[ch], mic2_punch_low_prev[ch], mic2_1k_low_prev[ch]
        pmi, psh, ptr, p8k = mic2_mid_low_prev[ch], mic2_shrill_low_prev[ch], mic2_treble_low_prev[ch], mic2_8k_low_prev[ch]
        for i in range(num_samples):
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
            sub_low[i, ch] = psub
            bhari_low[i, ch], mota_low[i, ch], punch_low[i, ch], k1_low[i, ch] = pbh, pmo, ppu, p1k
            mid_low[i, ch], shrill_low[i, ch], treble_low[i, ch], k8_low[i, ch] = pmi, psh, ptr, p8k
        mic2_sub_low_prev[ch] = psub
        mic2_bhari_low_prev[ch], mic2_mota_low_prev[ch], mic2_punch_low_prev[ch], mic2_1k_low_prev[ch] = pbh, pmo, ppu, p1k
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
        t_arr = np.arange(num_samples, dtype=np.float32) / float(SAMPLE_RATE)
        freq_shift = float(2.0 ** (pitch_semi / 12.0)) * 140.0
        phases = mic2_pitch_phase + (2.0 * np.pi * freq_shift * t_arr)
        x = (0.72 * x) + (0.28 * x * np.sin(phases)[:, None])
        mic2_pitch_phase = float((phases[-1] + (2.0 * np.pi * freq_shift / SAMPLE_RATE)) % (2.0 * np.pi))

    dist_ratio = MIC2_PRESET["distortion"] / 100.0
    sat_drive = max(0.25, MIC2_PRESET["saturation_drive"])
    gain_drive_mult = max(0.1, float(MIC2_PRESET["gain_drive"]))
    pre_drive = (
        (1.0 + (MIC2_PRESET["gain_db"] * 0.045) + (MIC2_PRESET["loudness_trim"] * 0.08))
        * gain_drive_mult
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
        peak_abs = float(np.max(np.abs(x))) if num_samples > 0 else 0.0
        threshold = 18000.0
        if peak_abs > threshold:
            mic2_env_state = (threshold + (peak_abs - threshold) * 0.25) / max(1.0, peak_abs)
        else:
            mic2_env_state = mic2_env_state * 0.85 + 0.15
        x = x * mic2_env_state

    return np.clip(x, -32768.0, 32767.0).astype(np.int16).tobytes()


# ==========================================
# MIC3 & DEFAULT AUDIO PROCESSORS
# ==========================================

def process_mic3_audio(audio: np.ndarray) -> bytes:
    global mic3_b100_prev, mic3_b200_prev, mic3_b500_prev, mic3_b1k_prev, mic3_b2k_prev, mic3_b4k_prev, mic3_b8k_prev
    global mic3_gate_prev, mic3_env_gain
    global DJ10_DECK_BUFFERS, DJ10_DECK_PREV, DJ10_DECK_POS, mic3_dj_phase

    num_samples = len(audio)
    if num_samples == 0:
        return audio.astype(np.int16).tobytes()

    x = audio * float(10.0 ** (MIC3_PRESET["base_mic_gain_db"] / 20.0))

    a100 = 1.0 - np.exp(-2.0 * np.pi * 100.0 / SAMPLE_RATE)
    a200 = 1.0 - np.exp(-2.0 * np.pi * 200.0 / SAMPLE_RATE)
    a500 = 1.0 - np.exp(-2.0 * np.pi * 500.0 / SAMPLE_RATE)
    a1k = 1.0 - np.exp(-2.0 * np.pi * 1000.0 / SAMPLE_RATE)
    a2k = 1.0 - np.exp(-2.0 * np.pi * 2000.0 / SAMPLE_RATE)
    a4k = 1.0 - np.exp(-2.0 * np.pi * 4000.0 / SAMPLE_RATE)
    a8k = 1.0 - np.exp(-2.0 * np.pi * 8000.0 / SAMPLE_RATE)

    l100, l200, l500, l1k, l2k, l4k, l8k = (np.empty_like(x) for _ in range(7))
    for ch in range(CHANNELS):
        p100, p200, p500, p1k = mic3_b100_prev[ch], mic3_b200_prev[ch], mic3_b500_prev[ch], mic3_b1k_prev[ch]
        p2k, p4k, p8k = mic3_b2k_prev[ch], mic3_b4k_prev[ch], mic3_b8k_prev[ch]
        for i in range(num_samples):
            s = x[i, ch]
            p100 += a100 * (s - p100)
            p200 += a200 * (s - p200)
            p500 += a500 * (s - p500)
            p1k += a1k * (s - p1k)
            p2k += a2k * (s - p2k)
            p4k += a4k * (s - p4k)
            p8k += a8k * (s - p8k)
            l100[i, ch], l200[i, ch], l500[i, ch], l1k[i, ch] = p100, p200, p500, p1k
            l2k[i, ch], l4k[i, ch], l8k[i, ch] = p2k, p4k, p8k
        mic3_b100_prev[ch], mic3_b200_prev[ch], mic3_b500_prev[ch], mic3_b1k_prev[ch] = p100, p200, p500, p1k
        mic3_b2k_prev[ch], mic3_b4k_prev[ch], mic3_b8k_prev[ch] = p2k, p4k, p8k

    eq = MIC3_PRESET["eq_db"]
    def db_delta(db_v: float) -> float:
        return float(10.0 ** (db_v / 20.0)) - 1.0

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

    t_idx = np.arange(num_samples, dtype=np.float32)
    alpha_dj = 1.0 - np.exp(-2.0 * np.pi * 3800.0 / SAMPLE_RATE)
    stack_mix = dj1.copy()
    for idx in range(len(DJ10_DECK_BUFFERS)):
        deck_weight = MIC3_PRESET["dj10_deck_mix"] * (0.95 ** idx)
        tap_out, new_pos = _apply_smooth_layer(
            dj1, DJ10_DECK_BUFFERS[idx], len(DJ10_DECK_BUFFERS[idx]), DJ10_DECK_POS[idx], DJ10_DECK_PREV[idx],
            MIC3_PRESET["dj10_echo_fb"], MIC3_PRESET["dj10_echo_mix"] * deck_weight, alpha_dj,
        )
        DJ10_DECK_POS[idx] = new_pos
        pan = 0.34 * np.sin(mic3_dj_phase + idx * 0.72 + (2.0 * np.pi * (1.2 + 0.16 * idx) * t_idx / float(SAMPLE_RATE)))
        panned = tap_out.copy()
        if CHANNELS >= 2:
            panned[:, 0] = tap_out[:, 0] * (1.0 + pan) + tap_out[:, 1] * 0.32
            panned[:, 1] = tap_out[:, 1] * (1.0 - pan) + tap_out[:, 0] * 0.32
        stack_mix = stack_mix + (panned * deck_weight)

    mic3_dj_phase = float((mic3_dj_phase + (2.0 * np.pi * 1.45 * num_samples / float(SAMPLE_RATE))) % (2.0 * np.pi))
    x = stack_mix * float(max(MIN_MIC3_LOUD_MULT, min(MAX_MIC3_LOUD_MULT, state["mic3_loud"]))) * float(max(MIN_MIC3_UNLIMITED_MULT, state["mic3_boost"]))

    ratio = max(1.0, MIC3_PRESET["compressor_ratio"])
    attack_coeff = 1.0 - np.exp(-1.0 / max(1.0, (MIC3_PRESET["attack_ms"] / 1000.0) * SAMPLE_RATE))
    release_coeff = 1.0 - np.exp(-1.0 / max(1.0, (MIC3_PRESET["release_ms"] / 1000.0) * SAMPLE_RATE))
    peak_val = float(np.max(np.abs(x))) if num_samples > 0 else 0.0
    desired_gain = (12500.0 + ((peak_val - 12500.0) / ratio)) / max(1.0, peak_val) if peak_val > 12500.0 else 1.0
    block_alpha = min(1.0, (attack_coeff if desired_gain < mic3_env_gain else release_coeff) * max(1.0, num_samples * 0.25))
    mic3_env_gain += block_alpha * (desired_gain - mic3_env_gain)
    x = x * mic3_env_gain

    if MIC3_PRESET["limiter"]:
        x = np.tanh(x / 32000.0) * 32750.0
    return np.clip(x, -32768.0, 32767.0).astype(np.int16).tobytes()


def process_audio(raw_audio: bytes) -> bytes:
    global hpf_low_previous, mota_low_previous, punch_low_previous, clarity_low_previous
    global presence_low_previous, bass_deep_low_previous
    global shrill_low_previous, ultra_sharp_low_previous
    global echo1_buffer, echo2_buffer, echo1_smooth_prev, echo2_smooth_prev, echo1_position, echo2_position
    global _robot_phase

    samples = np.frombuffer(raw_audio, dtype=np.int16)
    usable = len(samples) - (len(samples) % CHANNELS)
    if usable == 0:
        return raw_audio

    audio = samples[:usable].astype(np.float32).reshape(-1, CHANNELS)
    num_samples = len(audio)
    t = np.arange(num_samples, dtype=np.float32) / float(SAMPLE_RATE)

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
        return process_mic2_audio(audio)

    gate_floor = float(max(MIN_GATE_RMS, min(MAX_GATE_RMS, state["gate_rms"])))
    if state["noise_gate"]:
        if rms < gate_floor:
            return np.zeros((num_samples, CHANNELS), dtype=np.int16).tobytes()
        if rms < gate_floor * 1.45:
            gate_ratio = (rms - gate_floor) / max(1.0, gate_floor * 0.45)
            audio = audio * (0.25 + 0.75 * max(0.0, min(1.0, gate_ratio)))

    if 150.0 < rms < LOW_VOICE_FLOOR:
        audio = audio * min(LOW_VOICE_LIFT, LOW_VOICE_FLOOR / rms)

    alpha_hpf = 1.0 - np.exp(-2.0 * np.pi * HPF_CUTOFF / SAMPLE_RATE)
    alpha_mota = 1.0 - np.exp(-2.0 * np.pi * MOTA_CUTOFF / SAMPLE_RATE)
    alpha_punch = 1.0 - np.exp(-2.0 * np.pi * PUNCH_CUTOFF / SAMPLE_RATE)
    alpha_clarity = 1.0 - np.exp(-2.0 * np.pi * CLARITY_CUTOFF / SAMPLE_RATE)
    alpha_presence = 1.0 - np.exp(-2.0 * np.pi * PRESENCE_CUTOFF / SAMPLE_RATE)
    alpha_bass_deep = 1.0 - np.exp(-2.0 * np.pi * BASS_DEEP_CUTOFF / SAMPLE_RATE)

    hpf_low, mota_low, punch_low, clarity_low, presence_low, bass_deep_low = (np.empty_like(audio) for _ in range(6))
    for ch in range(CHANNELS):
        p_hpf, p_mota, p_punch = hpf_low_previous[ch], mota_low_previous[ch], punch_low_previous[ch]
        p_clarity, p_presence, p_bass_deep = clarity_low_previous[ch], presence_low_previous[ch], bass_deep_low_previous[ch]
        for i in range(num_samples):
            x = audio[i, ch]
            p_hpf += alpha_hpf * (x - p_hpf)
            clean_x = x - p_hpf
            p_mota += alpha_mota * (clean_x - p_mota)
            p_punch += alpha_punch * (clean_x - p_punch)
            p_clarity += alpha_clarity * (clean_x - p_clarity)
            p_presence += alpha_presence * (clean_x - p_presence)
            p_bass_deep += alpha_bass_deep * (clean_x - p_bass_deep)
            hpf_low[i, ch], mota_low[i, ch], punch_low[i, ch] = p_hpf, p_mota, p_punch
            clarity_low[i, ch], presence_low[i, ch], bass_deep_low[i, ch] = p_clarity, p_presence, p_bass_deep
        hpf_low_previous[ch], mota_low_previous[ch], punch_low_previous[ch] = p_hpf, p_mota, p_punch
        clarity_low_previous[ch], presence_low_previous[ch], bass_deep_low_previous[ch] = p_clarity, p_presence, p_bass_deep

    base_clean = audio - hpf_low
    mota_gain = (get_mota_multiplier(state["mota_level"]) if state["mota"] else 1.0) * DEFAULT_MOTA_BOOST_MULT
    punch_gain = (get_punch_multiplier(state["punch_level"]) if state["punch"] else 1.0) * DEFAULT_PUNCH_BOOST_MULT
    clarity_gain = (get_clarity_multiplier(state["clarity_level"]) if state["clarity"] else 1.0) * DEFAULT_SHARP_BULAND_MULT
    presence_gain = get_presence_multiplier(state["presence_level"]) if state["presence"] else 1.0
    bass_gain = get_bass_multiplier(state["bass_level"]) if state["bass"] else 1.0

    audio = (
        base_clean
        + (bass_deep_low * (bass_gain - 1.0) * DEFAULT_MOTA_BOOST_MULT)
        + (mota_low * (mota_gain - 1.0))
        + (punch_low * (punch_gain - 1.0))
        + ((base_clean - clarity_low) * (clarity_gain - 1.0))
        + ((base_clean - presence_low) * (presence_gain - 1.0))
    )

    if state["shrill"]:
        alpha1 = 1.0 - np.exp(-2.0 * np.pi * SHRILL_CUTOFF / SAMPLE_RATE)
        alpha2 = 1.0 - np.exp(-2.0 * np.pi * ULTRA_SHARP_CUTOFF / SAMPLE_RATE)
        low1, low2 = np.empty_like(audio), np.empty_like(audio)
        for ch in range(CHANNELS):
            prev1, prev2 = shrill_low_previous[ch], ultra_sharp_low_previous[ch]
            for i in range(num_samples):
                x = audio[i, ch]
                prev1 += alpha1 * (x - prev1)
                prev2 += alpha2 * (x - prev2)
                low1[i, ch], low2[i, ch] = prev1, prev2
            shrill_low_previous[ch], ultra_sharp_low_previous[ch] = prev1, prev2
        audio = (low1 * 0.75) + ((audio - low1) * SHRILL_AMOUNT) + ((audio - low2) * ULTRA_SHARP_AMOUNT)

    if state["robot"]:
        r_phases = _robot_phase + (2.0 * np.pi * ROBOT_FREQ_HZ * t)
        audio = ((1.0 - ROBOT_MIX) * audio) + (ROBOT_MIX * audio * np.sin(r_phases)[:, None])
        _robot_phase = float((r_phases[-1] + (2.0 * np.pi * ROBOT_FREQ_HZ / SAMPLE_RATE)) % (2.0 * np.pi))

    audio = (
        audio
        * (state["volume"] / 100.0)
        * get_loudness_multiplier(state["loudness"])
        * get_boost_multiplier(state["boost"])
        * get_db_multiplier(state["loud_db"])
        * DEFAULT_SHARP_BULAND_MULT
    )

    if state["echo"]:
        cfg = get_double_echo_config(state["echo_level"])
        alpha_echo = 1.0 - np.exp(-2.0 * np.pi * SMOOTH_ECHO_CUTOFF / SAMPLE_RATE)
        audio, echo1_position = _apply_smooth_layer(audio, echo1_buffer, ECHO1_SAMPLES, echo1_position, echo1_smooth_prev, cfg["fb1"], cfg["mix1"], alpha_echo)
        if cfg["use_layer2"]:
            audio, echo2_position = _apply_smooth_layer(audio, echo2_buffer, ECHO2_SAMPLES, echo2_position, echo2_smooth_prev, cfg["fb2"], cfg["mix2"], alpha_echo)

    if state["softsaturation"]:
        drive = get_sat_drive(state["sat_level"])
        audio = (np.tanh((audio / 32767.0) * drive) / np.tanh(drive)) * 32767.0

    return np.clip(audio, -32768.0, 32767.0).astype(np.int16).tobytes()


# ==========================================
# USERBOT VC & COMMAND HANDLERS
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

    # MIC2 NEW COMMANDS
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2gaindrive(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2gaindrive_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["gain_drive"] = float(v)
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
        await event.reply(f"Mic2 Bass: `{MIC2_PRESET['bass_eq_db']:+.1f} dB`")

    # MIC4 (RAW UNLIMITED)
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4(?:\s+(on|off))?$"))
    async def mic4_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["mic4"] = v == "on"
            if state["mic4"]:
                state["mic2"] = False
                state["mic3"] = False
        await event.reply(f"Mic4: `{'ON' if state['mic4'] else 'OFF'}`")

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

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic4noisegate(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic4noisegate_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC4_PRESET["noisegate_level"] = float(v)
        await event.reply(f"Mic4 NoiseGate: `{MIC4_PRESET['noisegate_level']}`")

    # MIC2 & MIC3 toggles
    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2(?:\s+(on|off))?$"))
    async def mic2_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["mic2"] = v == "on"
            if state["mic2"]:
                state["mic3"] = False
                state["mic4"] = False
        await event.reply(f"Mic2: `{'ON' if state['mic2'] else 'OFF'}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3(?:\s+(on|off))?$"))
    async def mic3_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["mic3"] = v == "on"
            if state["mic3"]:
                state["mic2"] = False
                state["mic4"] = False
        await event.reply(f"Mic3: `{'ON' if state['mic3'] else 'OFF'}`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3loud(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic3loud_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["mic3_loud"] = float(v)
        await event.reply(f"Mic3 Loud: `{state['mic3_loud']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic3boost(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic3boost_handler(event):
        v = event.pattern_match.group(1)
        if v:
            state["mic3_boost"] = float(v)
        await event.reply(f"Mic3 Boost: `{state['mic3_boost']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2loud(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2loud_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["loudness_mult"] = float(v)
        await event.reply(f"Mic2 Loud: `{MIC2_PRESET['loudness_mult']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2punch(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2punch_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["punch_mult"] = float(v)
        await event.reply(f"Mic2 Punch: `{MIC2_PRESET['punch_mult']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2boost(?:\s+(\d+(?:\.\d+)?))?$"))
    async def mic2boost_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["boost_mult"] = float(v)
        await event.reply(f"Mic2 Boost: `{MIC2_PRESET['boost_mult']:.2f}x`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2_1khz(?:\s+(-?\d+(?:\.\d+)?))?$"))
    async def mic2_1khz_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["mid_1khz_eq_db"] = max(MIN_MIC2_1KHZ_DB, min(MAX_MIC2_1KHZ_DB, float(v)))
        await event.reply(f"Mic2 1kHz: `{MIC2_PRESET['mid_1khz_eq_db']:+.2f} dB`")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.mic2_8khz(?:\s+(-?\d+(?:\.\d+)?))?$"))
    async def mic2_8khz_handler(event):
        v = event.pattern_match.group(1)
        if v:
            MIC2_PRESET["treble_8khz_eq_db"] = max(MIN_MIC2_8KHZ_DB, min(MAX_MIC2_8KHZ_DB, float(v)))
        await event.reply(f"Mic2 8kHz: `{MIC2_PRESET['treble_8khz_eq_db']:+.2f} dB`")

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
        if arg == "off":
            async with audio_lock:
                await maybe_await(u_calls.play(target, build_target_stream(with_ss=False)))
            state["ss_active"] = False
            await event.reply("Screen Share OFF")
            return
        video_path = await ensure_ss_video()
        async with audio_lock:
            await maybe_await(u_calls.play(target, build_target_stream(with_ss=True, video_path=video_path)))
        state["ss_active"] = True
        await event.reply("Screen Share ON")

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.status$"))
    async def user_status_handler(event):
        await event.reply(
            f"Voice Chat: `{'LIVE' if state['active'] else 'STANDBY'}` • Participants: `{len(telemetry['participants'])}`"
        )

    @u_client.on(events.NewMessage(outgoing=True, pattern=r"^\.forward\s+(-?\d+)\s+(-?\d+)$"))
    async def forward_handler(event):
        global gc_members_cache, gc_members_last_sync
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
            gc_members_cache = {}
            gc_members_last_sync = 0.0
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
        global gc_members_cache, gc_members_last_sync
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
        gc_members_cache = {}
        gc_members_last_sync = 0.0
        telemetry["participants"] = []
        reset_audio_effects()
        await event.reply("Disconnected.")


# ==========================================
# START / STOP USERBOT FROM SESSION
# ==========================================

async def start_userbot_from_session(session_str: str) -> tuple[bool, str]:
    global user_client, calls
    session_str = (session_str or "").strip()
    if not session_str:
        return False, "Empty session."

    async with user_lock:
        state["active"] = False
        state["ss_active"] = False
        state["mic2"] = False
        state["mic3"] = False
        state["mic4"] = False
        state["source"] = None
        state["target"] = None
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


# ==========================================
# LOGIN BOT HANDLERS
# ==========================================

@bot.on(events.NewMessage(pattern=r"^/start$"))
async def bot_start_handler(event):
    await event.reply("Rural Voice Chat Bot ready.")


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
    asyncio.create_task(sync_participants_loop())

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
