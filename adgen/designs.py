"""Static social designs: square posts (1080x1080) and stories
(1080x1920) from the same inputs as the video pipeline.

Three layout templates ship in v1:
  - headline: big headline zone on top, product photo card below
  - hero:     photo full-bleed, soft gradient panel behind the text
  - offer:    gold badge area (price blank by default), photo card

ADDING A NEW TEMPLATE: write a layout function with the same
signature as the three below (name, brief, photo, logo, size, price)
returning a PIL Image, then register it in TEMPLATES. It shows up in
the web picker and in "auto" rotation automatically. See README.

Text rules baked in for every template: Arabic RTL shaping via raqm
(reshaper fallback), every string is wrapped and auto-shrunk to fit
its zone, and zones are laid out so text never sits on the product
(except hero, where the text sits on its own gradient panel).
"""

import os
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .text_overlay import FONT_BOLD, FONT_REGULAR, USE_RAQM, shape_arabic

SIZES = {"square": (1080, 1080), "story": (1080, 1920)}
TEMPLATE_NAMES_AR = {"headline": "عنوان رئيسي", "hero": "بطل المنتج",
                     "offer": "عرض"}
SIZE_NAMES_AR = {"square": "مربع 1080×1080", "story": "ستوري 1080×1920"}

GOLD = (253, 212, 44, 255)
GOLD_DARK = (240, 165, 0, 255)
BG = (14, 17, 23, 255)
WHITE = (255, 255, 255, 255)
MUTED = (214, 219, 228, 255)
INK = (16, 18, 24, 255)  # dark text on gold


# ---------------------------------------------------------- text helpers

def _measure(draw, text, font):
    if USE_RAQM:
        return draw.textlength(text, font=font, direction="rtl")
    return draw.textlength(shape_arabic(text), font=font)


def _put(draw, x_center, y, text, font, fill, stroke=0):
    w = _measure(draw, text, font)
    kw = dict(font=font, fill=fill)
    if stroke:
        kw.update(stroke_width=stroke, stroke_fill=(0, 0, 0, 210))
    if USE_RAQM:
        draw.text((x_center - w / 2, y), text, direction="rtl", **kw)
    else:
        draw.text((x_center - w / 2, y), shape_arabic(text), **kw)
    return y + int(font.size * 1.35)


def _wrap(draw, text, font, max_w, max_lines):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if _measure(draw, trial, font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
            if len(lines) == max_lines - 1:
                # last allowed line: keep adding while it fits
                rest = " ".join(words[words.index(w):])
                cur_words = []
                for ww in rest.split():
                    t = (" ".join(cur_words) + " " + ww).strip()
                    if _measure(draw, t + "…", font) <= max_w:
                        cur_words.append(ww)
                    else:
                        break
                cur = " ".join(cur_words)
                if len(cur.split()) < len(rest.split()):
                    cur += "…"
                lines.append(cur)
                return lines
    if cur:
        lines.append(cur)
    return lines[:max_lines]


def _fit(draw, text, max_w, start_size, max_lines=2, bold=True,
         min_size=26):
    """Shrink the font until the text wraps inside max_w/max_lines."""
    path = FONT_BOLD if bold else FONT_REGULAR
    size = start_size
    while size > min_size:
        font = ImageFont.truetype(path, size)
        lines = _wrap(draw, text, font, max_w, max_lines)
        if all(_measure(draw, l, font) <= max_w for l in lines) \
                and len(lines) <= max_lines:
            return font, lines
        size -= 4
    font = ImageFont.truetype(path, min_size)
    return font, _wrap(draw, text, font, max_w, max_lines)


# ---------------------------------------------------------- image helpers

def _cover(im, w, h):
    """Scale to fill w x h and center-crop."""
    iw, ih = im.size
    s = max(w / iw, h / ih)
    im = im.resize((int(iw * s) + 1, int(ih * s) + 1), Image.LANCZOS)
    x = (im.width - w) // 2
    y = (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def _rounded(im, radius):
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, im.width - 1, im.height - 1], radius=radius, fill=255)
    out = im.convert("RGBA")
    out.putalpha(mask)
    return out


def _gradient_panel(w, h, max_alpha=235):
    """Bottom-anchored dark gradient, transparent at the top."""
    ramp = (np.linspace(0, 1, h) ** 1.3 * max_alpha).astype(np.uint8)
    alpha = np.repeat(ramp[:, None], w, axis=1)
    panel = np.zeros((h, w, 4), dtype=np.uint8)
    panel[..., 3] = alpha
    return Image.fromarray(panel, "RGBA")


def _paste_logo(canvas, logo, target_w, xy):
    ratio = target_w / logo.width
    lg = logo.resize((target_w, int(logo.height * ratio)), Image.LANCZOS)
    canvas.paste(lg, xy, lg)


# ---------------------------------------------------------- templates

def layout_headline(name, brief, photo, logo, size, price=""):
    """Headline-led: text zone on top, product photo card below."""
    W, H = size
    canvas = Image.new("RGBA", (W, H), BG)
    draw = ImageDraw.Draw(canvas)

    margin = int(W * 0.05)
    logo_w = int(W * 0.17)
    logo_ratio = logo_w / logo.width
    logo_h = int(logo.height * logo_ratio)
    _paste_logo(canvas, logo, logo_w, (W - logo_w - margin, margin))

    # photo card, bottom-anchored
    photo_h = int(H * 0.48)
    card = _rounded(_cover(photo, W - 2 * margin, photo_h), 40)
    canvas.paste(card, (margin, H - photo_h - margin), card)

    # text zone: between logo and photo card
    text_top = margin + logo_h + int(H * 0.03)
    text_bottom = H - photo_h - margin - int(H * 0.03)
    max_w = W - 2 * margin

    font, lines = _fit(draw, name, max_w, int(W * 0.10), max_lines=2)
    y = text_top + max(0, (text_bottom - text_top)
                       // 2 - len(lines) * int(font.size * 0.7))
    for l in lines:
        y = _put(draw, W // 2, y, l, font, WHITE)

    # gold divider
    div_w = int(W * 0.22)
    y += int(H * 0.008)
    draw.rounded_rectangle([W // 2 - div_w // 2, y, W // 2 + div_w // 2,
                            y + 8], radius=4, fill=GOLD)
    y += 8 + int(H * 0.02)

    if brief:
        bfont, blines = _fit(draw, brief, max_w, int(W * 0.042),
                             max_lines=3, bold=False)
        for l in blines:
            y = _put(draw, W // 2, y, l, bfont, MUTED)
    return canvas


def layout_hero(name, brief, photo, logo, size, price=""):
    """Product hero: photo full-bleed, soft gradient panel with text."""
    W, H = size
    canvas = _cover(photo, W, H).convert("RGBA")

    panel_h = int(H * 0.42)
    panel = _gradient_panel(W, panel_h)
    canvas.paste(panel, (0, H - panel_h), panel)

    draw = ImageDraw.Draw(canvas)
    margin = int(W * 0.05)
    logo_w = int(W * 0.15)
    _paste_logo(canvas, logo, logo_w, (W - logo_w - margin, margin))

    max_w = W - 2 * margin
    y = H - panel_h + int(panel_h * 0.28)

    # gold accent bar
    bar_w = int(W * 0.18)
    draw.rounded_rectangle([W // 2 - bar_w // 2, y, W // 2 + bar_w // 2,
                            y + 8], radius=4, fill=GOLD)
    y += 8 + int(H * 0.018)

    font, lines = _fit(draw, name, max_w, int(W * 0.095), max_lines=2)
    for l in lines:
        y = _put(draw, W // 2, y, l, font, WHITE, stroke=3)
    if brief:
        y += int(H * 0.006)
        bfont, blines = _fit(draw, brief, max_w, int(W * 0.040),
                             max_lines=2, bold=False)
        for l in blines:
            y = _put(draw, W // 2, y, l, bfont, MUTED, stroke=2)
    return canvas


def layout_offer(name, brief, photo, logo, size, price=""):
    """Offer: gold badge area, headline, product card. Price blank
    by default - the badge then reads 'عرض خاص'."""
    W, H = size
    canvas = Image.new("RGBA", (W, H), BG)

    # soft gold glow top corner
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt((xx - W) ** 2 + (yy - 0) ** 2) / W
    glow = np.clip(1 - d, 0, 1) ** 3
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = 253, 212, 44
    arr[..., 3] = (glow * 46).astype(np.uint8)
    canvas.paste(Image.fromarray(arr, "RGBA"), (0, 0),
                 Image.fromarray(arr, "RGBA"))

    draw = ImageDraw.Draw(canvas)
    margin = int(W * 0.05)

    # badge, top-right
    badge_text = price.strip() if price and price.strip() else "عرض خاص"
    bfont = ImageFont.truetype(FONT_BOLD, int(W * 0.048))
    bw = _measure(draw, badge_text, bfont) + int(W * 0.07)
    bh = int(bfont.size * 2.0)
    bx1, by1 = W - margin, margin
    draw.rounded_rectangle([bx1 - bw, by1, bx1, by1 + bh],
                           radius=bh // 2, fill=GOLD)
    tw = _measure(draw, badge_text, bfont)
    _put_badge(draw, bx1 - bw / 2 - tw / 2, by1 + bh / 2
               - int(bfont.size * 0.72), badge_text, bfont, INK)

    # headline under the badge
    max_w = W - 2 * margin
    y = by1 + bh + int(H * 0.045)
    font, lines = _fit(draw, name, max_w, int(W * 0.10), max_lines=2)
    for l in lines:
        y = _put(draw, W // 2, y, l, font, WHITE)
    if brief:
        y += int(H * 0.01)
        bfont2, blines = _fit(draw, brief, max_w, int(W * 0.040),
                              max_lines=2, bold=False)
        for l in blines:
            y = _put(draw, W // 2, y, l, bfont2, MUTED)

    # product card fills the rest
    card_top = y + int(H * 0.035)
    card_h = H - card_top - margin - int(W * 0.14)
    card = _rounded(_cover(photo, W - 2 * margin, card_h), 40)
    canvas.paste(card, (margin, card_top), card)

    # small logo bottom-right
    logo_w = int(W * 0.12)
    logo_ratio = logo_w / logo.width
    _paste_logo(canvas, logo, logo_w,
                (W - logo_w - margin, H - int(logo.height * logo_ratio)
                 - margin))
    return canvas


def _put_badge(draw, x, y, text, font, fill):
    if USE_RAQM:
        draw.text((x, y), text, font=font, fill=fill, direction="rtl")
    else:
        draw.text((x, y), shape_arabic(text), font=font, fill=fill)


TEMPLATES = {"headline": layout_headline, "hero": layout_hero,
             "offer": layout_offer}
_AUTO_ROTATION = ["hero", "headline", "offer"]


def make_designs(name, brief, photo_path, logo_path, sizes, template,
                 price, out_dir):
    """Build one PNG per requested size. Returns a list of dicts:
    path, size_key, template (the template actually used)."""
    os.makedirs(out_dir, exist_ok=True)
    photo = Image.open(photo_path).convert("RGB")
    logo = Image.open(logo_path).convert("RGBA")
    ts = time.strftime("%Y%m%d-%H%M%S")
    brief = (brief or "").strip()
    if len(brief) > 140:
        brief = brief[:137].rstrip() + "..."

    results = []
    for i, size_key in enumerate(sizes):
        size = SIZES[size_key]
        tmpl = template
        if tmpl == "auto":
            tmpl = _AUTO_ROTATION[(len(name) + i) % len(_AUTO_ROTATION)]
        img = TEMPLATES[tmpl](name.strip(), brief, photo, logo, size,
                              price)
        out_path = os.path.join(out_dir,
                                f"design-{ts}-{size_key}-{tmpl}.png")
        img.convert("RGB").save(out_path, "PNG")
        results.append({"path": out_path, "size_key": size_key,
                        "template": tmpl})
    return results
