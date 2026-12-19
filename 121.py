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
import socket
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


def pick_random_free_port(host: str = "0.0.0.0") -> int:
    """Pick an unused random port at runtime unless PORT / WEB_PORT is explicitly set."""
    for env_key in ("PORT", "WEB_PORT"):
        raw = os.getenv(env_key, "").strip()
        if raw:
            try:
                val = int(raw)
                if 1024 <= val <= 65535:
                    return val
            except ValueError:
                pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((host, 0))
        return int(s.getsockname()[1])


WEB_PORT = pick_random_free_port(WEB_HOST)

VOICE_ACTIVE_THRESHOLD_RMS = float(os.getenv("VOICE_ACTIVE_THRESHOLD_RMS", "220.0"))
VOICE_HOLD_SECONDS = float(os.getenv("VOICE_HOLD_SECONDS", "0.35"))

# 16:9 Full-screen Screenshare config (Black + Orange aesthetic)
SS_IMAGE_URL = os.getenv("SS_IMAGE_URL", "https://i.ibb.co/B2V080kw/blob.jpg").strip()
SS_IMAGE_PATH = os.getenv("SS_IMAGE_PATH", "rural_ss_source.jpg")
SS_VIDEO_PATH = os.getenv("SS_VIDEO_PATH", "rural_ss_16x9_full_10min.mp4")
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

MIN_MIC2_1KHZ_DB = -24.0
MAX_MIC2_1KHZ_DB = 36.0
MIN_MIC2
