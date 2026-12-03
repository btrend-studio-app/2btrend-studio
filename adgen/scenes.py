"""Scene video rendering (Ken Burns), overlays and burned captions.

render_scene() is the single swappable entry point for scene video.
v1 builds each scene LOCALLY with ffmpeg: slow zoom / pan over the
product photo, hard cuts between scenes, brand logo bottom-right,
and either a static Arabic key-phrase bar or burned word-by-word
captions (libass) timed from the voiceover word timings.

To switch to a paid video engine (fal/Kling) later:
  1. Fill engines.video_engine.fal_kling in config.yaml
  2. Set engines.video_engine.active to "fal-kling"
  3. Implement render_scene_fal() below.
The contract stays: one silent MP4 per scene at the target size,
fps and duration.
"""

import os
import subprocess

FPS_DEFAULT = 30


def _kenburns_filter(scene_index, width, height, duration, fps):
    """zoompan expression for this scene's camera move."""
    frames = max(1, int(round(duration * fps)))
    # pre-scale to 2x so pan/zoom stays smooth
    pre = (f"scale={width*2}:{height*2}:force_original_aspect_ratio=increase,"
           f"crop={width*2}:{height*2},setsar=1")
    move = scene_index % 4
    if move == 0:      # slow zoom in
        zp = (f"zoompan=z='1+0.30*on/{frames}':"
              f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'")
    elif move == 1:    # slow zoom out
        zp = (f"zoompan=z='1.30-0.30*on/{frames}':"
              f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'")
    elif move == 2:    # pan left -> right
        zp = (f"zoompan=z='1.28':"
              f"x='(iw-iw/zoom)*on/{frames}':y='(ih-ih/zoom)/2'")
    else:              # pan right -> left
        zp = (f"zoompan=z='1.28':"
              f"x='(iw-iw/zoom)*(1-on/{frames})':y='(ih-ih/zoom)/2'")
    return f"{pre},{zp}:d=1:s={width}x{height}:fps={fps}"


def render_scene(photo, scene, text_png, logo_png, width, height, fps,
                 out_path, config=None, captions_ass=None):
    engine = "kenburns"
    if config:
        engine = (config.get("engines", {}).get("video_engine", {})
                  .get("active", "kenburns"))
    if engine == "fal-kling":
        return render_scene_fal(photo, scene, width, height, fps,
                                out_path, config)
    duration = scene["duration"]
    vf = _kenburns_filter(scene["index"], width, height, duration, fps)
    logo_w = max(84, int(round(width * 0.12)))  # tasteful corner size

    inputs = [photo]
    filters = [f"[0:v]{vf},format=yuv420p[v0]"]
    cur, idx = "v0", 1
    if text_png:  # static key-phrase bar (off when captions burn)
        inputs.append(text_png)
        filters.append(f"[{cur}][{idx}:v]overlay=0:0[v{idx}]")
        cur, idx = f"v{idx}", idx + 1
    inputs.append(logo_png)
    filters.append(f"[{idx}:v]scale={logo_w}:-1[lg]")
    filters.append(f"[{cur}][lg]overlay=W-w-28:H-h-28[v{idx}]")
    cur, idx = f"v{idx}", idx + 1
    if captions_ass:  # burned word-group captions via libass
        filters.append(f"[{cur}]ass='{captions_ass}'[v{idx}]")
        cur, idx = f"v{idx}", idx + 1
    filters.append(
        f"[{cur}]format=yuv420p,scale=in_range=auto:out_range=tv[vout]")

    cmd = ["ffmpeg", "-threads", "1", "-y",
           "-framerate", str(fps), "-loop", "1", "-t", f"{duration:.3f}",
           "-i", inputs[0]]
    for extra in inputs[1:]:
        cmd += ["-i", extra]
    cmd += ["-filter_complex_threads", "1", "-filter_complex", ";".join(filters),
            "-map", "[vout]",
            "-t", f"{duration:.3f}",
            "-r", str(fps),
            "-c:v", "libx264", "-threads", "1", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-an",
            out_path]
    subprocess.run(cmd, capture_output=True, text=True, check=True)
    return out_path


def render_scene_fal(photo, scene, width, height, fps, out_path, config):
    """FUTURE paid engine. Intentionally not implemented in v1."""
    raise NotImplementedError(
        "fal/Kling video engine is an empty slot in v1. Fill "
        "engines.video_engine.fal_kling in config.yaml and implement "
        "adgen.scenes.render_scene_fal()."
    )


def render_all_scenes(photos, scenes, overlays, logo_png, width, height,
                      fps, work_dir, config=None, progress_cb=None,
                      captions_ass=None):
    """One silent MP4 per scene. photos[i] is used when present,
    otherwise the first photo is reused. overlays is None when burned
    captions replace the static bar; captions_ass[i] may be None."""
    scene_paths = []
    for i, scene in enumerate(scenes):
        photo = photos[i] if i < len(photos) else photos[0]
        out_path = os.path.join(work_dir, f"scene_{i:02d}.mp4")
        text_png = overlays[i] if overlays else None
        ass = captions_ass[i] if captions_ass else None
        render_scene(photo, scene, text_png, logo_png, width, height,
                     fps, out_path, config, captions_ass=ass)
        scene_paths.append(out_path)
        if progress_cb:
            progress_cb(f"scene {i + 1}/{len(scenes)} rendered")
    return scene_paths
