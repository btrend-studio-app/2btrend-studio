"""Burned-in captions (ASS subtitles) from edge-tts word timings.

The voiceover step records a WordBoundary per spoken word; here we
group words into readable 2-3 word chunks and write one .ass file
per scene (times are scene-relative). libass shapes Arabic and
handles RTL itself - no manual reshaping needed or wanted.
"""


def words_to_groups(words, max_words=3, max_dur=2.2):
    groups, cur, start, end = [], [], 0.0, 0.0
    for w in words:
        if not cur:
            start = w["offset"]
        cur.append(w["text"])
        end = w["offset"] + w["duration"]
        if len(cur) >= max_words or (end - start) >= max_dur:
            groups.append((start, end + 0.12, " ".join(cur)))
            cur = []
    if cur:
        groups.append((start, end + 0.12, " ".join(cur)))
    return groups


def _ts(seconds):
    cs = int(round((seconds % 1) * 100))
    s = int(seconds)
    return f"{s // 3600}:{(s % 3600) // 60:02d}:{s % 60:02d}.{cs:02d}"


def write_scene_ass(words, width, height, out_path):
    """One ASS file covering a single scene. Returns None if there is
    nothing to show (missing word timings must never break a render)."""
    groups = words_to_groups(words or [])
    if not groups:
        return None
    font_size = max(42, width // 16)
    margin_v = int(height * 0.10)
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {width}\nPlayResY: {height}\n"
        "WrapStyle: 2\nScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, "
        "SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, "
        "MarginV, Encoding\n"
        f"Style: Cap,Noto Sans Arabic,{font_size},&H00FFFFFF,"
        "&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,"
        f"1,{max(2, font_size // 16)},0,2,30,30,{margin_v},1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, "
        "MarginV, Effect, Text\n"
    )
    events = "".join(
        f"Dialogue: 0,{_ts(a)},{_ts(b)},Cap,,0,0,0,,{text}\n"
        for a, b, text in groups
    )
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(header + events)
    return out_path
