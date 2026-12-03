"""Voiceover synthesis.

synthesize_all() is the single swappable entry point for voiceover.
Two providers sit behind it:

  - edge-tts (free, no key): every Arabic voice Microsoft exposes.
    Egyptian: ar-EG-SalmaNeural (female), ar-EG-ShakirNeural (male).
  - Gemini TTS (paid slot, UNTESTED until a key is filled in):
    voice ids are passed as "gemini:<VoiceName>" and the voice list
    lives in config.yaml engines.voice.gemini_tts.voices.
    With an empty api_key - or any Gemini failure - it falls back
    SILENTLY to the default Egyptian edge-tts voice and keeps working.

The output contract: one audio file per scene plus the real measured
duration written back onto each scene dict.
"""

import asyncio
import base64
import json
import os
import subprocess
import time

import edge_tts

from .voices import DEFAULT_VOICE, resolve_edge_voice

# backwards-compatible export for older callers
VOICES = {
    "female": "ar-EG-SalmaNeural",
    "male": "ar-EG-ShakirNeural",
}


def probe_duration(path):
    """Real media duration in seconds, via ffprobe."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "json", path],
        capture_output=True, text=True, check=True,
    )
    return float(json.loads(out.stdout)["format"]["duration"])


# ---------------------------------------------------------------- edge-tts

def _synthesize_edge(text, voice_id, out_path, retries=3):
    """Returns the word timings (WordBoundary events) for captions."""
    voice = resolve_edge_voice(voice_id)
    words = []

    async def _run():
        words.clear()
        audio = bytearray()
        tts = edge_tts.Communicate(text, voice, rate="+10%",
                                   boundary="WordBoundary")
        async for chunk in tts.stream():
            if chunk["type"] == "audio":
                audio.extend(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({"text": chunk["text"],
                              "offset": chunk["offset"] / 1e7,
                              "duration": chunk["duration"] / 1e7})
        if not audio:
            raise RuntimeError("edge-tts returned no audio")
        with open(out_path, "wb") as f:
            f.write(bytes(audio))

    last = None
    for attempt in range(retries):
        try:
            asyncio.run(_run())
            return words
        except Exception as exc:  # edge-tts rate limits are transient
            last = exc
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"voiceover failed after {retries} tries: {last}")


# ---------------------------------------------------------------- Gemini TTS
# FUTURE paid engine. The code path is complete but UNTESTED: it only
# runs once someone fills engines.voice.gemini_tts.api_key in
# config.yaml. Until then every "gemini:" voice falls back to edge-tts.

def _synthesize_gemini(text, voice_name, out_path, config):
    """Call Gemini TTS over REST. Raises on any problem; the caller
    falls back to edge-tts. Never called with an empty key."""
    import urllib.request

    g = (config.get("engines", {}).get("voice", {})
         .get("gemini_tts", {}))
    key = (g.get("api_key") or "").strip()
    if not key:
        raise RuntimeError("Gemini api_key is empty")
    model = g.get("model", "gemini-2.5-flash-preview-tts")
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{model}:generateContent?key={key}")
    payload = {
        "contents": [{"parts": [{"text":
            "اقرأ النص ده باللهجة المصرية الطبيعية كإعلان تسويقي: "
            + text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig":
                                             {"voiceName": voice_name}}},
        },
    }
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    part = data["candidates"][0]["content"]["parts"][0]["inlineData"]
    raw = base64.b64decode(part["data"])
    mime = part.get("mimeType", "")
    if "wav" in mime:
        with open(out_path, "wb") as f:
            f.write(raw)
    else:
        # raw PCM (audio/L16, 24kHz mono) -> wrap in a WAV header
        import wave
        with wave.open(out_path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            w.writeframes(raw)


# ---------------------------------------------------------------- entry point

def _pick_engine(voice_id, config):
    """Which provider should serve this voice id?"""
    if voice_id and voice_id.startswith("gemini:"):
        return "gemini", voice_id.split(":", 1)[1]
    vcfg = config.get("engines", {}).get("voice", {}) if config else {}
    if vcfg.get("active") == "gemini-tts":
        voices = vcfg.get("gemini_tts", {}).get("voices", [])
        return "gemini", voices[0] if voices else "Puck"
    return "edge", voice_id


def synthesize_all(scenes, voice_id, work_dir, config=None):
    """One audio file per scene; writes scene['audio'] and
    scene['duration']. Gemini voices with no key fall back silently
    to the default Egyptian edge-tts voice."""
    os.makedirs(work_dir, exist_ok=True)
    engine, voice = _pick_engine(voice_id or DEFAULT_VOICE, config)
    for i, scene in enumerate(scenes):
        out_path = os.path.join(work_dir, f"vo_{i:02d}.mp3")
        scene["words"] = []
        if engine == "gemini":
            try:
                _synthesize_gemini(scene["voiceover"], voice, out_path,
                                   config)
            except Exception:
                # silent fallback: no key, or Gemini unreachable
                scene["words"] = _synthesize_edge(
                    scene["voiceover"], DEFAULT_VOICE, out_path)
        else:
            scene["words"] = _synthesize_edge(scene["voiceover"], voice,
                                              out_path)
        scene["audio"] = out_path
        scene["duration"] = probe_duration(out_path) + 0.35
    return scenes
