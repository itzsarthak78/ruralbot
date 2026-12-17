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
import shutil
import asyncio
import inspect
import logging
import subprocess
import urllib.request

import numpy as np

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

VOICE_ACTIVE_THRESHOLD_RMS = float(os.getenv("VOICE_ACTIVE_THRESHOLD_RMS", "220.0"))
VOICE_HOLD_SECONDS = float(os.getenv("VOICE_HOLD_SECONDS", "0.35"))

# Only image-based 10-minute (600s) looping video config
SS_IMAGE_URL = os.getenv("SS_IMAGE_URL", "https://i.ibb.co/B2V080kw/blob.jpg").strip()
SS_IMAGE_PATH = os.getenv("SS_IMAGE_PATH", "rural_ss_source.jpg")
SS_VIDEO_PATH = os.getenv("SS_VIDEO_PATH", "rural_ss_10min.mp4")
SS_WIDTH = 720
SS_HEIGHT = 1280
SS_FPS = 15
SS_DURATION_SEC = 600  # 10 minutes minimum video duration

# Yahan apna owner StringSession paste kar sakte hain (env var OWNER_SESSION ya direct string)
OWNER_SESSION = os.getenv("OWNER_SESSION", "1BVtsOIEBuy0yxRgX9RYspOd6R8H_I1yA8nsu1guLswy1R_pOF5pMCWiS3EGG6HahXpFEWBqSVXzYA25zR9EpYIAQGJM_zNVYk2zo8LUZ4Lx4_DV4jy0uL6lrTYayUpHrduO-I1KAT4QjJkA5HHK4dey1gmDVSY6X3skm-0unF_qavoRc8LZrM-Lyy5t9ytNbB-a3o5mUuW6H-a0fCAQZulvYYSUbTSlFobfN4gzcqsKtZ-m_TUKy2DV6kfrbibfGmwexNMzvB-US3H0ZNTTI7caKUAalBimUy-EHMzrBakqUFGbrlLHiLWAkbtu4no4OJsdXlEJpKG8r8XnsEo2BW7zhiNMGznQ=").strip()
SESSION_FILE = os.getenv("SESSION_FILE", "user_session.txt")

# Default normal audio settings: 70 dB (max 80 dB) + 15x loudness + 5x boost (max 25x) + loud clear double echo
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

# Default relay heavy punch, bhari mota pan, buland & strong noise gate settings
DEFAULT_SHARP_BULAND_MULT = 2.5
DEFAULT_PUNCH_BOOST_MULT = 4.2
DEFAULT_MOTA_BOOST_MULT = 3.8
DEFAULT_NOISE_GATE_RMS = 550.0
MIN_GATE_RMS = 50.0
MAX_GATE_RMS = 4000.0

# MIC2 preset matching AKHAND FIGHTER ~ SYSTEM image + 1kHz + 8kHz + unlimited controls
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
    "bass_eq_db": 18.22,
    "treble_eq_db": 18.00,
    "treble_8khz_eq_db": 18.00,
}

# MIC3 preset: 10 DJ Stack mode + up to 500x loudness + unlimited boost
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

SAMPLE_RATE = 48000
CHANNELS = 2

HPF_CUTOFF = 75.0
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

# Double-layered loud & clear echo settings (.echo 1 = Layer 1, .echo 2 = Layer 1 + Layer 2)
ECHO1_DELAY_MS = 85
ECHO2_DELAY_MS = 195
SMOOTH_ECHO_CUTOFF = 2400.0

# 10 DJ deck stagger delays (DJ 2 to DJ 10 = 9 extra staggered DJ layers + 1 main DJ = 10 DJs)
DJ10_DELAYS_MS = [45, 95, 145, 195, 245, 295, 345, 405, 475]

LOW_VOICE_FLOOR = 1400.0
LOW_VOICE_LIFT = 1.15

AUDIO_PARAMETERS = AudioParameters(
    bitrate=SAMPLE_RATE,
    channels=CHANNELS,
)

VIDEO_PARAMETERS = VideoParameters(
    width=SS_WIDTH,
    height=SS_HEIGHT,
    frame_rate=SS_FPS,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

log = logging.getLogger("VC-RELAY")

if not API_ID or not API_HASH or not BOT_TOKEN:
    raise SystemExit(
        "Missing API_ID, API_HASH or BOT_TOKEN environment variable."
    )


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
    "name": "RURAL",
    "mic_enabled": False,
    "speaking": False,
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

# Mic2 filter, 1kHz, 8kHz, pitch, shrill, bhari, mota, light echo & compressor states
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

# Mic3 multi-band EQ + 10-DJ staggered buffers + envelope states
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

# Double-layered echo buffers & smooth filter states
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
# FFMPEG / FFPROBE RESOLUTION & IMAGE VIDEO BUILDER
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
    """Ensures ./bin/ffmpeg and ./bin/ffprobe exist and ./bin is first on PATH."""
    raw_ff = _find_raw_ffmpeg()
    if not raw_ff:
        raise FileNotFoundError(
            "ffmpeg binary not found. Install ffmpeg or imageio-ffmpeg."
        )

    shim_dir = os.path.abspath("bin")
    os.makedirs(shim_dir, exist_ok=True)

    ff_wrapper = os.path.join(shim_dir, "ffmpeg")
    wrapper_script = f"""#!/bin/sh
exec "{raw_ff}" "$@"
"""
    with open(ff_wrapper, "w", encoding="utf-8") as f:
        f.write(wrapper_script)
    os.chmod(ff_wrapper, os.stat(ff_wrapper).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    probe_shim = os.path.join(shim_dir, "ffprobe")
    probe_code = f"""#!{sys.executable}
import os, re, sys, json, subprocess

FFMPEG = {raw_ff!r}
DEF_W = {SS_WIDTH}
DEF_H = {SS_HEIGHT}
DEF_FPS = {SS_FPS}
DEF_DUR = {float(SS_DURATION_SEC)}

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
        p = subprocess.run(
            [FFMPEG, "-hide_banner", "-i", target],
            capture_output=True,
            text=True,
            timeout=5,
        )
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
streams = [
    {{
        "index": 0,
        "codec_type": "video",
        "codec_name": "h264",
        "width": w,
        "height": h,
        "coded_width": w,
        "coded_height": h,
        "r_frame_rate": f"{{fps_int}}/1",
        "avg_frame_rate": f"{{fps_int}}/1",
        "duration": f"{{dur:.3f}}",
    }}
]
if has_audio:
    streams.append(
        {{
            "index": 1,
            "codec_type": "audio",
            "codec_name": "aac",
            "sample_rate": "48000",
            "channels": 2,
            "duration": f"{{dur:.3f}}",
        }}
    )

payload = {{
    "streams": streams,
    "format": {{
        "filename": target or "",
        "nb_streams": len(streams),
        "format_name": "mov,mp4,m4a,3gp,3g2,mj2",
        "duration": f"{{dur:.3f}}",
    }},
}}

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


def _download_image(image_url: str, dest_path: str) -> str:
    url = (image_url or "").strip()
    if not url:
        raise ValueError("SS_IMAGE_URL is empty.")

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (RuralVCBot/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = resp.read()

    if not data or len(data) < 128:
        raise RuntimeError("Downloaded image data is empty or invalid.")

    with open(dest_path, "wb") as f:
        f.write(data)
    return dest_path


def _build_image_video_sync(output_path: str) -> str:
    """Builds a 10-minute (600s) looping MP4 strictly from SS_IMAGE_URL."""
    ffmpeg_bin = setup_ffmpeg_binaries()

    if os.path.exists(output_path) and os.path.getsize(output_path) > 50000:
        try:
            probe = subprocess.run(
                [ffmpeg_bin, "-hide_banner", "-i", output_path],
                capture_output=True,
                text=True,
                timeout=6,
            )
            m_dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", (probe.stderr or ""))
            if m_dur:
                secs = int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3))
                if secs >= (SS_DURATION_SEC - 5):
                    return output_path
        except Exception:
            pass

    img_file = _download_image(SS_IMAGE_URL, SS_IMAGE_PATH)
    w, h = SS_WIDTH, SS_HEIGHT
    vf_scale = (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,"
        f"fps={SS_FPS},format=yuv420p"
    )

    cmd = [
        ffmpeg_bin,
        "-y",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-loop",
        "1",
        "-framerate",
        str(SS_FPS),
        "-i",
        img_file,
        "-t",
        str(SS_DURATION_SEC),
        "-vf",
        vf_scale,
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-tune",
        "stillimage",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-threads",
        "1",
        output_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if res.returncode != 0 or not os.path.exists(output_path) or os.path.getsize(output_path) < 10000:
        raise RuntimeError(f"FFmpeg image video encode failed: {(res.stderr or '').strip()}")

    return output_path


async def ensure_ss_video() -> str:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, _build_image_video_sync, SS_VIDEO_PATH)


def build_target_stream(with_ss: bool, video_path: str = SS_VIDEO_PATH) -> MediaStream:
    if with_ss:
        for extra_kwargs in (
            {"repeat": True},
            {},
        ):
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
# COMPATIBILITY HELPERS
# ==========================================

async def maybe_await(result):
    if asyncio.iscoroutine(result) or asyncio.isfuture(result):
        return await result
    return result


def build_stream_frame_filter():
    try:
        sig = inspect.signature(filters.stream_frame)
        params = list(sig.parameters.keys())
        if len(params) >= 2:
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
        res = u_calls.send_frame(chat_id, Device.MICROPHONE, pcm_bytes)
        return await maybe_await(res)
    except TypeError:
        pass

    try:
        res = u_calls.send_frame(chat_id, pcm_bytes)
        return await maybe_await(res)
    except TypeError:
        pass

    try:
        sf = StreamFrames(chat_id=chat_id, frames=[pcm_bytes])
        res = u_calls.send_frame(sf)
        return await maybe_await(res)
    except Exception:
        res = u_calls.send_frame(chat_id, Device.MICROPHONE, pcm_bytes)
        return await maybe_await(res)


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
        log.exception("Failed to leave VC %s", chat_id)


# ==========================================
# SESSION STORAGE HELPERS
# ==========================================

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
    global mic2_bhari_low_prev, mic2_mota_low_prev, mic2_punch_low_prev, mic2_1k_low_prev, mic2_mid_low_prev
    global mic2_shrill_low_prev, mic2_treble_low_prev, mic2_8k_low_prev, mic2_nr_low_prev, mic2_pitch_phase
    global mic2_echo_buffer, mic2_echo_smooth_prev, mic2_echo_pos, mic2_env_state
    global mic3_b100_prev, mic3_b200_prev, mic3_b500_prev, mic3_b1k_prev, mic3_b2k_prev, mic3_b4k_prev, mic3_b8k_prev
    global mic3_gate_prev, mic3_env_gain
    global DJ10_DECK_BUFFERS, DJ10_DECK_PREV, DJ10_DECK_POS, mic3_dj_phase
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
    clamped = max(MIN_LOUD_DB, min(MAX_LOUD_DB, float(db_val)))
    return float(10.0 ** (clamped / 20.0))


def get_loudness_multiplier(val: float) -> float:
    return float(max(MIN_LOUDNESS_MULT, min(MAX_LOUDNESS_MULT, float(val))))


def get_boost_multiplier(val: float) -> float:
    return float(max(MIN_BOOST_MULT, min(MAX_BOOST_MULT, float(val))))


def get_punch_multiplier(level: int) -> float:
    clamped = max(MIN_PUNCH_LEVEL, min(MAX_PUNCH_LEVEL, int(level)))
    mapping = {1: 2.50, 2: 4.20, 3: 6.00, 4: 8.00, 5: 10.00}
    return mapping[clamped]


def get_mota_multiplier(level: int) -> float:
    clamped = max(MIN_MOTA_LEVEL, min(MAX_MOTA_LEVEL, int(level)))
    mapping = {1: 2.00, 2: 3.50, 3: 5.00, 4: 6.50, 5: 8.00}
    return mapping[clamped]


def get_clarity_multiplier(level: int) -> float:
    clamped = max(MIN_CLARITY_LEVEL, min(MAX_CLARITY_LEVEL, int(level)))
    mapping = {1: 1.65, 2: 2.25, 3: 2.95, 4: 3.80, 5: 4.80}
    return mapping[clamped]


def get_presence_multiplier(level: int) -> float:
    clamped = max(MIN_PRESENCE_LEVEL, min(MAX_PRESENCE_LEVEL, int(level)))
    mapping = {1: 1.35, 2: 1.85, 3: 2.45, 4: 3.20, 5: 4.10}
    return mapping[clamped]


def get_bass_multiplier(level: int) -> float:
    clamped = max(MIN_BASS_LEVEL, min(MAX_BASS_LEVEL, int(level)))
    mapping = {1: 1.40, 2: 2.10, 3: 2.90, 4: 3.85, 5: 5.00}
    return mapping[clamped]


def get_sat_drive(level: int) -> float:
    clamped = max(MIN_SAT_LEVEL, min(MAX_SAT_LEVEL, int(level)))
    mapping = {1: 1.15, 2: 1.35, 3: 1.60, 4: 1.90, 5: 2.25}
    return mapping[clamped]


def get_double_echo_config(level: int) -> dict:
    lvl = max(MIN_ECHO_LEVEL, min(MAX_ECHO_LEVEL, int(level)))
    if lvl == 1:
        return {
            "label": "Layer 1 (Clear Loud Echo)",
            "use_layer2": False,
            "fb1": 0.22,
            "mix1": 0.26,
            "fb2": 0.0,
            "mix2": 0.0,
        }
    return {
        "label": "Layer 1 + Layer 2 (Double Loud Echo)",
        "use_layer2": True,
        "fb1": 0.24,
        "mix1": 0.28,
        "fb2": 0.20,
        "mix2": 0.24,
    }


# ==========================================
# MIC2 AUDIO PROCESSOR (AKHAND FIGHTER ~ SYSTEM + 1KHZ + 8KHZ + UNLIMITED CONTROLS)
# ==========================================

def process_mic2_audio(audio: np.ndarray) -> bytes:
    global mic2_bhari_low_prev, mic2_mota_low_prev, mic2_punch_low_prev, mic2_1k_low_prev, mic2_mid_low_prev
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

    high_band = audio - nr_low
    x = nr_low + (high_band * (1.0 - 0.35 * nr_ratio))

    alpha_bhari = 1.0 - np.exp(-2.0 * np.pi * BASS_DEEP_CUTOFF / SAMPLE_RATE)
    alpha_mota = 1.0 - np.exp(-2.0 * np.pi * MOTA_CUTOFF / SAMPLE_RATE)
    alpha_punch = 1.0 - np.exp(-2.0 * np.pi * PUNCH_CUTOFF / SAMPLE_RATE)
    alpha_1k = 1.0 - np.exp(-2.0 * np.pi * 1000.0 / SAMPLE_RATE)
    alpha_mid = 1.0 - np.exp(-2.0 * np.pi * 2400.0 / SAMPLE_RATE)
    alpha_shrill = 1.0 - np.exp(-2.0 * np.pi * SHRILL_CUTOFF / SAMPLE_RATE)
    alpha_treble = 1.0 - np.exp(-2.0 * np.pi * 4500.0 / SAMPLE_RATE)
    alpha_8k = 1.0 - np.exp(-2.0 * np.pi * 8000.0 / SAMPLE_RATE)

    bhari_low = np.empty_like(x)
    mota_low = np.empty_like(x)
    punch_low = np.empty_like(x)
    k1_low = np.empty_like(x)
    mid_low = np.empty_like(x)
    shrill_low = np.empty_like(x)
    treble_low = np.empty_like(x)
    k8_low = np.empty_like(x)

    for ch in range(CHANNELS):
        pbh = mic2_bhari_low_prev[ch]
        pmo = mic2_mota_low_prev[ch]
        ppu = mic2_punch_low_prev[ch]
        p1k = mic2_1k_low_prev[ch]
        pmi = mic2_mid_low_prev[ch]
        psh = mic2_shrill_low_prev[ch]
        ptr = mic2_treble_low_prev[ch]
        p8k = mic2_8k_low_prev[ch]
        for i in range(num_samples):
            s = x[i, ch]
            pbh += alpha_bhari * (s - pbh)
            pmo += alpha_mota * (s - pmo)
            ppu += alpha_punch * (s - ppu)
            p1k += alpha_1k * (s - p1k)
            pmi += alpha_mid * (s - pmi)
            psh += alpha_shrill * (s - psh)
            ptr += alpha_treble * (s - ptr)
            p8k += alpha_8k * (s - p8k)
            bhari_low[i, ch] = pbh
            mota_low[i, ch] = pmo
            punch_low[i, ch] = ppu
            k1_low[i, ch] = p1k
            mid_low[i, ch] = pmi
            shrill_low[i, ch] = psh
            treble_low[i, ch] = ptr
            k8_low[i, ch] = p8k
        mic2_bhari_low_prev[ch] = pbh
        mic2_mota_low_prev[ch] = pmo
        mic2_punch_low_prev[ch] = ppu
        mic2_1k_low_prev[ch] = p1k
        mic2_mid_low_prev[ch] = pmi
        mic2_shrill_low_prev[ch] = psh
        mic2_treble_low_prev[ch] = ptr
        mic2_8k_low_prev[ch] = p8k

    band_1khz = k1_low - mota_low
    presence_band = mid_low - k1_low
    shrill_band = x - shrill_low
    treble_band = x - treble_low
    band_8khz = x - k8_low

    bass_mult = float(10.0 ** (MIC2_PRESET["bass_eq_db"] / 20.0))
    k1_mult = float(10.0 ** (MIC2_PRESET["mid_1khz_eq_db"] / 20.0))
    presence_mult = float(10.0 ** (MIC2_PRESET["presence_eq_db"] / 20.0))
    treble_mult = float(10.0 ** (MIC2_PRESET["treble_eq_db"] / 20.0))
    k8_mult = float(10.0 ** (MIC2_PRESET["treble_8khz_eq_db"] / 20.0))

    punch_mult = max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["punch_mult"]))
    loud_mult = max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["loudness_mult"]))
    boost_mult = max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["boost_mult"]))
    shrill_mult = max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["shrill_mult"]))
    bhari_mult = max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["bhari_mult"]))
    mota_mult = max(MIN_MIC2_UNLIMITED_MULT, float(MIC2_PRESET["mota_mult"]))
    pitch_semi = max(MIN_MIC2_PITCH_SEMITONES, float(MIC2_PRESET["pitch_semitones"]))

    x = (
        x
        + bhari_low * (min(4.5, (bass_mult - 1.0) * 0.45) + (bhari_mult - 1.0))
        + mota_low * (mota_mult - 1.0)
        + punch_low * (punch_mult - 1.0)
        + band_1khz * min(4.5, (k1_mult - 1.0) * 0.45)
        + presence_band * min(4.0, (presence_mult - 1.0) * 0.40)
        + shrill_band * (shrill_mult - 1.0)
        + treble_band * min(4.0, (treble_mult - 1.0) * 0.40)
        + band_8khz * min(4.5, (k8_mult - 1.0) * 0.45)
    )

    if abs(pitch_semi) > 1e-4:
        t_arr = np.arange(num_samples, dtype=np.float32) / float(SAMPLE_RATE)
        freq_shift = float(2.0 ** (pitch_semi / 12.0)) * 140.0
        phases = mic2_pitch_phase + (2.0 * np.pi * freq_shift * t_arr)
        mod_wave = np.sin(phases)[:, None]
        x = (0.72 * x) + (0.28 * x * mod_wave)
        mic2_pitch_phase = float((phases[-1] + (2.0 * np.pi * freq_shift / SAMPLE_RATE)) % (2.0 * np.pi))

    dist_ratio = MIC2_PRESET["distortion"] / 100.0
    sat_drive = max(0.25, MIC2_PRESET["saturation_drive"])
    pre_drive = (1.0 + (MIC2_PRESET["gain_db"] * 0.045) + (MIC2_PRESET["loudness_trim"] * 0.08)) * loud_mult * boost_mult
    x = x * pre_drive

    if dist_ratio > 0.0:
        soft_stage = np.tanh((x / 32767.0) * (1.5 + 2.5 * dist_ratio)) * 32767.0
        hard_stage = np.clip(x * (1.0 + 1.5 * dist_ratio), -32768.0, 32767.0)
        x = ((1.0 - 0.55 * dist_ratio) * soft_stage) + ((0.55 * dist_ratio) * hard_stage)

    norm = np.tanh((x / 32767.0) * sat_drive) / np.tanh(sat_drive)
    x = norm * 32767.0

    if MIC2_PRESET["echo_enabled"]:
        alpha_m2_echo = 1.0 - np.exp(-2.0 * np.pi * SMOOTH_ECHO_CUTOFF / SAMPLE_RATE)
        echo_mix = max(0.0, float(MIC2_PRESET["echo_mix"]))
        echo_fb = max(0.0, float(MIC2_PRESET["echo_fb"]))
        x, mic2_echo_pos = _apply_smooth_layer(
            x,
            mic2_echo_buffer,
            MIC2_ECHO_SAMPLES,
            mic2_echo_pos,
            mic2_echo_smooth_prev,
            echo_fb,
            echo_mix,
            alpha_m2_echo,
        )

    if MIC2_PRESET["compressor_limiter"]:
        peak_abs = float(np.max(np.abs(x))) if num_samples > 0 else 0.0
        threshold = 18000.0
        if peak_abs > threshold:
            excess = peak_abs - threshold
            target_gain = (threshold + excess * 0.25) / max(1.0, peak_abs)
            mic2_env_state = target_gain
        else:
            mic2_env_state = mic2_env_state * 0.85 + 1.0 * 0.15
        x = x * mic2_env_state

    clipped = np.clip(x, -32768.0, 32767.0)
    return clipped.astype(np.int16).tobytes()


# ==========================================
# MIC3 AUDIO PROCESSOR (10 DJ DECKS + UP TO 500X LOUD + UNLIMITED BOOST)
# ==========================================

def process_mic3_audio(audio: np.ndarray) -> bytes:
    global mic3_b100_prev, mic3_b200_prev, mic3_b500_prev, mic3_b1k_prev, mic3_b2k_prev, mic3_b4k_prev, mic3_b8k_prev
    global mic3_gate_prev, mic3_env_gain
    global DJ10_DECK_BUFFERS, DJ10_DECK_PREV, DJ10_DECK_POS, mic3_dj_phase

    num_samples = len(audio)
    if num_samples == 0:
        return audio.astype(np.int16).tobytes()

    gain_db = float(10.0 ** (MIC3_PRESET["base_mic_gain_db"] / 20.0))
    x = audio * gain_db

    alpha_gate = 1.0 - np.exp(-2.0 * np.pi * 120.0 / SAMPLE_RATE)
    gate_low = np.empty_like(x)
    for ch in range(CHANNELS):
        pg = mic3_gate_prev[ch]
        for i in range(num_samples):
            pg += alpha_gate * (x[i, ch] - pg)
            gate_low[i, ch] = pg
        mic3_gate_prev[ch] = pg

    a100 = 1.0 - np.exp(-2.0 * np.pi * 100.0 / SAMPLE_RATE)
    a200 = 1.0 - np.exp(-2.0 * np.pi * 200.0 / SAMPLE_RATE)
    a500 = 1.0 - np.exp(-2.0 * np.pi * 500.0 / SAMPLE_RATE)
    a1k = 1.0 - np.exp(-2.0 * np.pi * 1000.0 / SAMPLE_RATE)
    a2k = 1.0 - np.exp(-2.0 * np.pi * 2000.0 / SAMPLE_RATE)
    a4k = 1.0 - np.exp(-2.0 * np.pi * 4000.0 / SAMPLE_RATE)
    a8k = 1.0 - np.exp(-2.0 * np.pi * 8000.0 / SAMPLE_RATE)

    l100 = np.empty_like(x)
    l200 = np.empty_like(x)
    l500 = np.empty_like(x)
    l1k = np.empty_like(x)
    l2k = np.empty_like(x)
    l4k = np.empty_like(x)
    l8k = np.empty_like(x)

    for ch in range(CHANNELS):
        p100 = mic3_b100_prev[ch]
        p200 = mic3_b200_prev[ch]
        p500 = mic3_b500_prev[ch]
        p1k = mic3_b1k_prev[ch]
        p2k = mic3_b2k_prev[ch]
        p4k = mic3_b4k_prev[ch]
        p8k = mic3_b8k_prev[ch]
        for i in range(num_samples):
            s = x[i, ch]
            p100 += a100 * (s - p100)
            p200 += a200 * (s - p200)
            p500 += a500 * (s - p500)
            p1k += a1k * (s - p1k)
            p2k += a2k * (s - p2k)
            p4k += a4k * (s - p4k)
            p8k += a8k * (s - p8k)
            l100[i, ch] = p100
            l200[i, ch] = p200
            l500[i, ch] = p500
            l1k[i, ch] = p1k
            l2k[i, ch] = p2k
            l4k[i, ch] = p4k
            l8k[i, ch] = p8k
        mic3_b100_prev[ch] = p100
        mic3_b200_prev[ch] = p200
        mic3_b500_prev[ch] = p500
        mic3_b1k_prev[ch] = p1k
        mic3_b2k_prev[ch] = p2k
        mic3_b4k_prev[ch] = p4k
        mic3_b8k_prev[ch] = p8k

    eq = MIC3_PRESET["eq_db"]
    b100_band = l100
    b200_band = np.clip(l200 - l100 * 0.75, -32768.0 * 12.0, 32767.0 * 12.0)
    b500_band = np.clip(l500 - l200 * 0.75, -32768.0 * 12.0, 32767.0 * 12.0)
    b1k_band = np.clip(l1k - l500 * 0.75, -32768.0 * 12.0, 32767.0 * 12.0)
    b2k_band = np.clip(l2k - l1k * 0.75, -32768.0 * 12.0, 32767.0 * 12.0)
    b4k_band = np.clip(l4k - l2k * 0.75, -32768.0 * 12.0, 32767.0 * 12.0)
    b8k_band = np.clip(x - l8k * 0.65, -32768.0 * 12.0, 32767.0 * 12.0)

    def db_delta(db_v: float) -> float:
        return float(10.0 ** (db_v / 20.0)) - 1.0

    # DJ 1 (Main Deck): Tabahi sub-bass, heavy punch & razor presence
    dj1 = (
        x
        + b100_band * (db_delta(eq["100Hz"]) + 1.35 * MIC3_PRESET["khatarnak_bass_punch"])
        + b200_band * (db_delta(eq["200Hz"]) + 1.55 * MIC3_PRESET["khatarnak_bass_punch"])
        + b500_band * (db_delta(eq["500Hz"]) + 0.90)
        + b1k_band * (db_delta(eq["1kHz"]) + 1.25)
        + b2k_band * (db_delta(eq["2kHz"]) + 1.55 * MIC3_PRESET["khatarnak_presence_bite"])
        + b4k_band * (db_delta(eq["4kHz"]) + 1.75 * MIC3_PRESET["khatarnak_treble_edge"])
        + b8k_band * (db_delta(eq["8kHz"]) + 1.50 * MIC3_PRESET["khatarnak_treble_edge"])
    )
    dj1 = dj1 * MIC3_PRESET["khatarnak_drive_mult"]
    dj1 = np.tanh(dj1 / 12000.0) * 32200.0

    # DJ 2 to DJ 10 (9 additional staggered DJ layers with stereo movement & slap)
    t_idx = np.arange(num_samples, dtype=np.float32)
    alpha_dj = 1.0 - np.exp(-2.0 * np.pi * 3800.0 / SAMPLE_RATE)
    stack_mix = dj1.copy()

    for idx in range(len(DJ10_DECK_BUFFERS)):
        buf = DJ10_DECK_BUFFERS[idx]
        buf_len = len(buf)
        pos = DJ10_DECK_POS[idx]
        prev = DJ10_DECK_PREV[idx]

        deck_weight = MIC3_PRESET["dj10_deck_mix"] * (0.95 ** idx)
        tap_out, new_pos = _apply_smooth_layer(
            dj1,
            buf,
            buf_len,
            pos,
            prev,
            MIC3_PRESET["dj10_echo_fb"],
            MIC3_PRESET["dj10_echo_mix"] * deck_weight,
            alpha_dj,
        )
        DJ10_DECK_POS[idx] = new_pos

        phase_offset = idx * 0.72
        pan = 0.34 * np.sin(mic3_dj_phase + phase_offset + (2.0 * np.pi * (1.2 + 0.16 * idx) * t_idx / float(SAMPLE_RATE)))
        panned = tap_out.copy()
        if CHANNELS >= 2:
            panned[:, 0] = tap_out[:, 0] * (1.0 + pan) + tap_out[:, 1] * 0.32
            panned[:, 1] = tap_out[:, 1] * (1.0 - pan) + tap_out[:, 0] * 0.32

        stack_mix = stack_mix + (panned * deck_weight)

    mic3_dj_phase = float((mic3_dj_phase + (2.0 * np.pi * 1.45 * num_samples / float(SAMPLE_RATE))) % (2.0 * np.pi))
    mic3_loud_mult = float(max(MIN_MIC3_LOUD_MULT, min(MAX_MIC3_LOUD_MULT, state["mic3_loud"])))
    mic3_boost_mult = float(max(MIN_MIC3_UNLIMITED_MULT, state["mic3_boost"]))
    x = stack_mix * mic3_loud_mult * mic3_boost_mult

    ratio = max(1.0, MIC3_PRESET["compressor_ratio"])
    attack_coeff = 1.0 - np.exp(-1.0 / max(1.0, (MIC3_PRESET["attack_ms"] / 1000.0) * SAMPLE_RATE))
    release_coeff = 1.0 - np.exp(-1.0 / max(1.0, (MIC3_PRESET["release_ms"] / 1000.0) * SAMPLE_RATE))

    peak_val = float(np.max(np.abs(x))) if num_samples > 0 else 0.0
    threshold = 12500.0
    if peak_val > threshold:
        compressed_peak = threshold + ((peak_val - threshold) / ratio)
        desired_gain = compressed_peak / max(1.0, peak_val)
    else:
        desired_gain = 1.0

    coeff = attack_coeff if desired_gain < mic3_env_gain else release_coeff
    block_alpha = min(1.0, coeff * max(1.0, num_samples * 0.25))
    mic3_env_gain = mic3_env_gain + block_alpha * (desired_gain - mic3_env_gain)
    x = x * mic3_env_gain

    if MIC3_PRESET["limiter"]:
        x = np.tanh(x / 32000.0) * 32750.0
        clipped = np.clip(x, -32768.0, 32767.0)
    else:
        clipped = np.clip(x, -32768.0, 32767.0)

    return clipped.astype(np.int16).tobytes()


# ==========================================
# AUDIO PROCESSOR (DEFAULT NORMAL PIPELINE)
# ==========================================

def _apply_smooth_layer(
    dry: np.ndarray,
    buf: np.ndarray,
    buf_len: int,
    pos: int,
    smooth_prev: np.ndarray,
    feedback: float,
    mix: float,
    alpha_echo: float,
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

        buf[positions] = np.clip(
            seg + (smooth_tap * feedback),
            -32768.0 * 16.0,
            32767.0 * 16.0,
        )
        out[offset:offset + count] = seg + (smooth_tap * mix)

        cur_pos = (cur_pos + count) % buf_len
        offset += count

    return out, cur_pos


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
        lift = min(LOW_VOICE_LIFT, LOW_VOICE_FLOOR / rms)
        audio = audio * lift

    alpha_hpf = 1.0 - np.exp(-2.0 * np.pi * HPF_CUTOFF / SAMPLE_RATE)
    alpha_mota = 1.0 - np.exp(-2.0 * np.pi * MOTA_CUTOFF / SAMPLE_RATE)
    alpha_punch = 1.0 - np.exp(-2.0 * np.pi * PUNCH_CUTOFF / SAMPLE_RATE)
    alpha_clarity = 1.0 - np.exp(-2.0 * np.pi * CLARITY_CUTOFF / SAMPLE_RATE)
    alpha_presence = 1.0 - np.exp(-2.0 * np.pi * PRESENCE_CUTOFF / SAMPLE_RATE)
    alpha_bass_deep = 1.0 - np.exp(-2.0 * np.pi * BASS_DEEP_CUTOFF / SAMPLE_RATE)

    hpf_low = np.empty_like(audio)
    mota_low = np.empty_like(audio)
    punch_low = np.empty_like(audio)
    clarity_low = np.empty_like(audio)
    presence_low = np.empty_like(audio)
    bass_deep_low = np.empty_like(audio)

    for channel in range(CHANNELS):
        p_hpf = hpf_low_previous[channel]
        p_mota = mota_low_previous[channel]
        p_punch = punch_low_previous[channel]
        p_clarity = clarity_low_previous[channel]
        p_presence = presence_low_previous[channel]
        p_bass_deep = bass_deep_low_previous[channel]
        for i in range(num_samples):
            x = audio[i, channel]
            p_hpf += alpha_hpf * (x - p_hpf)
            clean_x = x - p_hpf
            p_mota += alpha_mota * (clean_x - p_mota)
            p_punch += alpha_punch * (clean_x - p_punch)
            p_clarity += alpha_clarity * (clean_x - p_clarity)
            p_presence += alpha_presence * (clean_x - p_presence)
            p_bass_deep += alpha_bass_deep * (clean_x - p_bass_deep)
            hpf_low[i, channel] = p_hpf
            mota_low[i, channel] = p_mota
            punch_low[i, channel] = p_punch
            clarity_low[i, channel] = p_clarity
            presence_low[i, channel] = p_presence
            bass_deep_low[i, channel] = p_bass_deep
        hpf_low_previous[channel] = p_hpf
        mota_low_previous[channel] = p_mota
        punch_low_previous[channel] = p_punch
        clarity_low_previous[channel] = p_clarity
        presence_low_previous[channel] = p_presence
        bass_deep_low_previous[channel] = p_bass_deep

    base_clean = audio - hpf_low
    clarity_high = base_clean - clarity_low
    presence_high = base_clean - presence_low

    mota_gain = (get_mota_multiplier(state["mota_level"]) if state["mota"] else 1.0) * DEFAULT_MOTA_BOOST_MULT
    punch_gain = (get_punch_multiplier(state["punch_level"]) if state["punch"] else 1.0) * DEFAULT_PUNCH_BOOST_MULT
    clarity_gain = (get_clarity_multiplier(state["clarity_level"]) if state["clarity"] else 1.0) * DEFAULT_SHARP_BULAND_MULT
    presence_gain = get_presence_multiplier(state["presence_level"]) if state["presence"] else 1.0
    bass_gain = get_bass_multiplier(state["bass_level"]) if state["bass"] else 1.0

    # Extra heavy Punch + Bhari Pan (Deep Bass + Mota) + Sharp Clarity + Presence
    audio = (
        base_clean
        + (bass_deep_low * (bass_gain - 1.0) * DEFAULT_MOTA_BOOST_MULT)
        + (mota_low * (mota_gain - 1.0))
        + (punch_low * (punch_gain - 1.0))
        + (clarity_high * (clarity_gain - 1.0))
        + (presence_high * (presence_gain - 1.0))
    )

    if state["shrill"]:
        alpha1 = 1.0 - np.exp(-2.0 * np.pi * SHRILL_CUTOFF / SAMPLE_RATE)
        alpha2 = 1.0 - np.exp(-2.0 * np.pi * ULTRA_SHARP_CUTOFF / SAMPLE_RATE)

        low1 = np.empty_like(audio)
        low2 = np.empty_like(audio)

        for channel in range(CHANNELS):
            prev1 = shrill_low_previous[channel]
            prev2 = ultra_sharp_low_previous[channel]
            for i in range(num_samples):
                x = audio[i, channel]
                prev1 += alpha1 * (x - prev1)
                prev2 += alpha2 * (x - prev2)
                low1[i, channel] = prev1
                low2[i, channel] = prev2
            shrill_low_previous[channel] = prev1
            ultra_sharp_low_previous[channel] = prev2

        p_high = audio - low1
        ultra_high = audio - low2
        audio = (low1 * 0.75) + (p_high * SHRILL_AMOUNT) + (ultra_high * ULTRA_SHARP_AMOUNT)

    if state["robot"]:
        r_phases = _robot_phase + (2.0 * np.pi * ROBOT_FREQ_HZ * t)
        modulator = np.sin(r_phases)[:, None]
        robot_signal = audio * modulator
        audio = ((1.0 - ROBOT_MIX) * audio) + (ROBOT_MIX * robot_signal)
        _robot_phase = float(
            (r_phases[-1] + (2.0 * np.pi * ROBOT_FREQ_HZ / SAMPLE_RATE)) % (2.0 * np.pi)
        )

    gain = state["volume"] / 100.0
    loudness_mult = get_loudness_multiplier(state["loudness"])
    boost_mult = get_boost_multiplier(state["boost"])
    db_mult = get_db_multiplier(state["loud_db"])
    audio = audio * gain * loudness_mult * boost_mult * db_mult * DEFAULT_SHARP_BULAND_MULT

    if state["echo"]:
        cfg = get_double_echo_config(state["echo_level"])
        alpha_echo = 1.0 - np.exp(-2.0 * np.pi * SMOOTH_ECHO_CUTOFF / SAMPLE_RATE)

        audio, echo1_position = _apply_smooth_layer(
            audio,
            echo1_buffer,
            ECHO1_SAMPLES,
            echo1_position,
            echo1_smooth_prev,
            cfg["fb1"],
            cfg["mix1"],
            alpha_echo,
        )
        if cfg["use_layer2"]:
            audio, echo2_position = _apply_smooth_layer(
                audio,
                echo2_buffer,
                ECHO2_SAMPLES,
                echo2_position,
                echo2_smooth_prev,
                cfg["fb2"],
                cfg["mix2"],
                alpha_echo,
            )

    if state["softsaturation"]:
        drive = get_sat_drive(state["sat_level"])
        norm = audio / 32767.0
        saturated = (np.tanh(norm * drive) / np.tanh(drive)) * 32767.0
        clipped = np.clip(saturated, -32768.0, 32767.0)
        return clipped.astype(np.int16).tobytes()

    clipped = np.clip(audio, -32768.0, 32767.0)
    return clipped.astype(np.int16).tobytes()


# ==========================================
# USERBOT VC & COMMAND HANDLERS
# ==========================================

async def attach_user_handlers(u_client: TelegramClient, u_calls: PyTgCalls):
    global _handlers_attached
    if _handlers_attached:
        return
    _handlers_attached = True

    stream_filter = build_stream_frame_filter()

    @u_calls.on_update(stream_filter)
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
                    if not raw_pcm:
                        continue

                    processed = process_audio(raw_pcm)
                    await push_audio_frame(u_calls, target, processed)
                    frame_counter += 1
            except Exception:
                log.exception("Audio relay processing failed")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.noisegate(?:\s+(on|off))?$",
        )
    )
    async def noisegate_handler(event):
        value = event.pattern_match.group(1)
        if value:
            state["noise_gate"] = value == "on"
        await event.reply(
            f"🚪 Noise Gate: `{'ON' if state['noise_gate'] else 'OFF'}` (Threshold: `{state['gate_rms']:.0f}` RMS)"
        )

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.gate(?:\s+(\d+(?:\.\d+)?))?$",
        )
    )
    async def gate_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🚪 Current Gate RMS: **`{state['gate_rms']:.0f}`** (Range: `{MIN_GATE_RMS:.0f}` to `{MAX_GATE_RMS:.0f}`)"
            )
            return

        rms_val = float(value)
        if not MIN_GATE_RMS <= rms_val <= MAX_GATE_RMS:
            await event.reply(
                f"❌ Gate RMS `{MIN_GATE_RMS:.0f}` se `{MAX_GATE_RMS:.0f}` ke beech rakhein."
            )
            return

        state["gate_rms"] = rms_val
        state["noise_gate"] = True
        await event.reply(f"🚪 Gate RMS updated: **`{rms_val:.0f}`** (Noise Gate `ON`)")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.mic3loud(?:\s+(\d+(?:\.\d+)?))?$",
        )
    )
    async def mic3loud_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🔊 Current Mic3 Loudness: **`{state['mic3_loud']:.2f}x`** (Range: `{MIN_MIC3_LOUD_MULT}` to `{MAX_MIC3_LOUD_MULT}`)"
            )
            return

        mult = float(value)
        if not MIN_MIC3_LOUD_MULT <= mult <= MAX_MIC3_LOUD_MULT:
            await event.reply(
                f"❌ Mic3 Loudness `{MIN_MIC3_LOUD_MULT}` se `{MAX_MIC3_LOUD_MULT}` ke beech rakhein."
            )
            return

        state["mic3_loud"] = mult
        await event.reply(f"🔊 Mic3 Loudness updated: **`{mult:.2f}x`** (10 DJ Decks)")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.mic3boost(?:\s+(\d+(?:\.\d+)?))?$",
        )
    )
    async def mic3boost_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🔥 Current Mic3 Boost: **`{state['mic3_boost']:.2f}x`** (Unlimited, min `{MIN_MIC3_UNLIMITED_MULT}`)"
            )
            return

        mult = float(value)
        if mult < MIN_MIC3_UNLIMITED_MULT:
            await event.reply(f"❌ Mic3 Boost `{MIN_MIC3_UNLIMITED_MULT}` se kam na rakhein.")
            return

        state["mic3_boost"] = mult
        await event.reply(f"🔥 Mic3 Boost updated: **`{mult:.2f}x`** (Unlimited)")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.mic2loud(?:\s+(\d+(?:\.\d+)?))?$",
        )
    )
    async def mic2loud_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🔊 Current Mic2 Loudness: **`{MIC2_PRESET['loudness_mult']:.2f}x`** (Unlimited, min `{MIN_MIC2_UNLIMITED_MULT}`)"
            )
            return

        mult = float(value)
        if mult < MIN_MIC2_UNLIMITED_MULT:
            await event.reply(f"❌ Mic2 Loudness `{MIN_MIC2_UNLIMITED_MULT}` se kam na rakhein.")
            return

        MIC2_PRESET["loudness_mult"] = mult
        await event.reply(f"🔊 Mic2 Loudness updated: **`{mult:.2f}x`** (Unlimited)")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.mic2punch(?:\s+(\d+(?:\.\d+)?))?$",
        )
    )
    async def mic2punch_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"💥 Current Mic2 Punch: **`{MIC2_PRESET['punch_mult']:.2f}x`** (Unlimited, min `{MIN_MIC2_UNLIMITED_MULT}`)"
            )
            return

        mult = float(value)
        if mult < MIN_MIC2_UNLIMITED_MULT:
            await event.reply(f"❌ Mic2 Punch `{MIN_MIC2_UNLIMITED_MULT}` se kam na rakhein.")
            return

        MIC2_PRESET["punch_mult"] = mult
        await event.reply(f"💥 Mic2 Punch updated: **`{mult:.2f}x`** (Unlimited)")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.mic2boost(?:\s+(\d+(?:\.\d+)?))?$",
        )
    )
    async def mic2boost_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🔥 Current Mic2 Boost: **`{MIC2_PRESET['boost_mult']:.2f}x`** (Unlimited, min `{MIN_MIC2_UNLIMITED_MULT}`)"
            )
            return

        mult = float(value)
        if mult < MIN_MIC2_UNLIMITED_MULT:
            await event.reply(f"❌ Mic2 Boost `{MIN_MIC2_UNLIMITED_MULT}` se kam na rakhein.")
            return

        MIC2_PRESET["boost_mult"] = mult
        await event.reply(f"🔥 Mic2 Boost updated: **`{mult:.2f}x`** (Unlimited)")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.mic2pitch(?:\s+(-?\d+(?:\.\d+)?))?$",
        )
    )
    async def mic2pitch_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🎼 Current Mic2 Pitch: **`{MIC2_PRESET['pitch_semitones']:+.2f}`** (Unlimited, min `{MIN_MIC2_PITCH_SEMITONES:+.0f}`)"
            )
            return

        pitch_val = float(value)
        if pitch_val < MIN_MIC2_PITCH_SEMITONES:
            await event.reply(f"❌ Mic2 Pitch `{MIN_MIC2_PITCH_SEMITONES:+.0f}` se kam na rakhein.")
            return

        MIC2_PRESET["pitch_semitones"] = pitch_val
        await event.reply(f"🎼 Mic2 Pitch updated: **`{pitch_val:+.2f}`** (Unlimited)")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.mic2shrill(?:\s+(\d+(?:\.\d+)?))?$",
        )
    )
    async def mic2shrill_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"⚡ Current Mic2 Shrill: **`{MIC2_PRESET['shrill_mult']:.2f}x`** (Unlimited, min `{MIN_MIC2_UNLIMITED_MULT}`)"
            )
            return

        mult = float(value)
        if mult < MIN_MIC2_UNLIMITED_MULT:
            await event.reply(f"❌ Mic2 Shrill `{MIN_MIC2_UNLIMITED_MULT}` se kam na rakhein.")
            return

        MIC2_PRESET["shrill_mult"] = mult
        await event.reply(f"⚡ Mic2 Shrill updated: **`{mult:.2f}x`** (Unlimited)")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.mic2bhari(?:\s+(\d+(?:\.\d+)?))?$",
        )
    )
    async def mic2bhari_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🪨 Current Mic2 Bhari: **`{MIC2_PRESET['bhari_mult']:.2f}x`** (Unlimited, min `{MIN_MIC2_UNLIMITED_MULT}`)"
            )
            return

        mult = float(value)
        if mult < MIN_MIC2_UNLIMITED_MULT:
            await event.reply(f"❌ Mic2 Bhari `{MIN_MIC2_UNLIMITED_MULT}` se kam na rakhein.")
            return

        MIC2_PRESET["bhari_mult"] = mult
        await event.reply(f"🪨 Mic2 Bhari updated: **`{mult:.2f}x`** (Unlimited)")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.mic2mota(?:\s+(\d+(?:\.\d+)?))?$",
        )
    )
    async def mic2mota_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🏋️ Current Mic2 Mota: **`{MIC2_PRESET['mota_mult']:.2f}x`** (Unlimited, min `{MIN_MIC2_UNLIMITED_MULT}`)"
            )
            return

        mult = float(value)
        if mult < MIN_MIC2_UNLIMITED_MULT:
            await event.reply(f"❌ Mic2 Mota `{MIN_MIC2_UNLIMITED_MULT}` se kam na rakhein.")
            return

        MIC2_PRESET["mota_mult"] = mult
        await event.reply(f"🏋️ Mic2 Mota updated: **`{mult:.2f}x`** (Unlimited)")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.mic2echo(?:\s+(on|off|\d+(?:\.\d+)?))?$",
        )
    )
    async def mic2echo_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🔁 Mic2 Echo: `{'ON' if MIC2_PRESET['echo_enabled'] else 'OFF'}` • Level/Mix: **`{MIC2_PRESET['echo_mix']:.2f}`** (Unlimited)"
            )
            return

        if value == "on":
            MIC2_PRESET["echo_enabled"] = True
        elif value == "off":
            MIC2_PRESET["echo_enabled"] = False
        else:
            echo_val = float(value)
            MIC2_PRESET["echo_enabled"] = echo_val > 0.0
            MIC2_PRESET["echo_mix"] = echo_val
            MIC2_PRESET["echo_fb"] = min(0.85, echo_val * 0.6)

        await event.reply(
            f"🔁 Mic2 Echo: `{'ON' if MIC2_PRESET['echo_enabled'] else 'OFF'}` • Level/Mix: **`{MIC2_PRESET['echo_mix']:.2f}`** (Unlimited)"
        )

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.mic2_1khz(?:\s+(-?\d+(?:\.\d+)?))?$",
        )
    )
    async def mic2_1khz_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🎛 Mic2 1kHz EQ: **`{MIC2_PRESET['mid_1khz_eq_db']:+.2f} dB`** (Range: `{MIN_MIC2_1KHZ_DB:.0f}` to `{MAX_MIC2_1KHZ_DB:+.0f} dB`)"
            )
            return

        db_val = float(value)
        if not MIN_MIC2_1KHZ_DB <= db_val <= MAX_MIC2_1KHZ_DB:
            await event.reply(
                f"❌ Mic2 1kHz `{MIN_MIC2_1KHZ_DB:.0f}` se `{MAX_MIC2_1KHZ_DB:+.0f}` dB ke beech rakhein."
            )
            return

        MIC2_PRESET["mid_1khz_eq_db"] = db_val
        await event.reply(f"🎛 Mic2 1kHz EQ updated: **`{db_val:+.2f} dB`**")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.mic2_8khz(?:\s+(-?\d+(?:\.\d+)?))?$",
        )
    )
    async def mic2_8khz_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🎛 Mic2 8kHz EQ: **`{MIC2_PRESET['treble_8khz_eq_db']:+.2f} dB`** (Range: `{MIN_MIC2_8KHZ_DB:.0f}` to `{MAX_MIC2_8KHZ_DB:+.0f} dB`)"
            )
            return

        db_val = float(value)
        if not MIN_MIC2_8KHZ_DB <= db_val <= MAX_MIC2_8KHZ_DB:
            await event.reply(
                f"❌ Mic2 8kHz `{MIN_MIC2_8KHZ_DB:.0f}` se `{MAX_MIC2_8KHZ_DB:+.0f}` dB ke beech rakhein."
            )
            return

        MIC2_PRESET["treble_8khz_eq_db"] = db_val
        await event.reply(f"🎛 Mic2 8kHz EQ updated: **`{db_val:+.2f} dB`**")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.mic2(?:\s+(on|off))?$",
        )
    )
    async def mic2_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🎙 Mic2 (`AKHAND FIGHTER ~ SYSTEM`): `{'ON' if state['mic2'] else 'OFF'}`\n"
                "Use `.mic2 on` or `.mic2 off`."
            )
            return

        state["mic2"] = value == "on"
        if state["mic2"]:
            state["mic3"] = False
            await event.reply(
                "🟢 **MIC2 ON (`AKHAND FIGHTER ~ SYSTEM`)**\n\n"
                f"• Comp + Limiter: `{'ON' if MIC2_PRESET['compressor_limiter'] else 'OFF'}`\n"
                f"• Loud: `{MIC2_PRESET['loudness_mult']:.2f}x` • Punch: `{MIC2_PRESET['punch_mult']:.2f}x` • Boost: `{MIC2_PRESET['boost_mult']:.2f}x`\n"
                f"• Pitch: `{MIC2_PRESET['pitch_semitones']:+.2f}` • Shrill: `{MIC2_PRESET['shrill_mult']:.2f}x` • Bhari: `{MIC2_PRESET['bhari_mult']:.2f}x` • Mota: `{MIC2_PRESET['mota_mult']:.2f}x`\n"
                f"• Echo: `{'ON' if MIC2_PRESET['echo_enabled'] else 'OFF'}` (Mix `{MIC2_PRESET['echo_mix']:.2f}`)\n"
                f"• Gain: `{MIC2_PRESET['gain_db']:.2f}` • Loudness Trim: `{MIC2_PRESET['loudness_trim']:.2f}`\n"
                f"• Sat Drive: `{MIC2_PRESET['saturation_drive']:.2f}` • Distortion: `{MIC2_PRESET['distortion']:.2f}`\n"
                f"• Noise Gate: `{MIC2_PRESET['noise_gate']:.2f}` • Noise Reduction: `{MIC2_PRESET['noise_reduction']:.2f}`\n"
                f"• 1kHz EQ: `{MIC2_PRESET['mid_1khz_eq_db']:+.2f} dB` • Presence EQ: `{MIC2_PRESET['presence_eq_db']:.2f} dB` • Bass EQ: `{MIC2_PRESET['bass_eq_db']:.2f} dB` • Treble EQ: `{MIC2_PRESET['treble_eq_db']:.2f} dB` • 8kHz EQ: `{MIC2_PRESET['treble_8khz_eq_db']:+.2f} dB`"
            )
        else:
            await event.reply("🛑 **MIC2 OFF** (Normal audio settings active)")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.mic3(?:\s+(on|off))?$",
        )
    )
    async def mic3_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🔥 Mic3 (`10 DJ TABAHI • {state['mic3_loud']:.1f}X LOUD • {state['mic3_boost']:.1f}X BOOST`): `{'ON' if state['mic3'] else 'OFF'}`\n"
                "Use `.mic3 on` or `.mic3 off`."
            )
            return

        state["mic3"] = value == "on"
        if state["mic3"]:
            state["mic2"] = False
            await event.reply(
                f"🔥 **MIC3 ON (10 DJ TABAHI MODE • {state['mic3_loud']:.1f}X LOUD)**\n\n"
                f"• Loud Multiplier: `{state['mic3_loud']:.1f}x` (Max `{MAX_MIC3_LOUD_MULT:.0f}x`) • Boost: `{state['mic3_boost']:.2f}x` (Unlimited)\n"
                f"• Base Gain `+{MIC3_PRESET['base_mic_gain_db']:.0f} dB` + Drive `{MIC3_PRESET['khatarnak_drive_mult']:.2f}x`\n"
                f"• 10 DJ Decks Mix: `{MIC3_PRESET['dj10_deck_mix']:.2f}` + Slap `{MIC3_PRESET['dj10_echo_mix']:.2f}` (FB `{MIC3_PRESET['dj10_echo_fb']:.2f}`)\n"
                f"• Compressor: `{MIC3_PRESET['compressor_ratio']:.1f}:1` • Attack `{MIC3_PRESET['attack_ms']:.0f}ms` / Release `{MIC3_PRESET['release_ms']:.0f}ms`\n"
                f"• Limiter: `{'ON' if MIC3_PRESET['limiter'] else 'OFF'}` • Gate: `{MIC3_PRESET['noise_gate']}`\n"
                f"• EQ: `100Hz(+6.5) 200Hz(+6) 500Hz(+2.5) 1k(+4.5) 2k(+6) 4k(+7.5) 8k(+6.5)`"
            )
        else:
            await event.reply("🛑 **MIC3 OFF** (Normal audio settings active)")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.limiter2(?:\s+(on|off))?$",
        )
    )
    async def limiter2_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🎚 Mic2 Limiter: `{'ON' if MIC2_PRESET['compressor_limiter'] else 'OFF'}`\n"
                "Use `.limiter2 on` or `.limiter2 off`."
            )
            return

        MIC2_PRESET["compressor_limiter"] = value == "on"
        await event.reply(
            f"{'🟢' if MIC2_PRESET['compressor_limiter'] else '🛑'} **MIC2 LIMITER {'ON' if MIC2_PRESET['compressor_limiter'] else 'OFF'}**"
        )

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.limiter3(?:\s+(on|off))?$",
        )
    )
    async def limiter3_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🎚 Mic3 Limiter: `{'ON' if MIC3_PRESET['limiter'] else 'OFF'}`\n"
                "Use `.limiter3 on` or `.limiter3 off`."
            )
            return

        MIC3_PRESET["limiter"] = value == "on"
        await event.reply(
            f"{'🟢' if MIC3_PRESET['limiter'] else '🛑'} **MIC3 LIMITER {'ON' if MIC3_PRESET['limiter'] else 'OFF'}**"
        )

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.ss(?:\s+(on|off|https?://\S+))?$",
        )
    )
    async def ss_handler(event):
        global SS_IMAGE_URL

        arg = event.pattern_match.group(1)
        if not arg:
            await event.reply(
                f"📺 Screen Share (`.ss`): `{'ON' if state['ss_active'] else 'OFF'}`\n"
                "Use `.ss on`, `.ss <image_url>`, or `.ss off`."
            )
            return

        if not state["active"] or state["target"] is None:
            await event.reply("❌ Pehle `.forward <target_id> <source_id>` se VC join karein.")
            return

        target = state["target"]
        if arg == "off":
            msg = await event.reply("⏳ Screen Share band kar raha hoon...")
            try:
                async with audio_lock:
                    await maybe_await(
                        u_calls.play(
                            target,
                            build_target_stream(with_ss=False),
                        )
                    )
                    try:
                        await maybe_await(
                            u_calls.record(
                                target,
                                RecordStream(True, AUDIO_PARAMETERS),
                            )
                        )
                    except Exception:
                        pass
                state["ss_active"] = False
                await msg.edit("🛑 **SCREEN SHARE OFF** (Forwarding active)")
            except Exception as err:
                log.exception("Failed to stop .ss off")
                await msg.edit(f"❌ `.ss off` failed:\n`{str(err)[:1000]}`")
            return

        if arg.startswith(("http://", "https://")):
            SS_IMAGE_URL = arg.strip()
            if os.path.exists(SS_VIDEO_PATH):
                try:
                    os.remove(SS_VIDEO_PATH)
                except Exception:
                    pass

        msg = await event.reply("⏳ Image se 10-minute (600s) looping video bana raha hoon...")
        try:
            video_path = await ensure_ss_video()
            async with audio_lock:
                await maybe_await(
                    u_calls.play(
                        target,
                        build_target_stream(with_ss=True, video_path=video_path),
                    )
                )
                try:
                    await maybe_await(
                        u_calls.record(
                            target,
                            RecordStream(True, AUDIO_PARAMETERS),
                        )
                    )
                except Exception:
                    pass
            state["ss_active"] = True
            await msg.edit(
                "🟢 **SCREEN SHARE + FORWARDING ACTIVE**\n\n"
                f"🎬 Video: `{SS_DURATION_SEC}s` (`10 min`) • Loop Active\n"
                f"🎙 Relay: `{state['source']}` ➡️ `{target}`"
            )
        except Exception as err:
            state["ss_active"] = False
            log.exception("Failed to start .ss on")
            await msg.edit(f"❌ `.ss on` failed:\n`{str(err)[:1000]}`")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.status$",
        )
    )
    async def user_status_handler(event):
        echo_cfg = get_double_echo_config(state["echo_level"])
        await event.reply(
            "📊 **RURAL AUDIO STATUS**\n\n"
            f"• Relay: `{'ON' if state['active'] else 'OFF'}`\n"
            f"• Noise Gate: `{'ON' if state['noise_gate'] else 'OFF'}` (`{state['gate_rms']:.0f}` RMS)\n"
            f"• Mic2: `{'ON' if state['mic2'] else 'OFF'}` (1kHz `{MIC2_PRESET['mid_1khz_eq_db']:+.1f}dB` • 8kHz `{MIC2_PRESET['treble_8khz_eq_db']:+.1f}dB` • Loud `{MIC2_PRESET['loudness_mult']:.1f}x` • Punch `{MIC2_PRESET['punch_mult']:.1f}x` • Boost `{MIC2_PRESET['boost_mult']:.1f}x` • Pitch `{MIC2_PRESET['pitch_semitones']:+.1f}` • Shrill `{MIC2_PRESET['shrill_mult']:.1f}x` • Bhari `{MIC2_PRESET['bhari_mult']:.1f}x` • Mota `{MIC2_PRESET['mota_mult']:.1f}x` • Echo `{'ON' if MIC2_PRESET['echo_enabled'] else 'OFF'}` `{MIC2_PRESET['echo_mix']:.2f}`)\n"
            f"• Mic3 (10 DJ TABAHI • {state['mic3_loud']:.1f}x / Max {MAX_MIC3_LOUD_MULT:.0f}x • Boost {state['mic3_boost']:.1f}x): `{'ON' if state['mic3'] else 'OFF'}` (Limiter: `{'ON' if MIC3_PRESET['limiter'] else 'OFF'}`)\n"
            f"• Screen Share (`.ss`): `{'ON' if state['ss_active'] else 'OFF'}`\n"
            f"• Default Buland/Sharp: `{DEFAULT_SHARP_BULAND_MULT:.1f}x` • Punch x`{DEFAULT_PUNCH_BOOST_MULT:.1f}` • Bhari/Mota x`{DEFAULT_MOTA_BOOST_MULT:.1f}`\n"
            f"• Gain: `{state['volume']}%`\n"
            f"• Loud: `+{state['loud_db']:.1f} dB` (Max `{MAX_LOUD_DB:.0f} dB`)\n"
            f"• Loudness: `{state['loudness']:.2f}x` (Max `{MAX_LOUDNESS_MULT:.0f}x`)\n"
            f"• Boost: `{state['boost']:.2f}x` (Max `{MAX_BOOST_MULT:.0f}x`)\n"
            f"• Echo: `{'ON' if state['echo'] else 'OFF'}` (`{state['echo_level']}/{MAX_ECHO_LEVEL}` — {echo_cfg['label']})\n"
            f"• Mota: `{'ON' if state['mota'] else 'OFF'}` (`{state['mota_level']}/{MAX_MOTA_LEVEL}` = `{get_mota_multiplier(state['mota_level']):.1f}x`)\n"
            f"• Bass: `{'ON' if state['bass'] else 'OFF'}` (`{state['bass_level']}/{MAX_BASS_LEVEL}` = `{get_bass_multiplier(state['bass_level']):.1f}x`)\n"
            f"• Clarity: `{'ON' if state['clarity'] else 'OFF'}` (`{state['clarity_level']}/{MAX_CLARITY_LEVEL}`)\n"
            f"• Presence: `{'ON' if state['presence'] else 'OFF'}` (`{state['presence_level']}/{MAX_PRESENCE_LEVEL}` = `{get_presence_multiplier(state['presence_level']):.1f}x`)\n"
            f"• Punch: `{'ON' if state['punch'] else 'OFF'}` (`{state['punch_level']}/{MAX_PUNCH_LEVEL}` = `{get_punch_multiplier(state['punch_level']):.1f}x`)\n"
            f"• SoftSaturation: `{'ON' if state['softsaturation'] else 'OFF'}` (`{state['sat_level']}/{MAX_SAT_LEVEL}`)\n"
            f"• Shrill: `{'ON' if state['shrill'] else 'OFF'}`\n"
            f"• Robot: `{'ON' if state['robot'] else 'OFF'}`"
        )

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.forward\s+(-?\d+)\s+(-?\d+)$",
        )
    )
    async def forward_handler(event):
        if state["active"]:
            await event.reply(
                "❌ Forwarding already running.\n"
                "Use `.stopforward` first."
            )
            return

        target = int(event.pattern_match.group(1))
        source = int(event.pattern_match.group(2))

        if target == source:
            await event.reply("❌ Source and target must be different.")
            return

        msg = await event.reply("⏳ Connecting to source and target VCs...")

        try:
            reset_audio_effects()

            await maybe_await(
                u_calls.play(
                    target,
                    build_target_stream(with_ss=False),
                )
            )
            await maybe_await(
                u_calls.record(
                    target,
                    RecordStream(True, AUDIO_PARAMETERS),
                )
            )

            await maybe_await(
                u_calls.play(
                    source,
                    MediaStream(ExternalMedia.AUDIO, AUDIO_PARAMETERS),
                )
            )
            await maybe_await(
                u_calls.record(
                    source,
                    RecordStream(True, AUDIO_PARAMETERS),
                )
            )

            state["source"] = source
            state["target"] = target
            state["volume"] = DEFAULT_VOLUME
            state["loudness"] = DEFAULT_LOUDNESS_MULT
            state["active"] = True
            state["ss_active"] = False
            telemetry["mic_enabled"] = True

            echo_cfg = get_double_echo_config(state["echo_level"])
            await msg.edit(
                "🟢 **VC AUDIO RELAY STARTED**\n\n"
                f"🎧 Source: `{source}`\n"
                f"🔊 Target: `{target}`\n"
                f"🚪 Noise Gate: `{'ON' if state['noise_gate'] else 'OFF'}` (`{state['gate_rms']:.0f}` RMS)\n"
                f"🎙 Mic2: `{'ON' if state['mic2'] else 'OFF'}` • Mic3 (10 DJ TABAHI • {state['mic3_loud']:.1f}x): `{'ON' if state['mic3'] else 'OFF'}`\n"
                f"🎚 Limiter2: `{'ON' if MIC2_PRESET['compressor_limiter'] else 'OFF'}` • Limiter3: `{'ON' if MIC3_PRESET['limiter'] else 'OFF'}`\n"
                f"⚡ Buland/Sharp: `{DEFAULT_SHARP_BULAND_MULT:.1f}x` • Punch x`{DEFAULT_PUNCH_BOOST_MULT:.1f}` • Bhari/Mota x`{DEFAULT_MOTA_BOOST_MULT:.1f}`\n"
                f"📢 Gain: `{DEFAULT_VOLUME}%`\n"
                f"🔊 Loud: `+{state['loud_db']:.1f} dB` (Max `{MAX_LOUD_DB:.0f} dB`)\n"
                f"🎚 Loudness: `{state['loudness']:.2f}x` (Max `{MAX_LOUDNESS_MULT:.0f}x`)\n"
                f"🔥 Boost: `{state['boost']:.2f}x` (Max `{MAX_BOOST_MULT:.0f}x`)\n"
                f"🔁 Echo: `{'ON' if state['echo'] else 'OFF'}` (`{state['echo_level']}/{MAX_ECHO_LEVEL}` — {echo_cfg['label']})\n"
                f"🏋️ Mota: `{'ON' if state['mota'] else 'OFF'}` (`{state['mota_level']}/{MAX_MOTA_LEVEL}` = `{get_mota_multiplier(state['mota_level']):.1f}x`)\n"
                f"🎙 Clarity: `{'ON' if state['clarity'] else 'OFF'}` (`{state['clarity_level']}/{MAX_CLARITY_LEVEL}`)\n"
                f"💥 Punch: `{'ON' if state['punch'] else 'OFF'}` (`{state['punch_level']}/{MAX_PUNCH_LEVEL}` = `{get_punch_multiplier(state['punch_level']):.1f}x`)\n"
                "📺 Screen Share: `.ss on` / `.ss off`\n\n"
                "Use `.stopforward` to stop."
            )
        except Exception as error:
            state["active"] = False
            state["ss_active"] = False
            telemetry["mic_enabled"] = False
            log.exception("Relay startup failed")

            for chat_id in (source, target):
                await leave_vc_safely(u_calls, chat_id)

            state["source"] = None
            state["target"] = None

            await msg.edit(
                f"❌ **Failed to start relay**\n\n`{str(error)[:1200]}`"
            )

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.stopforward$",
        )
    )
    async def stop_handler(event):
        if not state["active"]:
            await event.reply("⚪ No active forwarding session.")
            return

        source = state["source"]
        target = state["target"]
        state["active"] = False
        state["ss_active"] = False
        telemetry["mic_enabled"] = False

        async with audio_lock:
            for chat_id in (source, target):
                if chat_id is not None:
                    await leave_vc_safely(u_calls, chat_id)

        state["source"] = None
        state["target"] = None
        reset_audio_effects()

        await event.reply(
            "🛑 **FORWARDING STOPPED**\n\n"
            "Disconnected from both voice chats."
        )

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.loud(?:\s+(-?\d+(?:\.\d+)?))?$",
        )
    )
    async def loud_handler(event):
        value = event.pattern_match.group(1)
        if state["mic3"]:
            if not value:
                await event.reply(
                    f"🔊 Current Mic3 Loudness: **`{state['mic3_loud']:.2f}x`** (Range: `{MIN_MIC3_LOUD_MULT}` to `{MAX_MIC3_LOUD_MULT}`)"
                )
                return

            mult = float(value)
            if not MIN_MIC3_LOUD_MULT <= mult <= MAX_MIC3_LOUD_MULT:
                await event.reply(
                    f"❌ Mic3 Loudness `{MIN_MIC3_LOUD_MULT}` se `{MAX_MIC3_LOUD_MULT}` ke beech rakhein."
                )
                return

            state["mic3_loud"] = mult
            await event.reply(f"🔊 Mic3 Loudness updated: **`{mult:.2f}x`**")
            return

        if not value:
            await event.reply(
                f"🔊 Current Loud: **`+{state['loud_db']:.1f} dB`** (Range: `{MIN_LOUD_DB:.0f}` to `{MAX_LOUD_DB:.0f} dB`)"
            )
            return

        db_val = float(value)
        if not MIN_LOUD_DB <= db_val <= MAX_LOUD_DB:
            await event.reply(
                f"❌ Loud dB `{MIN_LOUD_DB:.0f}` se `{MAX_LOUD_DB:.0f}` ke beech rakhein."
            )
            return

        state["loud_db"] = db_val
        await event.reply(f"🔊 Loud updated: **`+{db_val:.1f} dB`**")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.loudness(?:\s+(\d+(?:\.\d+)?))?$",
        )
    )
    async def loudness_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🎚 Current Loudness: **`{state['loudness']:.2f}x`** (Range: `{MIN_LOUDNESS_MULT}` to `{MAX_LOUDNESS_MULT}`)"
            )
            return

        mult = float(value)
        if not MIN_LOUDNESS_MULT <= mult <= MAX_LOUDNESS_MULT:
            await event.reply(
                f"❌ Loudness `{MIN_LOUDNESS_MULT}` se `{MAX_LOUDNESS_MULT}` ke beech rakhein."
            )
            return

        state["loudness"] = mult
        await event.reply(f"🎚 Loudness updated: **`{mult:.2f}x`**")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.boost(?:\s+(\d+(?:\.\d+)?))?$",
        )
    )
    async def boost_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(
                f"🔥 Current Boost: **`{state['boost']:.2f}x`** (Range: `{MIN_BOOST_MULT}` to `{MAX_BOOST_MULT}`)"
            )
            return

        mult = float(value)
        if not MIN_BOOST_MULT <= mult <= MAX_BOOST_MULT:
            await event.reply(
                f"❌ Boost `{MIN_BOOST_MULT}` se `{MAX_BOOST_MULT}` ke beech rakhein."
            )
            return

        state["boost"] = mult
        await event.reply(f"🔥 Boost updated: **`{mult:.2f}x`**")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.mota(?:\s+(on|off|[1-5]))?$",
        )
    )
    async def mota_handler(event):
        value = event.pattern_match.group(1)
        if value == "on":
            state["mota"] = True
        elif value == "off":
            state["mota"] = False
        elif value in {"1", "2", "3", "4", "5"}:
            state["mota"] = True
            state["mota_level"] = int(value)

        await event.reply(
            f"🏋️ Mota: `{'ON' if state['mota'] else 'OFF'}` (`{state['mota_level']}/{MAX_MOTA_LEVEL}` = `{get_mota_multiplier(state['mota_level']):.1f}x`)"
        )

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.bass(?:\s+(on|off|[1-5]))?$",
        )
    )
    async def bass_handler(event):
        value = event.pattern_match.group(1)
        if value == "on":
            state["bass"] = True
        elif value == "off":
            state["bass"] = False
        elif value in {"1", "2", "3", "4", "5"}:
            state["bass"] = True
            state["bass_level"] = int(value)

        await event.reply(
            f"🔊 Deep Bass: `{'ON' if state['bass'] else 'OFF'}` (`{state['bass_level']}/{MAX_BASS_LEVEL}` = `{get_bass_multiplier(state['bass_level']):.1f}x`)"
        )

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.clarity(?:\s+(on|off|[1-5]))?$",
        )
    )
    async def clarity_handler(event):
        value = event.pattern_match.group(1)
        if value == "on":
            state["clarity"] = True
        elif value == "off":
            state["clarity"] = False
        elif value in {"1", "2", "3", "4", "5"}:
            state["clarity"] = True
            state["clarity_level"] = int(value)

        await event.reply(
            f"🎙 Clarity: `{'ON' if state['clarity'] else 'OFF'}` (`{state['clarity_level']}/{MAX_CLARITY_LEVEL}`)"
        )

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.presence(?:\s+(on|off|[1-5]))?$",
        )
    )
    async def presence_handler(event):
        value = event.pattern_match.group(1)
        if value == "on":
            state["presence"] = True
        elif value == "off":
            state["presence"] = False
        elif value in {"1", "2", "3", "4", "5"}:
            state["presence"] = True
            state["presence_level"] = int(value)

        await event.reply(
            f"✨ Presence: `{'ON' if state['presence'] else 'OFF'}` (`{state['presence_level']}/{MAX_PRESENCE_LEVEL}` = `{get_presence_multiplier(state['presence_level']):.1f}x`)"
        )

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.punch(?:\s+(on|off|[1-5]))?$",
        )
    )
    async def punch_handler(event):
        value = event.pattern_match.group(1)
        if value == "on":
            state["punch"] = True
        elif value == "off":
            state["punch"] = False
        elif value in {"1", "2", "3", "4", "5"}:
            state["punch"] = True
            state["punch_level"] = int(value)

        await event.reply(
            f"💥 Punch: `{'ON' if state['punch'] else 'OFF'}` (`{state['punch_level']}/{MAX_PUNCH_LEVEL}` = `{get_punch_multiplier(state['punch_level']):.1f}x`)"
        )

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.softsaturation(?:\s+(on|off|[1-5]))?$",
        )
    )
    async def softsaturation_handler(event):
        value = event.pattern_match.group(1)
        if value == "on":
            state["softsaturation"] = True
        elif value == "off":
            state["softsaturation"] = False
        elif value in {"1", "2", "3", "4", "5"}:
            state["softsaturation"] = True
            state["sat_level"] = int(value)

        await event.reply(
            f"🎚 SoftSaturation: `{'ON' if state['softsaturation'] else 'OFF'}` (`{state['sat_level']}/{MAX_SAT_LEVEL}`)"
        )

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.volume(?:\s+(\d+))?$",
        )
    )
    async def volume_handler(event):
        value = event.pattern_match.group(1)
        if not value:
            await event.reply(f"🔊 Current gain: `{state['volume']}%`")
            return

        volume = int(value)
        if not 0 <= volume <= MAX_VOLUME:
            await event.reply(f"Volume must be between 0 and {MAX_VOLUME}%.")
            return

        state["volume"] = volume
        await event.reply(f"✅ Gain updated: `{volume}%`")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.shrill(?:\s+(on|off))?$",
        )
    )
    async def shrill_handler(event):
        value = event.pattern_match.group(1)
        if value:
            state["shrill"] = value == "on"
        await event.reply(f"⚡ Shrill: `{'ON' if state['shrill'] else 'OFF'}`")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.robot(?:\s+(on|off))?$",
        )
    )
    async def robot_handler(event):
        value = event.pattern_match.group(1)
        if value:
            state["robot"] = value == "on"
        await event.reply(f"🤖 Robot: `{'ON' if state['robot'] else 'OFF'}`")

    @u_client.on(
        events.NewMessage(
            outgoing=True,
            pattern=r"^\.echo(?:\s+(on|off|1|2))?$",
        )
    )
    async def echo_handler(event):
        value = event.pattern_match.group(1)
        if value == "on":
            state["echo"] = True
        elif value == "off":
            state["echo"] = False
        elif value in {"1", "2"}:
            state["echo"] = True
            state["echo_level"] = int(value)

        echo_cfg = get_double_echo_config(state["echo_level"])
        await event.reply(
            f"🔁 Echo: `{'ON' if state['echo'] else 'OFF'}` (`{state['echo_level']}/{MAX_ECHO_LEVEL}` — {echo_cfg['label']})"
        )


# ==========================================
# START / STOP USERBOT FROM SESSION
# ==========================================

async def start_userbot_from_session(session_str: str) -> tuple[bool, str]:
    global user_client, calls

    session_str = (session_str or "").strip()
    if not session_str:
        return False, "Empty session string."

    async with user_lock:
        state["active"] = False
        state["ss_active"] = False
        state["mic2"] = False
        state["mic3"] = False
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
                    return False, "Session is not authorized or has expired."

                u_calls = PyTgCalls(u_client)
                await attach_user_handlers(u_client, u_calls)
                await maybe_await(u_calls.start())

                save_session_string(session_str)
                user_client = u_client
                calls = u_calls

                me = await u_client.get_me()
                name = getattr(me, "first_name", None) or getattr(me, "username", None) or "User"
                return True, f"Logged in as **{name}** (`{me.id}`)"
            except Exception as err:
                try:
                    await u_client.disconnect()
                except Exception:
                    pass
                log.exception("Failed to start userbot")
                return False, str(err)

        # Reuse existing connected client & PyTgCalls instance without tearing down WebRTC engine
        try:
            if not user_client.is_connected():
                await user_client.connect()
            if not await user_client.is_user_authorized():
                return False, "Session is not authorized or has expired."
            if calls is None:
                calls = PyTgCalls(user_client)
                await attach_user_handlers(user_client, calls)
                await maybe_await(calls.start())

            save_session_string(session_str)
            me = await user_client.get_me()
            name = getattr(me, "first_name", None) or getattr(me, "username", None) or "User"
            return True, f"Logged in as **{name}** (`{me.id}`)"
        except Exception as err:
            log.exception("Failed to reuse userbot session")
            return False, str(err)


# ==========================================
# LOGIN BOT HANDLERS
# ==========================================

@bot.on(events.NewMessage(pattern=r"^/start$"))
async def bot_start_handler(event):
    saved = load_saved_session()
    status = "✅ Saved session found" if saved else "⚪ No saved session"
    await event.reply(
        "👋 **VC Relay Session Login Bot**\n\n"
        f"Status: {status}\n\n"
        "Commands:\n"
        "• `/login` — Phone number + OTP se naya StringSession banayein\n"
        "• `/session <string>` — Direct StringSession se login karein\n"
        "• `/status` — Current userbot status dekhein"
    )


@bot.on(events.NewMessage(pattern=r"^/status$"))
async def bot_status_handler(event):
    running = user_client is not None and user_client.is_connected()
    await event.reply(
        f"📡 Userbot Connected: `{'YES' if running else 'NO'}`\n"
        f"🎙 Relay Active: `{'YES' if state['active'] else 'NO'}`\n"
        f"🚪 Noise Gate: `{'ON' if state['noise_gate'] else 'OFF'}` (`{state['gate_rms']:.0f}` RMS)\n"
        f"🎛 Mic2: `{'ON' if state['mic2'] else 'OFF'}` (1kHz `{MIC2_PRESET['mid_1khz_eq_db']:+.1f}dB` • 8kHz `{MIC2_PRESET['treble_8khz_eq_db']:+.1f}dB` • Loud `{MIC2_PRESET['loudness_mult']:.1f}x` • Punch `{MIC2_PRESET['punch_mult']:.1f}x` • Boost `{MIC2_PRESET['boost_mult']:.1f}x`)\n"
        f"🎛 Mic3 (10 DJ TABAHI • {state['mic3_loud']:.1f}x • Boost {state['mic3_boost']:.1f}x): `{'ON' if state['mic3'] else 'OFF'}`\n"
        f"🎚 Limiter2: `{'ON' if MIC2_PRESET['compressor_limiter'] else 'OFF'}` • Limiter3: `{'ON' if MIC3_PRESET['limiter'] else 'OFF'}`\n"
        f"📺 Screen Share: `{'ON' if state['ss_active'] else 'OFF'}`\n"
        f"💾 Session File: `{SESSION_FILE}`"
    )


@bot.on(events.NewMessage(pattern=r"^/session(?:\s+(.+))?$"))
async def bot_session_handler(event):
    sess = (event.pattern_match.group(1) or "").strip()
    if not sess:
        await event.reply("Usage: `/session <StringSession>`")
        return

    msg = await event.reply("⏳ Starting userbot with provided session...")
    ok, info = await start_userbot_from_session(sess)
    if ok:
        await msg.edit(f"✅ **Session Active & Saved**\n\n{info}")
    else:
        await msg.edit(f"❌ **Session Failed**\n\n`{info}`")


@bot.on(events.NewMessage(pattern=r"^/login$"))
async def bot_login_handler(event):
    chat_id = event.chat_id
    login_states[chat_id] = {"step": "phone"}
    await event.reply(
        "📱 Apna phone number bhejein (country code ke saath, jaise `+919876543210`):"
    )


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
            flow["client"] = temp_client
            flow["phone"] = text
            flow["phone_code_hash"] = sent.phone_code_hash
            flow["step"] = "code"
            await event.reply("🔑 OTP code bhejein:")
        except Exception as err:
            try:
                await temp_client.disconnect()
            except Exception:
                pass
            login_states.pop(chat_id, None)
            await event.reply(f"❌ OTP bhejne mein error: `{err}`")

    elif step == "code":
        temp_client: TelegramClient = flow["client"]
        phone = flow["phone"]
        phone_code_hash = flow["phone_code_hash"]
        code = text.replace(" ", "")

        try:
            await temp_client.sign_in(phone=phone, code=code, phone_code_hash=phone_code_hash)
        except SessionPasswordNeededError:
            flow["step"] = "password"
            await event.reply("🔐 2FA Password bhejein:")
            return
        except PhoneCodeInvalidError:
            await event.reply("❌ Galat OTP code. Dobara try karein ya `/login` bhejein.")
            return
        except Exception as err:
            try:
                await temp_client.disconnect()
            except Exception:
                pass
            login_states.pop(chat_id, None)
            await event.reply(f"❌ Login error: `{err}`")
            return

        await _finalize_bot_login(event, chat_id, temp_client)

    elif step == "password":
        temp_client: TelegramClient = flow["client"]
        try:
            await temp_client.sign_in(password=text)
        except Exception as err:
            try:
                await temp_client.disconnect()
            except Exception:
                pass
            login_states.pop(chat_id, None)
            await event.reply(f"❌ Password error: `{err}`")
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
    msg = await event.reply("⏳ Session ban gaya. Userbot start kar raha hoon...")
    ok, info = await start_userbot_from_session(session_str)
    if ok:
        await msg.edit(
            f"✅ **Login Successful!**\n\n"
            f"{info}\n"
            f"💾 Saved to `{SESSION_FILE}`"
        )
    else:
        await msg.edit(
            f"⚠️ Session ban gaya (`{SESSION_FILE}` mein saved), lekin userbot start nahi ho saka:\n`{info}`"
        )


# ==========================================
# MAIN ENTRYPOINT
# ==========================================

async def main():
    setup_ffmpeg_binaries()
    await bot.start(bot_token=BOT_TOKEN)
    log.info("Login bot started.")

    saved_session = load_saved_session()
    if saved_session:
        ok, info = await start_userbot_from_session(saved_session)
        if ok:
            log.info("Auto-started userbot from saved session: %s", info)
        else:
            log.warning("Saved session could not auto-start: %s", info)
    else:
        log.info("No saved session found. Use /login or /session in bot.")

    await bot.run_until_disconnected()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("Stopped by user.")
