#!/usr/bin/env python3
"""2BTREND Ad Maker - CLI entry point.

Example:
  python3 cli.py --name "عطر فرماوي" \
      --brief "عطر شرقي فخم يدوم طوال اليوم" \
      --image assets/demo-product.jpg \
      --out outputs/demo.mp4 \
      --aspect wide --voice female
"""

import argparse
import os
import sys

from adgen.config import load_config
from adgen.pipeline import make_ad


def main():
    ap = argparse.ArgumentParser(description="2BTREND Ad Maker (CLI)")
    ap.add_argument("--name", required=True, help="product name (Arabic)")
    ap.add_argument("--brief", default="", help="short product brief (Arabic)")
    ap.add_argument("--image", required=True, action="append",
                    help="product photo path; repeat for extra scenes")
    ap.add_argument("--out", required=True, help="output MP4 path")
    ap.add_argument("--aspect", default=None, action="append",
                    choices=["wide", "square", "vertical"],
                    help="aspect variant; repeat for several "
                         "(wide 16:9, square 1:1, vertical 9:16)")
    ap.add_argument("--mood", default=None,
                    choices=["calm", "energetic", "religious"],
                    help="music mood")
    ap.add_argument("--no-captions", action="store_true",
                    help="use the static key-phrase bar instead of "
                         "burned word-by-word captions")
    ap.add_argument("--voice", default=None,
                    help="voiceover voice: any edge-tts Arabic voice id "
                         "(e.g. ar-EG-ShakirNeural), 'female'/'male' aliases, "
                         "or gemini:<VoiceName> when a Gemini key is set")
    args = ap.parse_args()

    for p in args.image:
        if not os.path.exists(p):
            sys.exit(f"image not found: {p}")

    config = load_config()

    def progress(msg):
        print(f"  [..] {msg}", flush=True)

    print(f"2BTREND Ad Maker - building ad for: {args.name}")
    results, stats = make_ad(
        product_name=args.name,
        brief=args.brief,
        photos=args.image,
        aspects=args.aspect,
        voice=args.voice,
        mood=args.mood,
        captions=False if args.no_captions else None,
        output_path=args.out,
        config=config,
        progress_cb=progress,
    )
    print("done.")
    for r in results:
        print(f"  video:    {r['path']}")
        print(f"            {r['aspect']} - {r['duration_s']}s - {r['size_mb']}MB")
    print(f"  scenes:   {stats['scenes']}  mood: {stats['mood']}  "
          f"captions: {stats['captions']}")
    print()
    print(stats["caption"]["caption"])
    print(stats["caption"]["hashtags"])


if __name__ == "__main__":
    main()
