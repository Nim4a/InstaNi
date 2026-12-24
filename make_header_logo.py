"""Build the InstaNi header wordmark (replaces nav_logo.* = 'InstaPro <crown>' in the APK).

The crown is rebuilt from the right half of the original asset (the original's
left lobe is overlapped by the 'o' tail, so the half is mirrored to stay symmetric).
The wordmark is drawn with Grand Hotel (a Billabong-style script) at 4x the
xxhdpi asset and downscaled per density.

usage: python make_header_logo.py <orig nav_logo.png> <out dir>
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "build", "brand", "GrandHotel-Regular.ttf")
TEXT = "InstaNi"

MW, MH = 324, 93          # xxhdpi asset size
TEXT_BOX = (2, 10, 270, 83)  # x0, y0, x1, y1 the wordmark may fill
CROWN_CENTER_X = 296      # crown axis (cross at 295..297), from the original asset
CROWN_TOP, CROWN_BOTTOM = 13, 77
CROWN_RIGHT = 320
SHEAR = 0.09               # rightward lean of the script (x per y)
CROWN_SCALE = 1.0          # crown height vs wordmark height
GAP = 4                    # px (1x) between wordmark and crown
S = 4                     # supersample factor


def mirrored_crown(orig):
    ox0 = CROWN_CENTER_X
    half = orig.crop((ox0, CROWN_TOP, CROWN_RIGHT, CROWN_BOTTOM))
    right = orig.crop((ox0, CROWN_TOP, CROWN_RIGHT, CROWN_BOTTOM))
    left = right.transpose(Image.FLIP_LEFT_RIGHT)
    crown = Image.new("RGBA", (half.width * 2, half.height), (0, 0, 0, 0))
    crown.paste(left, (0, 0))
    crown.paste(right, (half.width, 0))
    return crown  # width 2*(CROWN_RIGHT-CROWN_CENTER_X)


def build(orig_path):
    orig = Image.open(orig_path).convert("RGBA")
    if orig.size != (MW, MH):
        orig = orig.resize((MW, MH), Image.LANCZOS)

    canvas = Image.new("RGBA", (MW * S, MH * S), (0, 0, 0, 0))

    # --- wordmark: fit height, then lean it like the original script ---
    _, y0, _, y1 = [v * S for v in (0, TEXT_BOX[1], 0, TEXT_BOX[3])]
    box_h = y1 - y0
    max_w = (TEXT_BOX[2] - TEXT_BOX[0]) * S

    def fits(size):
        f = ImageFont.truetype(FONT, size)
        l, t, r, b = f.getbbox(TEXT)
        return (b - t) <= box_h and (r - l) <= max_w

    lo, hi = 20, 900
    while lo < hi:                       # largest size that fits the height
        mid = (lo + hi + 1) // 2
        if fits(mid):
            lo = mid
        else:
            hi = mid - 1
    size = lo
    font = ImageFont.truetype(FONT, size)
    l, t, r, b = font.getbbox(TEXT)
    layer = Image.new("RGBA", (int(r - l + 4 * SHEAR * (b - t)) + 8, b - t), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(
        (-l, -t), TEXT, font=font, fill=(0, 0, 0, 255),
        stroke_width=max(0, size // 120), stroke_fill=(0, 0, 0, 255),
    )
    layer = layer.crop(layer.getbbox())
    w, h = layer.size
    extra = int(SHEAR * h)
    layer = layer.transform((w + extra, h), Image.AFFINE,
                            (1, SHEAR, 0, 0, 1, 0), resample=Image.BICUBIC)
    text_y = y0 + (box_h - h) // 2
    canvas.alpha_composite(layer, (TEXT_BOX[0] * S, text_y))
    text_right = TEXT_BOX[0] * S + w + extra
    text_h = h

    # --- crown: mirrored half, sized like the original, right after the wordmark ---
    crown = mirrored_crown(orig)
    ch = int((CROWN_BOTTOM - CROWN_TOP) * S * CROWN_SCALE)
    cw = int(crown.width * ch / crown.height)
    crown = crown.resize((cw, ch), Image.LANCZOS)
    cx = text_right + GAP * S
    canvas.alpha_composite(crown, (cx, y0 + (box_h - ch) // 2))
    print(f"font size {size} (at {S}x), glyph {w}x{h}, crown {cw}x{ch}, right edge {(cx + cw) / S:.1f}")
    return canvas


def main():
    orig_path, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    master = build(orig_path)
    targets = {
        "nav_logo_hdpi": (162, 47, "webp"),
        "nav_logo_xhdpi": (214, 61, "webp"),
        "nav_logo_xxhdpi": (324, 93, "png"),
        "nav_logo_xxxhdpi": (432, 124, "webp"),
        # header wordmark: instagram_wordmark_ig_wordmark_r3_finalize_v1.* (mdpi/xhdpi/xxhdpi, day+night)
        "wordmark_mdpi": (162, 47, "webp"),
        "wordmark_xhdpi": (214, 61, "webp"),
        "wordmark_xxhdpi": (324, 93, "webp"),
    }
    for name, (w, h, ext) in targets.items():
        im = master.resize((w, h), Image.LANCZOS)
        p = os.path.join(out_dir, f"{name}.{ext}")
        if ext == "webp":
            im.save(p, "WEBP", lossless=True, quality=100, method=6)
        else:
            im.save(p, "PNG", optimize=True)
        print(p, im.size, os.path.getsize(p))


if __name__ == "__main__":
    main()
