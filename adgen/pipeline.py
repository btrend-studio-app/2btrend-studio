"""End-to-end pipeline: name + brief + photos -> finished MP4 ad(s).

One run can emit several aspect variants (16:9, 1:1, 9:16). The
script and voiceover are generated once; only the picture is
re-rendered per aspect, so the text bar, captions and logo are
composed natively for each frame and nothing is ever cropped.
"""

import os
import time

from . import (assemble, captions as captions_mod, music,
               scenes as scene_mod, script_gen, subtitles, text_overlay,
               voiceover)
from .brand import get_brand
from .config import load_config

ASPECTS = ("wide", "square", "vertical")


def _size_for(config, aspect):
    v = config["video"]
    s = v.get(aspect) or v["wide"]
    return s["width"], s["height"]


def make_ad(product_name, brief, photos, aspects=None, voice=None,
            mood=None, captions=None, output_path=None, work_root=None,
            config=None, progress_cb=None):
    """Build the ad. Returns (results, stats).

    results: [{"aspect", "path", "size_mb", "duration_s"}] - one per
    requested aspect. stats carries shared info plus the caption block.
    """
    config = config or load_config()
    brand = get_brand()
    cb = progress_cb or (lambda msg: None)

    aspects = [a for a in (aspects or [brand["default_aspect"]])
               if a in ASPECTS] or ["wide"]
    voice = voice or brand["default_voice"]
    mood = mood or brand["default_mood"]
    if captions is None:
        captions = config["video"].get("captions", True)
    fps = config["video"]["fps"]

    stamp = time.strftime("%Y%m%d-%H%M%S")
    work_dir = os.path.join(
        work_root or os.path.join(config["_root"], "outputs"),
        f"job-{stamp}")
    os.makedirs(work_dir, exist_ok=True)

    # 1. script + 2. voiceover (shared by every aspect variant)
    cb("writing the script")
    scenes = script_gen.generate_script(product_name, brief, config)
    cb("recording the voiceover")
    scenes = voiceover.synthesize_all(scenes, voice, work_dir, config)
    total = sum(sc["duration"] for sc in scenes)

    # shared audio: voiceover track + ducked music bed
    cb("mixing the music")
    bed = music.get_music_bed(config, mood)
    vo_track = os.path.join(work_dir, "vo_track.wav")
    assemble.build_voiceover_track(scenes, vo_track, work_dir)
    mix = os.path.join(work_dir, "mix.wav")
    assemble.mix_audio(vo_track, bed, total, mix)

    logo_png = text_overlay.get_logo(config)

    results = []
    for aspect in aspects:
        width, height = _size_for(config, aspect)
        a_dir = os.path.join(work_dir, aspect)
        os.makedirs(a_dir, exist_ok=True)

        # static key-phrase bars, or word-by-word burned captions
        if captions:
            overlays = None
            ass_files = [subtitles.write_scene_ass(
                sc.get("words"), width, height,
                os.path.join(a_dir, f"cap_{i:02d}.ass"))
                for i, sc in enumerate(scenes)]
        else:
            overlays = []
            for i, sc in enumerate(scenes):
                p = os.path.join(a_dir, f"text_{i:02d}.png")
                text_overlay.make_text_overlay(sc["phrase"], width,
                                               height, p)
                overlays.append(p)
            ass_files = None

        cb(f"rendering scenes ({aspect})")
        scene_paths = scene_mod.render_all_scenes(
            photos, scenes, overlays, logo_png, width, height, fps,
            a_dir, config, progress_cb=cb, captions_ass=ass_files)

        cb(f"assembling the final ad ({aspect})")
        video_only = os.path.join(a_dir, "video_only.mp4")
        assemble.concat_video(scene_paths, video_only, a_dir)
        if output_path and len(aspects) == 1:
            out_path = output_path
        else:
            base = (os.path.splitext(output_path)[0] if output_path
                    else os.path.join(work_dir, "ad"))
            out_path = f"{base}-{aspect}.mp4"
        final, size_mb = assemble.export_final(video_only, mix, out_path,
                                               config)
        results.append({"aspect": aspect, "path": final,
                        "size_mb": round(size_mb, 2),
                        "duration_s": round(total, 2)})

    cap = captions_mod.make_caption(product_name, brief, "video")
    stats = {
        "scenes": len(scenes),
        "duration_s": round(total, 2),
        "aspects": aspects,
        "voice": voice, "mood": mood, "captions": captions,
        "work_dir": work_dir,
        "caption": cap,
    }
    cb("done")
    return results, stats
