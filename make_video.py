#!/usr/bin/env python3
"""Astral Age Sprint — pilot for an 80s New Age space-magic fantasy series.

Builds video.mp4 (vertical 1080x1920, 48 s, H.264 + AAC) entirely from
procedural renders: numpy nebula gradients, drifting starfields, chrome
wireframe geometry, glowing sigil rings, crystal clusters and a hooded
traveller silhouette drawn with PIL. Audio is a synthesised synth-pad
chord progression with shimmer arpeggio, generated with numpy.

Usage: python3 make_video.py   (run from the entry directory)
Output: frames/ (intermediate PNGs), audio.wav, video.mp4
"""
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 540, 960
FPS = 12
DURATION = 48.0
N_SHOTS = 8
SHOT = DURATION / N_SHOTS
FRAMES = int(DURATION * FPS)
OUT = os.path.dirname(os.path.abspath(__file__))
FRAMES_DIR = os.path.join(OUT, "frames")

rng = np.random.default_rng(20261207)


# ---------------------------------------------------------------- palette
def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# 80s New Age airbrush palette
DEEP = (8, 4, 32)          # deep space violet
MAGENTA = (214, 51, 132)
TEAL = (45, 212, 191)
GOLD = (255, 190, 80)
LILAC = (168, 130, 255)
PINK = (255, 110, 180)
CYAN = (110, 220, 255)
CHROME = (220, 225, 240)


# ---------------------------------------------------------------- helpers
def nebula(seed, hues):
    """Soft multi-hue nebula gradient with grain, 540x960."""
    r = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.zeros((H, W, 3), np.float32)
    base = np.array(DEEP, np.float32)
    img[:] = base
    for (cx, cy, rad, col, amp) in hues:
        d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / (rad * rad)
        g = np.exp(-d2) * amp
        for c in range(3):
            img[:, :, c] += g * col[c]
    # vertical airbrush sweep
    sweep = np.linspace(0.0, 1.0, H)[:, None, None]
    img += sweep * np.array([18, 6, 40], np.float32) * 0.6
    img += r.normal(0, 4, (H, W, 1)).astype(np.float32)
    return np.clip(img, 0, 255).astype(np.uint8)


def starfield(seed, n=260):
    r = np.random.default_rng(seed)
    xs = r.uniform(0, W, n)
    ys = r.uniform(0, H, n)
    ss = r.uniform(0.6, 2.4, n)
    ph = r.uniform(0, 6.28, n)
    cols = [ (255,255,255), (200,220,255), (255,220,180), (255,200,230) ]
    return [(float(x), float(y), float(s), float(p),
             cols[int(r.integers(0, len(cols)))]) for x, y, s, p in zip(xs, ys, ss, ph)]


def draw_stars(dr, stars, t, drift=0.0):
    for x, y, s, p, col in stars:
        tw = 0.55 + 0.45 * math.sin(t * 2.2 + p)
        yy = (y + drift * t) % H
        r = s * tw
        dr.ellipse([x - r, yy - r, x + r, yy + r], fill=col)
        if s > 1.8:
            dr.line([x - r * 3, yy, x + r * 3, yy], fill=col, width=1)
            dr.line([x, yy - r * 3, x, yy + r * 3], fill=col, width=1)


def glow_layer(size, draw_fn):
    """Draw on a layer, blur it, and return for additive compositing."""
    layer = Image.new("RGB", size, (0, 0, 0))
    d = ImageDraw.Draw(layer)
    draw_fn(d)
    return layer.filter(ImageFilter.GaussianBlur(6))


def add_glow(base, glow, strength=1.0):
    arr = np.asarray(base).astype(np.float32)
    g = np.asarray(glow).astype(np.float32) * strength
    return Image.fromarray(np.clip(arr + g, 0, 255).astype(np.uint8))


def hood_traveller(dr, cx, cy, scale, cloak, hood_col=(12, 6, 26), rim=(255, 190, 80)):
    """Hooded traveller silhouette, standing. cy = ground line."""
    s = scale
    # cloak body
    body = [
        (cx - 52 * s, cy),
        (cx - 40 * s, cy - 150 * s),
        (cx - 26 * s, cy - 205 * s),
        (cx + 26 * s, cy - 205 * s),
        (cx + 40 * s, cy - 150 * s),
        (cx + 52 * s, cy),
    ]
    dr.polygon(body, fill=hood_col)
    # hood
    hood = [
        (cx - 30 * s, cy - 200 * s),
        (cx - 34 * s, cy - 255 * s),
        (cx - 12 * s, cy - 292 * s),
        (cx + 12 * s, cy - 292 * s),
        (cx + 34 * s, cy - 255 * s),
        (cx + 30 * s, cy - 200 * s),
    ]
    dr.polygon(hood, fill=hood_col)
    # face shadow with two faint glowing eyes
    dr.ellipse([cx - 14 * s, cy - 268 * s, cx + 14 * s, cy - 232 * s], fill=(4, 2, 12))
    dr.ellipse([cx - 8 * s, cy - 256 * s, cx - 3 * s, cy - 250 * s], fill=(255, 220, 140))
    dr.ellipse([cx + 3 * s, cy - 256 * s, cx + 8 * s, cy - 250 * s], fill=(255, 220, 140))
    # rim light on the cloak edge
    dr.line([(cx - 40 * s, cy - 150 * s), (cx - 52 * s, cy)], fill=rim, width=max(2, int(3 * s)))
    dr.line([(cx + 40 * s, cy - 150 * s), (cx + 52 * s, cy)], fill=rim, width=max(2, int(3 * s)))
    dr.arc([cx - 36 * s, cy - 296 * s, cx + 36 * s, cy - 224 * s], 200, 340, fill=rim, width=max(2, int(3 * s)))


def staff_with_orb(dr, cx, cy, scale, t):
    """A tall staff with a glowing orb, held beside the traveller."""
    s = scale
    x = cx + 62 * s
    top = cy - 300 * s
    dr.line([x, cy, x, top], fill=(90, 70, 110), width=max(3, int(4 * s)))
    pulse = 0.7 + 0.3 * math.sin(t * 3.0)
    r = 16 * s * pulse
    dr.ellipse([x - r, top - r, x + r, top + r], fill=(255, 230, 150))
    dr.ellipse([x - r * 0.5, top - r * 0.5, x + r * 0.5, top + r * 0.5], fill=(255, 255, 230))


def sigil_rings(dr, cx, cy, R, t, col=(255, 190, 80)):
    """Concentric glowing sigil rings with rune ticks."""
    for k, rr in enumerate((R, R * 0.72, R * 0.45)):
        dr.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=col, width=3)
        n = 24 - k * 6
        for i in range(n):
            a = 2 * math.pi * i / n + t * (0.25 if k % 2 == 0 else -0.18)
            x1 = cx + math.cos(a) * rr
            y1 = cy + math.sin(a) * rr
            x2 = cx + math.cos(a) * (rr + (10 if i % 3 == 0 else 5))
            y2 = cy + math.sin(a) * (rr + (10 if i % 3 == 0 else 5))
            dr.line([x1, y1, x2, y2], fill=col, width=2)


def chrome_polyhedron(dr, cx, cy, R, t, kind="octa"):
    """Rotating chrome wireframe polyhedron, projected 3D."""
    # vertices of an octahedron, plus inner tetra for depth
    verts = np.array([
        [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1],
    ], float)
    edges = [(0, 2), (0, 3), (0, 4), (0, 5), (1, 2), (1, 3), (1, 4), (1, 5),
             (2, 4), (2, 5), (3, 4), (3, 5)]
    a = t * 0.9
    ca, sa = math.cos(a), math.sin(a)
    cb, sb = math.cos(a * 0.6 + 0.5), math.sin(a * 0.6 + 0.5)
    rot = np.array([
        [ca, 0, sa],
        [sa * sb, cb, -ca * sb],
        [-sa * cb, sb, ca * cb],
    ])
    p = verts @ rot.T
    pts = []
    for (x, y, z) in p:
        persp = 1.0 / (1.6 - z * 0.45)
        pts.append((cx + x * R * persp, cy + y * R * persp, z))
    for i, j in edges:
        x1, y1, z1 = pts[i]
        x2, y2, z2 = pts[j]
        bright = int(150 + 105 * ((z1 + z2) / 2 + 1) / 2)
        dr.line([x1, y1, x2, y2], fill=(bright, bright, min(255, bright + 25)), width=3)
    for x, y, z in pts:
        r = 5 + 3 * z
        dr.ellipse([x - r, y - r, x + r, y + r], fill=(255, 240, 200))


def crystals(dr, cx, base_y, t):
    """A cluster of faceted neon crystals."""
    specs = [(-150, 150, 70), (-70, 210, 95), (10, 170, 80), (90, 230, 110), (165, 140, 60)]
    for dx, h, wdt in specs:
        x = cx + dx
        sway = math.sin(t * 1.3 + dx) * 4
        pts = [(x - wdt / 2 + sway, base_y), (x + sway * 0.5, base_y - h),
               (x + wdt / 2 + sway, base_y)]
        shade = int(120 + 60 * math.sin(dx))
        dr.polygon(pts, fill=(90, shade, 220))
        dr.line([pts[0], pts[1]], fill=(200, 230, 255), width=2)
        dr.line([pts[1], pts[2]], fill=(160, 110, 255), width=2)
        # facet line
        dr.line([x + sway * 0.5, base_y - h, x + sway * 0.3, base_y], fill=(255, 150, 220), width=1)


def big_planet(dr, cx, cy, R, t):
    """Ringed planet with airbrushed bands, clipped to its disc."""
    # render the disc on its own layer so bands stay inside it
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.ellipse([cx - R, cy - R * 0.85, cx + R, cy + R * 0.85], fill=(150, 60, 170, 255))
    for k in range(5):
        y0 = cy - R * 0.85 + (k + 0.5) * (R * 1.7 / 5)
        col = [(200, 90, 160), (255, 170, 110), (120, 80, 200), (255, 120, 180), (90, 200, 220)][k]
        ld.ellipse([cx - R, y0 - 8, cx + R, y0 + 8], fill=col + (255,))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse([cx - R, cy - R * 0.85, cx + R, cy + R * 0.85], fill=255)
    blank = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    disc = Image.composite(layer, blank, mask)
    dr._image.paste(Image.alpha_composite(dr._image.convert("RGBA"), disc).convert("RGB"), (0, 0))
    # ring (drawn on top, unclipped)
    for off in (-14, -6, 6, 14):
        dr.arc([cx - R * 1.7, cy - 40 + off, cx + R * 1.7, cy + 40 + off],
               195, 345, fill=(255, 200, 120), width=4)


def title_text(img, text, sub, y, t):
    dr = ImageDraw.Draw(img, "RGBA")
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 64)
        subfont = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
        subfont = font
    alpha = int(min(1.0, t * 2.0) * 255)
    # glow copy
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    bb = dr.textbbox((0, 0), text, font=font)
    tw = bb[2] - bb[0]
    gd.text(((W - tw) / 2, y), text, font=font, fill=(255, 170, 90, alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(8))
    img.paste(Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB"), (0, 0))
    dr = ImageDraw.Draw(img, "RGBA")
    dr.text(((W - tw) / 2, y), text, font=font, fill=(255, 240, 210, alpha))
    bb2 = dr.textbbox((0, 0), sub, font=subfont)
    tw2 = bb2[2] - bb2[0]
    dr.text(((W - tw2) / 2, y + 78), sub, font=subfont, fill=(190, 220, 255, alpha))


# ---------------------------------------------------------------- shots
# Each shot: (nebula hues, stars seed) precomputed lazily, then a draw fn.
SHOT_BG = {}
for s in range(N_SHOTS):
    hues = [
        (270, 300, 420, MAGENTA, 0.55),
        (120, 700, 380, TEAL, 0.5),
        (430, 180, 300, LILAC, 0.45),
        (300, 800, 360, GOLD, 0.35),
    ]
    # rotate hues per shot so each still reads differently
    hues = hues[s % 4:] + hues[: s % 4]
    SHOT_BG[s] = (nebula(100 + s * 7, hues), starfield(200 + s * 11))

SHOT_TITLES = ["", "", "", "", "", "", "", ""]


def render_frame(shot, u, gt):
    """u: 0..1 within shot, gt: global time seconds."""
    bg, stars = SHOT_BG[shot]
    img = Image.fromarray(bg.copy())
    dr = ImageDraw.Draw(img, "RGBA")
    draw_stars(dr, stars, gt, drift=6.0 if shot in (0, 4) else 2.0)

    if shot == 0:
        # Opening: hooded traveller before a ringed planet, title fades in.
        big_planet(dr, W // 2 + 60, 300, 190, gt)
        glow = glow_layer((W, H), lambda d: big_planet(d, W // 2 + 60, 300, 190, gt))
        img = add_glow(img, glow, 0.5)
        dr = ImageDraw.Draw(img, "RGBA")
        # ground glow
        dr.ellipse([60, 830, W - 60, 900], fill=(255, 150, 90, 70))
        hood_traveller(dr, W // 2, 880, 1.15, cloak=(14, 8, 30))
        staff_with_orb(dr, W // 2, 880, 1.15, gt)
        title_text(img, "ASTRAL AGE", "a pilot in star magic", 120, u)
    elif shot == 1:
        # Chrome geometry tumbling over nebula.
        glow = glow_layer((W, H), lambda d: chrome_polyhedron(d, W // 2, 430, 210, gt))
        img = add_glow(img, glow, 0.6)
        dr = ImageDraw.Draw(img, "RGBA")
        chrome_polyhedron(dr, W // 2, 430, 210, gt)
        # small orbiting moon
        mx = W // 2 + math.cos(gt * 0.8) * 230
        my = 430 + math.sin(gt * 0.8) * 130
        dr.ellipse([mx - 26, my - 26, mx + 26, my + 26], fill=(230, 220, 255))
        dr.ellipse([mx - 14, my - 18, mx + 6, my + 2], fill=(180, 170, 220))
    elif shot == 2:
        # Glowing sigil rings, traveller's hands raised beneath.
        cx, cy = W // 2, 470
        glow = glow_layer((W, H), lambda d: sigil_rings(d, cx, cy, 220, gt))
        img = add_glow(img, glow, 0.7)
        dr = ImageDraw.Draw(img, "RGBA")
        sigil_rings(dr, cx, cy, 220, gt)
        dr.ellipse([cx - 34, cy - 34, cx + 34, cy + 34], fill=(255, 240, 200))
        hood_traveller(dr, W // 2, 920, 0.9, cloak=(14, 8, 30))
    elif shot == 3:
        # Crystal cluster under a twin-moon sky.
        dr.ellipse([150, 120, 250, 220], fill=(240, 230, 255))
        dr.ellipse([330, 90, 410, 170], fill=(255, 210, 160))
        glow = glow_layer((W, H), lambda d: crystals(d, W // 2, 880, gt))
        img = add_glow(img, glow, 0.5)
        dr = ImageDraw.Draw(img, "RGBA")
        crystals(dr, W // 2, 880, gt)
        dr.ellipse([40, 860, W - 40, 900], fill=(140, 80, 200, 60))
    elif shot == 4:
        # Star corridor: traveller walks toward a bright portal.
        cx, cy = W // 2, 430
        for k in range(6):
            rr = 40 + k * 55 + (gt * 60 % 55)
            a = max(0, 200 - k * 28)
            dr.ellipse([cx - rr, cy - rr * 1.4, cx + rr, cy + rr * 1.4],
                       outline=(255, 190, 120, a), width=3)
        glow = glow_layer((W, H), lambda d: d.ellipse(
            [cx - 60, cy - 84, cx + 60, cy + 84], fill=(255, 240, 200)))
        img = add_glow(img, glow, 0.8)
        dr = ImageDraw.Draw(img, "RGBA")
        dr.ellipse([cx - 46, cy - 64, cx + 46, cy + 64], fill=(255, 250, 230))
        hood_traveller(dr, W // 2, 920, 1.0, cloak=(16, 9, 34))
    elif shot == 5:
        # Chrome sphere with orbiting rings over an airbrush sunset sea.
        dr.rectangle([0, 700, W, H], fill=(40, 10, 60))
        for k, col in enumerate([(255, 120, 90), (255, 180, 90), (255, 90, 160)]):
            y0 = 700 + k * 40
            dr.rectangle([0, y0, W, y0 + 14], fill=col + (160,))
        glow = glow_layer((W, H), lambda d: chrome_polyhedron(d, W // 2, 420, 190, gt, "octa"))
        img = add_glow(img, glow, 0.6)
        dr = ImageDraw.Draw(img, "RGBA")
        chrome_polyhedron(dr, W // 2, 420, 190, gt)
        # orbit ring around the sphere
        dr.arc([W // 2 - 260, 340, W // 2 + 260, 500], 10, 170, fill=(255, 200, 120), width=4)
        dr.arc([W // 2 - 260, 340, W // 2 + 260, 500], 190, 350, fill=(120, 220, 255), width=4)
    elif shot == 6:
        # Sigil burst: magic circle erupts in light rays.
        cx, cy = W // 2, 480
        for i in range(12):
            a = 2 * math.pi * i / 12 + gt * 0.15
            x2 = cx + math.cos(a) * 420
            y2 = cy + math.sin(a) * 420
            dr.line([cx, cy, x2, y2], fill=(255, 200, 120, 90), width=6)
        glow = glow_layer((W, H), lambda d: sigil_rings(d, cx, cy, 250, gt, (150, 230, 255)))
        img = add_glow(img, glow, 0.7)
        dr = ImageDraw.Draw(img, "RGBA")
        sigil_rings(dr, cx, cy, 250, gt, (150, 230, 255))
        dr.ellipse([cx - 40, cy - 40, cx + 40, cy + 40], fill=(255, 250, 230))
        hood_traveller(dr, W // 2, 920, 0.95, cloak=(14, 8, 30))
    else:
        # Last shot: the traveller remembered — back view, gazing at a dawn star.
        dr.ellipse([W // 2 - 90, 180, W // 2 + 90, 360], fill=(255, 240, 200))
        glow = glow_layer((W, H), lambda d: d.ellipse(
            [W // 2 - 90, 180, W // 2 + 90, 360], fill=(255, 220, 140)))
        img = add_glow(img, glow, 0.7)
        dr = ImageDraw.Draw(img, "RGBA")
        # dawn horizon glow
        dr.ellipse([40, 780, W - 40, 880], fill=(255, 170, 110, 80))
        hood_traveller(dr, W // 2, 900, 1.2, cloak=(12, 6, 26))
        staff_with_orb(dr, W // 2, 900, 1.2, gt)
        title_text(img, "ASTRAL AGE", "the traveller returns", 700, u)

    # gentle push-in: crop slightly and resize back
    z = 1.0 + 0.04 * u
    cw, ch = int(W / z), int(H / z)
    img = img.crop(((W - cw) // 2, (H - ch) // 2, (W + cw) // 2, (H + ch) // 2))
    img = img.resize((W, H), Image.LANCZOS)
    return img


# ---------------------------------------------------------------- audio
def synth_audio(path):
    sr = 48000
    t = np.arange(int(DURATION * sr)) / sr
    # chord progression, one chord per 12 s: Am9, Fmaj7, Cmaj7, G6
    chords = [
        [110.0, 164.81, 196.0, 246.94, 293.66],   # A2 E3 G3 B3 D4
        [87.31, 174.61, 220.0, 261.63, 329.63],   # F2 F3 A3 C4 E4
        [130.81, 196.0, 246.94, 293.66, 329.63],  # C3 G3 B3 D4 E4
        [98.0, 196.0, 246.94, 293.66, 369.99],    # G2 G3 B3 D4 F#4
    ]
    y = np.zeros_like(t)
    for ci, chord in enumerate(chords):
        seg = (t >= ci * 12) & (t < (ci + 1) * 12)
        tt = t - ci * 12
        env = np.minimum(1.0, tt / 3.0) * np.minimum(1.0, (12 - tt) / 3.0)
        env = np.clip(env, 0, 1) ** 1.5
        for f in chord:
            y[seg] += (np.sin(2 * np.pi * f * t[seg]) * 0.16
                       + np.sin(2 * np.pi * f * 2.0 * t[seg]) * 0.05
                       + np.sin(2 * np.pi * f * 0.5 * t[seg]) * 0.10) * env[seg]
    # shimmer arpeggio, slow pentatonic sparkle
    notes = [440.0, 523.25, 587.33, 659.25, 783.99, 880.0, 1046.5]
    arp = np.zeros_like(t)
    step = 0.5
    for k in range(int(DURATION / step)):
        f = notes[(k * 3 + 1) % len(notes)] * (2 if k % 8 == 6 else 1)
        s0 = int(k * step * sr)
        s1 = min(len(t), s0 + int(0.9 * sr))
        tt = np.arange(s1 - s0) / sr
        arp[s0:s1] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 2.2) * 0.10
    y += arp
    # soft airy noise swell at shot changes
    noise = rng.normal(0, 1, len(t))
    y += noise * 0.008
    # gentle stereo widening
    left = y * 0.9 + np.roll(y, 240) * 0.12
    right = y * 0.9 + np.roll(y, -240) * 0.12
    stereo = np.stack([left, right], axis=1)
    stereo = stereo / np.max(np.abs(stereo)) * 0.75
    pcm = (stereo * 32767).astype(np.int16)
    import wave
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    print("audio written:", path)


# ---------------------------------------------------------------- main
def run(cmd):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def main():
    os.makedirs(FRAMES_DIR, exist_ok=True)
    only = os.environ.get("SHOT_ONLY")
    only = int(only) if only is not None else None
    for f in range(FRAMES):
        gt = f / FPS
        shot = min(N_SHOTS - 1, int(gt // SHOT))
        if only is not None and shot != only:
            continue
        u = (gt - shot * SHOT) / SHOT
        img = render_frame(shot, u, gt)
        img.save(os.path.join(FRAMES_DIR, f"f{f:04d}.png"))
        if f % 48 == 0:
            print(f"frame {f}/{FRAMES} shot {shot}")
    print("frames done")
    synth_audio(os.path.join(OUT, "audio.wav"))
    run([
        "ffmpeg", "-v", "error", "-y",
        "-framerate", str(FPS), "-i", os.path.join(FRAMES_DIR, "f%04d.png"),
        "-i", os.path.join(OUT, "audio.wav"),
        "-vf", "scale=1080:1920",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium",
        "-c:a", "aac", "-b:a", "128k", "-shortest",
        os.path.join(OUT, "video.mp4"),
    ])
    print("video written:", os.path.join(OUT, "video.mp4"))


if __name__ == "__main__":
    main()
