"""Disk cache for spoken lines, so a rehearsed demo replays instantly and costs no voice credits."""
import hashlib
from pathlib import Path

DIR = Path(__file__).resolve().parent.parent / "data" / "tts_cache"


def _path(persona_id: str, mood: str, text: str) -> Path:
    return DIR / (hashlib.sha256(f"{persona_id}|{mood}|{text}".encode()).hexdigest()[:40] + ".bin")


def get(persona_id: str, mood: str, text: str) -> tuple[bytes, str] | None:
    """(audio, media_type) or None."""
    f = _path(persona_id, mood, text)
    try:
        raw = f.read_bytes()
    except OSError:
        return None
    mt, _, audio = raw.partition(b"\n")
    return audio, mt.decode()


def put(persona_id: str, mood: str, text: str, audio: bytes, media_type: str) -> None:
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        _path(persona_id, mood, text).write_bytes(media_type.encode() + b"\n" + audio)
    except OSError:
        pass
