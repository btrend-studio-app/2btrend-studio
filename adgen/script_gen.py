"""Ad script generation.

generate_script() is THE single swappable entry point for script
writing. v1 uses a local template engine (free, offline).

To switch to Gemini later:
  1. Fill engines.script.gemini.api_key in config.yaml
  2. Set engines.script.active to "gemini"
  3. Implement generate_script_gemini() below.
Nothing else in the pipeline changes - every caller goes through
generate_script() and receives the same scene structure:

    [
      {"index": 0, "role": "hook",
       "voiceover": "...",   # full sentence(s) the voice reads
       "phrase": "..."},     # short on-screen phrase (2-4 words)
      ...
    ]
"""

SCENE_COUNT = 6

# Egyptian colloquial ad copy - the way a Cairo ad READS OUT LOUD.
# The Egyptian-ness lives HERE, in the script, so any voice (edge-tts
# or a future paid one) reads it as Egyptian, never Fusha. Rules:
# short and punchy, one idea per scene, no MSA constructions.
def _templates(name, brief):
    brief = (brief or "").strip()
    if len(brief) > 45:
        brief = brief[:42].rstrip() + "..."
    intro = (
        f"{name}: {brief}"
        if brief
        else f"{name} ده مش أي منتج، ده اللي كنت مستنيه."
    )
    return [
        {
            "role": "hook",
            "voiceover": f"{name} وصل، وكله بيتكلم عنه!",
            "phrase": "كله بيتكلم عنه",
        },
        {
            "role": "intro",
            "voiceover": intro,
            "phrase": "إيه حكايته؟",
        },
        {
            "role": "benefit_1",
            "voiceover": "جربه مرة واحدة وهتحس بالفرق على طول.",
            "phrase": "الفرق من أول مرة",
        },
        {
            "role": "benefit_2",
            "voiceover": "وكمان سعره على قد الإيد، مش هتدفع كتير.",
            "phrase": "سعر على قد الإيد",
        },
        {
            "role": "proof",
            "voiceover": "خلي بالك: اللي جربه رجع يشتريه تاني، كده ببساطة.",
            "phrase": "بيجربوه ويرجعوا تاني",
        },
        {
            "role": "cta",
            "voiceover": f"عايزه؟ اطلب {name} دلوقتي قبل ما يخلص.",
            "phrase": "اطلبه دلوقتي",
        },
    ]


def generate_script(product_name, brief="", config=None, scene_count=SCENE_COUNT):
    """Single entry point. Returns a list of scene dicts."""
    engine = "template"
    if config:
        engine = config.get("engines", {}).get("script", {}).get("active", "template")
    if engine == "gemini":
        return generate_script_gemini(product_name, brief, config, scene_count)
    return generate_script_template(product_name, brief, scene_count)


def generate_script_template(product_name, brief="", scene_count=SCENE_COUNT):
    """Free, offline template engine. Used in v1."""
    scenes = _templates(product_name.strip(), brief)
    out = []
    for i, sc in enumerate(scenes[:scene_count]):
        out.append({"index": i, "role": sc["role"],
                    "voiceover": sc["voiceover"], "phrase": sc["phrase"]})
    return out


def generate_script_gemini(product_name, brief="", config=None, scene_count=SCENE_COUNT):
    """FUTURE paid engine. Intentionally not implemented in v1.

    Wire it up like this when ready:
      - read config["engines"]["script"]["gemini"]["api_key"]
      - call the Gemini API with a prompt that returns the same
        scene structure documented at the top of this file
      - return that structure
    """
    raise NotImplementedError(
        "Gemini script engine is an empty slot in v1. "
        "Fill engines.script.gemini in config.yaml and implement "
        "adgen.script_gen.generate_script_gemini()."
    )
