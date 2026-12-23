"""Speech in, speech out. Everything in between is the same agent that handles text."""

import io
import re
import wave

from groq import AsyncGroq
from piper_tts import PiperVoice

from helpdesk.config import settings

_groq = AsyncGroq(api_key=settings.groq_api_key, max_retries=2, timeout=30)
_voice = PiperVoice.load(f"{settings.model_dir}/piper/{settings.piper_voice}.onnx")

_DIGITS = {
    "zero": "0", "oh": "0", "o": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
}
_DIGIT = rf"(\d|{'|'.join(_DIGITS)})"
_SPOKEN_ID = re.compile(rf"\bE[\s.,-]*{_DIGIT}[\s.,-]*{_DIGIT}[\s.,-]*{_DIGIT}\b", re.I)


def fix_employee_ids(text: str) -> str:
    """Turn "E one oh two", "E-102" and "e 1 0 2" into E102."""
    return _SPOKEN_ID.sub(lambda m: "E" + "".join(_DIGITS.get(g.lower(), g) for g in m.groups()), text)


async def transcribe(audio: bytes, filename: str) -> str:
    """Return the transcript, or an empty string if nobody spoke."""
    result = await _groq.audio.transcriptions.create(
        model=settings.stt_model,
        file=(filename, audio),
        language="en",
        temperature=0,
        response_format="verbose_json",
        prompt="An employee asks the HR and IT helpdesk a question. Employee IDs look like E102.",
    )
    # Whisper invents words for silent clips, so drop segments it thinks contain no speech.
    segments = [s if isinstance(s, dict) else s.model_dump() for s in result.segments or []]
    spoken = [s["text"] for s in segments if s["no_speech_prob"] < 0.6]
    return fix_employee_ids("".join(spoken).strip())


def speakable(text: str) -> str:
    """Strip what only makes sense on screen and spell out employee IDs."""
    text = re.sub(r"\s*\[[A-Z]+-\d+\]", "", text)
    text = re.sub(r"\[REDACTED (\w+)\]", lambda m: f"hidden {m.group(1).lower()}", text)
    text = re.sub(r"\bE(\d)(\d)(\d)\b", r"E \1 \2 \3", text)
    text = re.sub(r"[*_#`]|^\s*[-\u2022]\s+", "", text, flags=re.M)
    return text.replace("INR", "rupees").strip()


def synthesize(text: str) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        _voice.synthesize_wav(speakable(text), wav)
    return buffer.getvalue()
