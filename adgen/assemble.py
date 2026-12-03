"""Final assembly: hard-cut concat, voiceover track, ducked music,
H.264 export with the delivery specs the agency asked for.
"""

import os
import subprocess

from .config import resolve


def _run(cmd):
    subprocess.run(cmd, capture_output=True, text=True, check=True)


def concat_video(scene_paths, out_path, work_dir):
    """Hard cuts: identical codec params, concat demuxer, stream copy."""
    list_file = os.path.join(work_dir, "concat.txt")
    with open(list_file, "w", encoding="utf-8") as f:
        for p in scene_paths:
            f.write(f"file '{os.path.abspath(p)}'\n")
    _run(["ffmpeg", "-threads", "1", "-y", "-f", "concat", "-safe", "0",
          "-i", list_file, "-c", "copy", out_path])
    return out_path


def build_voiceover_track(scenes, out_path, work_dir):
    """Concat scene voiceovers, each padded with silence to the exact
    scene duration, so narration stays in sync with the cuts."""
    padded = []
    for i, sc in enumerate(scenes):
        p = os.path.join(work_dir, f"vo_pad_{i:02d}.wav")
        _run(["ffmpeg", "-threads", "1", "-y", "-i", sc["audio"],
              "-af", f"apad,atrim=0:{sc['duration']:.3f}",
              "-ar", "44100", "-ac", "2", p])
        padded.append(p)
    list_file = os.path.join(work_dir, "vo_concat.txt")
    with open(list_file, "w", encoding="utf-8") as f:
        for p in padded:
            f.write(f"file '{os.path.abspath(p)}'\n")
    _run(["ffmpeg", "-threads", "1", "-y", "-f", "concat", "-safe", "0",
          "-i", list_file, "-c", "copy", out_path])
    return out_path


def mix_audio(vo_path, music_path, total_duration, out_path):
    """Music bed ducked under the voiceover (sidechain compression)."""
    _run([
        "ffmpeg", "-threads", "1", "-y",
        "-i", vo_path,
        "-stream_loop", "-1", "-i", music_path,
        "-filter_complex",
        f"[1:a]atrim=0:{total_duration:.3f},volume=0.55[mus];"
        f"[mus][0:a]sidechaincompress=threshold=0.03:ratio=6:"
        f"attack=25:release=400:makeup=1[ducked];"
        f"[0:a][ducked]amix=inputs=2:duration=first:normalize=0[aout]",
        "-map", "[aout]", "-c:a", "pcm_s16le", out_path,
    ])
    return out_path


def export_final(video_path, audio_path, out_path, config):
    """Delivery spec: H.264 crf 18, yuv420p, +faststart, AAC 192k."""
    v = config.get("video", {})
    _run([
        "ffmpeg", "-threads", "1", "-y",
        "-i", video_path, "-i", audio_path,
        "-map", "0:v", "-map", "1:a",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", v.get("audio_bitrate", "192k"),
        "-movflags", "+faststart",
        "-shortest",
        out_path,
    ])
    max_mb = v.get("max_size_mb", 50)
    size_mb = os.path.getsize(out_path) / (1024 * 1024)
    if size_mb > max_mb:
        raise RuntimeError(
            f"Output is {size_mb:.1f}MB, over the {max_mb}MB limit.")
    return out_path, size_mb
