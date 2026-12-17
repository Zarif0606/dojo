"""ElevenLabs voices: the most human-sounding option, used first when ELEVENLABS_API_KEY is set.

Built for the free plan (about 10K characters a month): a monthly character cap keeps it from running dry, lines are cached on
disk by app/tts_cache.py so replaying a rehearsed demo costs nothing, and any failure falls back to Azure, then Kokoro, then the browser.
"""
import os
import re
import threading
from datetime import date

import httpx

KEY = os.getenv("ELEVENLABS_API_KEY", "").strip()
ENABLED = bool(KEY)
MODEL = os.getenv("ELEVENLABS_MODEL", "eleven_flash_v2_5")  # eleven_multilingual_v2 sounds richer but costs twice the credits
MONTHLY_CAP = int(os.getenv("ELEVENLABS_MONTHLY_CHAR_CAP", "9000"))  # free plan is ~10K; leave a margin

# Premade ElevenLabs voices (available on the free plan). (gender, age band) -> voice ids. Override with ELEVENLABS_VOICES_<F|M>_<YOUNG|OLD>.
VOICES = {
    ("f", "young"): ["EXAVITQu4vr4xnSDxMGB", "21m00Tcm4TlvDq8ikWAM", "MF3mGyEYCl7XYWbV9V6O"],  # Bella, Rachel, Elli
    ("f", "old"): ["21m00Tcm4TlvDq8ikWAM", "AZnzlk1XvdvUeBnXmlld"],  # Rachel, Domi
    ("m", "young"): ["TxGEqnHWrfWFTfGW9XjX", "ErXwobaYiN019PkySvjV", "yoZ06aMxZJJ28mfd3POQ"],  # Josh, Antoni, Sam
    ("m", "old"): ["pNInz6obpgDQGcFmaJgB", "VR6AewLTigWG4xSOukaG"],  # Adam, Arnold
}
# mood -> (stability, style). Lower stability = more expressive and less even.
MOOD = {"neutral": (0.45, 0.15), "interested": (0.40, 0.30), "happy": (0.35, 0.40), "skeptical": (0.40, 0.25),
        "annoyed": (0.30, 0.45), "confused": (0.35, 0.25), "thinking": (0.50, 0.10)}

_lock = threading.Lock()
_month = ""
chars_used = 0


class ElevenTTSError(RuntimeError):
    pass


def _h(s: str) -> int:
    h = 7
    for c in s:
        h = (h * 31 + ord(c)) & 0xFFFFFFFF
    return h


def voice_for(p: dict) -> str:
    g = "f" if p.get("gender") == "f" else "m"
    band = "old" if p.get("age", 40) >= 58 else "young"
    custom = [v.strip() for v in os.getenv(f"ELEVENLABS_VOICES_{g}_{band}".upper(), "").split(",") if v.strip()]
    pool = custom or VOICES[(g, band)]
    return pool[_h(p["id"]) % len(pool)]


def _count(n: int) -> None:
    global _month, chars_used
    with _lock:
        m = date.today().strftime("%Y-%m")
        if m != _month:
            _month, chars_used = m, 0
        if chars_used + n > MONTHLY_CAP:
            raise ElevenTTSError("The ElevenLabs allowance is used up for this month.")
        chars_used += n


def speak(p: dict, text: str, mood: str = "neutral") -> bytes:
    text = re.sub(r"\s+", " ", text).strip()[:900]
    if not text:
        raise ElevenTTSError("Nothing to say.")
    _count(len(text))
    stability, style = MOOD.get(mood, MOOD["neutral"])
    try:
        r = httpx.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice_for(p)}", timeout=20,
                       params={"output_format": "mp3_44100_64"}, headers={"xi-api-key": KEY},
                       json={"text": text, "model_id": MODEL,
                             "voice_settings": {"stability": stability, "similarity_boost": 0.75, "style": style, "use_speaker_boost": True}})
    except httpx.HTTPError as e:
        raise ElevenTTSError(f"ElevenLabs unreachable: {e}")
    if r.status_code != 200:
        raise ElevenTTSError(f"ElevenLabs error {r.status_code}")
    return r.content
