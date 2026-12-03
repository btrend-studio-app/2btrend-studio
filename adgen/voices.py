"""Voice catalog for the picker.

Lists every Arabic voice edge-tts exposes, with country and gender,
Egyptian voices first. The Gemini TTS voices come from config.yaml
(engines.voice.gemini_tts.voices) and only WORK when an API key is
filled in; picking one without a key silently falls back to the
default Egyptian edge-tts voice (see adgen/voiceover.py).
"""

# (voice id, ISO country, display name, gender)
# Ordered: Egypt first, then the rest alphabetically by Arabic country name.
EDGE_ARABIC_VOICES = [
    ("ar-EG-SalmaNeural",  "EG", "سلمى",   "female"),
    ("ar-EG-ShakirNeural", "EG", "شاكر",   "male"),
    ("ar-JO-SanaNeural",   "JO", "سناء",   "female"),
    ("ar-JO-TaimNeural",   "JO", "تيم",    "male"),
    ("ar-DZ-AminaNeural",  "DZ", "أمينة",  "female"),
    ("ar-DZ-IsmaelNeural", "DZ", "إسماعيل", "male"),
    ("ar-SA-ZariyahNeural","SA", "زارية",  "female"),
    ("ar-SA-HamedNeural",  "SA", "حامد",   "male"),
    ("ar-SY-AmanyNeural",  "SY", "أماني",  "female"),
    ("ar-SY-LaithNeural",  "SY", "ليث",    "male"),
    ("ar-IQ-RanaNeural",   "IQ", "رنا",    "female"),
    ("ar-IQ-BasselNeural", "IQ", "باسل",   "male"),
    ("ar-TN-ReemNeural",   "TN", "ريم",    "female"),
    ("ar-TN-HediNeural",   "TN", "هادي",   "male"),
    ("ar-AE-FatimaNeural", "AE", "فاطمة",  "female"),
    ("ar-AE-HamdanNeural", "AE", "حمدان",  "male"),
    ("ar-QA-AmalNeural",   "QA", "أمل",    "female"),
    ("ar-QA-MoazNeural",   "QA", "معاذ",   "male"),
    ("ar-KW-NouraNeural",  "KW", "نورة",   "female"),
    ("ar-KW-FahedNeural",  "KW", "فهد",    "male"),
    ("ar-LB-LaylaNeural",  "LB", "ليلى",   "female"),
    ("ar-LB-RamiNeural",   "LB", "رامي",   "male"),
    ("ar-LY-ImanNeural",   "LY", "إيمان",  "female"),
    ("ar-LY-OmarNeural",   "LY", "عمر",    "male"),
    ("ar-MA-MounaNeural",  "MA", "منى",    "female"),
    ("ar-MA-JamalNeural",  "MA", "جمال",   "male"),
    ("ar-OM-AyshaNeural",  "OM", "عائشة",  "female"),
    ("ar-OM-AbdullahNeural","OM", "عبدالله","male"),
    ("ar-BH-LailaNeural",  "BH", "ليلى",   "female"),
    ("ar-BH-AliNeural",    "BH", "علي",    "male"),
    ("ar-YE-MaryamNeural", "YE", "مريم",   "female"),
    ("ar-YE-SalehNeural",  "YE", "صالح",   "male"),
]

COUNTRIES_AR = {
    "EG": "مصر", "JO": "الأردن", "DZ": "الجزائر", "SA": "السعودية",
    "SY": "سوريا", "IQ": "العراق", "TN": "تونس", "AE": "الإمارات",
    "QA": "قطر", "KW": "الكويت", "LB": "لبنان", "LY": "ليبيا",
    "MA": "المغرب", "OM": "عُمان", "BH": "البحرين", "YE": "اليمن",
}

GENDER_AR = {"female": "ست", "male": "راجل"}

DEFAULT_VOICE = "ar-EG-SalmaNeural"
ALIASES = {"female": "ar-EG-SalmaNeural", "male": "ar-EG-ShakirNeural"}

_EDGE_IDS = {v[0] for v in EDGE_ARABIC_VOICES}


def list_edge_voices():
    """Picker entries: id, Arabic label, country, gender, egyptian flag."""
    out = []
    for vid, cc, name, gender in EDGE_ARABIC_VOICES:
        out.append({
            "id": vid,
            "label": f"{name} - {COUNTRIES_AR[cc]} ({GENDER_AR[gender]})",
            "country": COUNTRIES_AR[cc],
            "gender": gender,
            "egyptian": cc == "EG",
        })
    return out


def list_gemini_voices(config):
    """Gemini TTS entries from config; ids are prefixed 'gemini:'."""
    g = (config.get("engines", {}).get("voice", {})
         .get("gemini_tts", {}))
    return [{"id": f"gemini:{v}", "label": f"{v} (Gemini - يحتاج مفتاح)",
             "engine": "gemini"}
            for v in g.get("voices", [])]


def resolve_edge_voice(voice_id):
    """Map an alias or any catalog/unknown id to a valid edge-tts voice."""
    voice_id = ALIASES.get(voice_id, voice_id)
    if voice_id in _EDGE_IDS:
        return voice_id
    return DEFAULT_VOICE
