"""On-screen Arabic text overlays and the brand logo.

Arabic rendering strategy:
  - If Pillow has libraqm (it does on this machine), PIL shapes and
    reorders Arabic itself: draw the LOGICAL text with
    direction="rtl". Reshaping first would get reversed twice.
  - Fallback for systems without raqm: arabic-reshaper + python-bidi
    to visual order, then draw normally.
"""

import os

import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont, features

FONT_REGULAR = "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"
LATIN_BOLD = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"

GOLD = (232, 185, 61, 255)
WHITE = (255, 255, 255, 255)

USE_RAQM = features.check("raqm")


def shape_arabic(text):
    """Visual-order text for systems without raqm."""
    return get_display(arabic_reshaper.reshape(text))


def _measure(draw, text, font):
    if USE_RAQM:
        return draw.textlength(text, font=font, direction="rtl")
    return draw.textlength(shape_arabic(text), font=font)


def _draw(draw, xy, text, font, fill, stroke_width, stroke_fill):
    if USE_RAQM:
        draw.text(xy, text, font=font, fill=fill, direction="rtl",
                  stroke_width=stroke_width, stroke_fill=stroke_fill)
    else:
        draw.text(xy, shape_arabic(text), font=font, fill=fill,
                  stroke_width=stroke_width, stroke_fill=stroke_fill)


def _pick_font(size, bold=True):
    path = FONT_BOLD if bold else FONT_REGULAR
    if not os.path.exists(path):
        path = FONT_REGULAR
    return ImageFont.truetype(path, size)


def _wrap_to_fit(draw, text, font, max_width):
    """Wrap logical text into at most two lines that fit max_width."""
    words = text.split(" ")
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if _measure(draw, trial, font) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines[:2]


def make_text_overlay(text, width, height, out_path):
    """Bottom-bar overlay PNG (transparent background).

    The phrase sits centered on a dark translucent bar near the
    bottom of the frame, with a thin gold accent line above it.
    Bar width is capped so it never collides with the corner logo.
    """
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    font_size = max(34, width // 20)
    font = _pick_font(font_size)
    lines = _wrap_to_fit(draw, text, font, int(width * 0.58))

    pad_x = int(width * 0.04)
    pad_y = font_size // 2
    line_h = int(font_size * 1.35)
    bar_h = pad_y * 2 + line_h * len(lines)
    text_w = max(_measure(draw, l, font) for l in lines)
    bar_w = int(text_w + pad_x * 2)
    x0 = (width - bar_w) // 2
    y1 = height - int(height * 0.07)
    y0 = y1 - bar_h

    # translucent rounded bar + gold accent on top
    draw.rounded_rectangle([x0, y0, x0 + bar_w, y1], radius=bar_h // 4,
                           fill=(10, 12, 20, 190))
    draw.rectangle([x0 + 18, y0 + 3, x0 + bar_w - 18, y0 + 7], fill=GOLD)

    y = y0 + pad_y
    for line in lines:
        lw = _measure(draw, line, font)
        _draw(draw, ((width - lw) / 2, y), line, font, WHITE,
              stroke_width=max(2, font_size // 18),
              stroke_fill=(0, 0, 0, 220))
        y += line_h

    img.save(out_path)
    return out_path


def get_logo(config, width_hint=1280):
    """Path to the brand logo PNG.

    Uses the configured logo file if present; otherwise generates a
    clean 2BTREND text mark (gold '2B' + white 'TREND').
    """
    from .config import resolve
    logo = resolve(config, config["brand"]["logo_path"])
    if os.path.exists(logo):
        return logo
    os.makedirs(os.path.dirname(logo), exist_ok=True)
    return _generate_text_logo(logo, config["brand"].get("name", "2BTREND"))


def _generate_text_logo(out_path, brand):
    w, h = 420, 140
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(LATIN_BOLD, 84)
    # rounded dark chip so the mark reads on any background
    draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=28,
                           fill=(10, 12, 20, 170))
    x = 26
    y = (h - 84) // 2 - 6
    draw.text((x, y), "2B", font=font, fill=GOLD)
    x2 = x + draw.textlength("2B", font=font)
    draw.text((x2, y), brand[2:] if brand.startswith("2B") else brand,
              font=font, fill=WHITE)
    img.save(out_path)
    return out_path
