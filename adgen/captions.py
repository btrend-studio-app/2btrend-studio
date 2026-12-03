"""Arabic captions + hashtags for every output (video or design).

Template-driven in v1 - same swappable pattern as the script engine:
if a paid LLM is ever wired up, replace make_caption()'s internals.
"""

FIXED_TAGS = ["#2BTREND", "#تسويق", "#اعلانات", "#مصر"]

_HOOKS = {
    "video": [
        "شوف {name} بعينيك 👀",
        "{name} وصل أخيراً ✨",
        "لو لسه ما جربتش {name}، فاتك كتير 👇",
    ],
    "design": [
        "{name} ✨",
        "جديدنا: {name}",
        "{name} مستنيك 👇",
    ],
}

_CTA = "للطلب والاستفسار ابعتلنا رسالة 📩"


def _tagify(text):
    """Turn free Arabic text into a hashtag token."""
    return "#" + "".join(text.split()).replace("-", "_")


def make_caption(name, brief="", kind="video"):
    """Returns {"caption": ..., "hashtags": ...}."""
    name = (name or "").strip()
    brief = (brief or "").strip()
    hooks = _HOOKS.get(kind, _HOOKS["video"])
    hook = hooks[len(name) % len(hooks)].format(name=name)

    lines = [hook]
    if brief:
        lines.append(brief if len(brief) <= 120 else brief[:117] + "...")
    lines.append(_CTA)

    tags = [_tagify(name)]
    for w in brief.split()[:2]:
        t = _tagify(w)
        if t not in tags:
            tags.append(t)
    tags += FIXED_TAGS
    return {"caption": "\n".join(lines), "hashtags": " ".join(tags)}
