"""Scans, photos, screenshots and audio.

Order of preference for each file:
  1. a reviewed transcription whose SHA-256 matches the exact file (app/ingest/reviewed.json)
  2. local OCR (Tesseract on a 300 dpi render) for images and image-only PDF pages, or local speech recognition
     (faster-whisper) for audio, when those tools are installed
  3. otherwise the file is recorded as unreadable, and answers that depend on it say so (Manual 2.8)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from .documents import Unit

REVIEWED_PATH = Path(__file__).with_name("reviewed.json")


@lru_cache(maxsize=1)
def reviewed() -> dict:
    return json.loads(REVIEWED_PATH.read_text(encoding="utf-8"))


def reviewed_for(sha: str) -> dict | None:
    return reviewed()["transcriptions"].get(sha)


def tesseract_available() -> bool:
    return shutil.which("tesseract") is not None


def ocr_image(path: Path) -> str:
    if not tesseract_available():
        return ""
    out = subprocess.run(["tesseract", str(path), "stdout", "--psm", "6"], capture_output=True, text=True, timeout=60)
    return out.stdout if out.returncode == 0 else ""


def ocr_pdf(path: Path) -> list[str]:
    if not tesseract_available():
        return []
    import pypdfium2 as pdfium
    texts = []
    pdf = pdfium.PdfDocument(str(path))
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(len(pdf)):
            img = pdf[i].render(scale=300 / 72).to_pil()
            p = Path(tmp) / f"p{i}.png"
            img.save(p)
            texts.append(fix_rupees(ocr_image(p)))
    return texts


def ocr_quality(text: str) -> float:
    """Share of tokens that look like real words (3+ letters with a vowel). Line noise on a fax produces many
    one- and two-letter fragments, so it scores low even when Tesseract returns plenty of characters."""
    toks = text.split()
    if len(toks) < 8:
        return 0.0
    good = 0
    for t in toks:
        w = t.strip(".,;:()'\"!?-")
        if (len(w) >= 3 and w.isalpha() and any(v in w.lower() for v in "aeiouy")) or re.fullmatch(r"[\d,.:/₹%-]+", w):
            good += 1
    return good / len(toks)


RUPEE_FIX = re.compile(r"\b(to|above|of|upto|exceeds?|below|limit)\s+[27%z?]\s?(\d{1,2},\d{2},\d{3}|\d{1,3},\d{3})\b", re.I)


def fix_rupees(text: str) -> str:
    """Tesseract reads the ₹ glyph as 2, 7 or %. Restore it where an amount follows a limit word."""
    return RUPEE_FIX.sub(lambda m: f"{m.group(1)} ₹{m.group(2)}", text)


AMOUNT_RE = re.compile(r"(?:₹|Rs\.?)\s?(\d{1,2}(?:,\d{2})*,\d{3}|\d+)")


def amounts(text: str) -> set[str]:
    return {a.replace(",", "") for a in AMOUNT_RE.findall(text or "")}


def _pcm16k(path: Path):
    """Decode a PCM WAV with the stdlib (no ffmpeg/PyAV) into mono float32 at 16 kHz, as Whisper expects."""
    import wave

    import numpy as np
    with wave.open(str(path)) as w:
        ch, width, rate, frames = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.readframes(w.getnframes())
    if width != 2:
        raise ValueError("only 16-bit PCM WAV is supported")
    audio = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1:
        audio = audio.reshape(-1, ch).mean(axis=1)
    if rate != 16000:
        n = int(len(audio) * 16000 / rate)
        audio = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio).astype(np.float32)
    return audio


def transcribe_audio(path: Path) -> list[Unit]:
    try:
        from faster_whisper import WhisperModel   # optional dependency
    except Exception:
        return []
    model = WhisperModel("base.en", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(_pcm16k(path), beam_size=5, vad_filter=True, language="en")
    return [Unit(f"recording {int(s.start // 60):02d}:{int(s.start % 60):02d}", s.text.strip()) for s in segments]


def units_from_reviewed(entry: dict) -> list[Unit]:
    return [Unit(u["locator"], u["text"], None) for u in entry.get("units", [])]
