import math
import os
import random
from typing import Tuple
from PIL import Image, ImageDraw, ImageFilter


def _blend(c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _detect_motif(hint_text: str, scene_number: int) -> str:
    low = (hint_text or "").lower()
    if any(k in low for k in ("नेत्र", "त्रिनेत्र", "third eye", "eye", "ajna")):
        return "THIRD_EYE"
    if any(k in low for k in ("नीलकंठ", "मंथन", "विष", "neelkanth", "manthan", "ocean")):
        return "NEELKANTH"
    if any(k in low for k in ("गंगा", "जटा", "ganga", "river", "gangadhara")):
        return "GANGA"
    if any(k in low for k in ("त्रिशूल", "trishul", "trident")):
        return "TRISHUL"
    if any(k in low for k in ("डमरू", "damru", "damaru", "नाद", "drum", "sound")):
        return "DAMRU"
    if any(k in low for k in ("सब्सक्राइब", "सारांश", "मंदिर", "temple", "kailash", "outro", "subscribe")):
        return "TEMPLE_OUTRO"
    if any(k in low for k in ("शिव", "महादेव", "shiva", "mahadev")):
        return "SHIVA_INTRO"
    motifs = ("EDITORIAL_ORBIT", "GOLDEN_HORIZON", "SACRED_GEOMETRY")
    return motifs[(scene_number - 1) % len(motifs)]


def generate_symbolic_artwork(
    output_path: str,
    hint_text: str = "",
    scene_number: int = 1,
    width: int = 1080,
    height: int = 1920,
) -> str:
    """
    Renders rich, full-bleed multi-layered procedural artwork (used when Wikimedia Commons
    is offline or has no matching permissive asset). Never emits a blank dark box.
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    motif = _detect_motif(hint_text, scene_number)

    palettes = {
        "SHIVA_INTRO": ((12, 18, 48), (64, 38, 92), (255, 195, 90)),
        "THIRD_EYE": ((18, 10, 38), (92, 24, 62), (255, 165, 65)),
        "NEELKANTH": ((8, 28, 66), (18, 90, 145), (105, 225, 255)),
        "GANGA": ((10, 24, 54), (24, 82, 130), (165, 235, 255)),
        "TRISHUL": ((30, 12, 16), (118, 36, 22), (255, 200, 95)),
        "DAMRU": ((28, 16, 12), (108, 52, 24), (255, 210, 110)),
        "TEMPLE_OUTRO": ((26, 14, 34), (138, 64, 34), (255, 215, 120)),
        "EDITORIAL_ORBIT": ((10, 22, 42), (24, 78, 122), (80, 225, 255)),
        "GOLDEN_HORIZON": ((24, 18, 42), (112, 58, 72), (255, 190, 95)),
        "SACRED_GEOMETRY": ((14, 30, 36), (34, 96, 98), (130, 245, 200)),
    }
    top_col, mid_col, glow_col = palettes.get(motif, palettes["EDITORIAL_ORBIT"])

    img = Image.new("RGB", (width, height), top_col)
    draw = ImageDraw.Draw(img)

    # Rich vertical sky/atmosphere gradient
    for y in range(height):
        t = y / float(height)
        col = _blend(top_col, mid_col, math.sin(t * math.pi * 0.85))
        draw.line([(0, y), (width, y)], fill=col)

    # Celestial radial glow
    cx, cy = width // 2, int(height * 0.42)
    aura = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    adraw = ImageDraw.Draw(aura)
    for step in range(18, 0, -1):
        rad = int(min(width, height) * (0.045 * step))
        alpha = int(28 * (19 - step) / 18)
        adraw.ellipse(
            [(cx - rad, cy - rad), (cx + rad, cy + rad)],
            fill=(glow_col[0], glow_col[1], glow_col[2], alpha),
        )
    aura = aura.filter(ImageFilter.GaussianBlur(radius=28))
    img = Image.alpha_composite(img.convert("RGBA"), aura).convert("RGB")
    draw = ImageDraw.Draw(img)

    # Subtle starlight
    rng = random.Random(scene_number * 997 + sum(ord(c) for c in motif))
    for _ in range(95):
        sx = rng.randint(10, width - 10)
        sy = rng.randint(10, int(height * 0.65))
        sr = rng.choice((1, 2, 2, 3))
        b = rng.randint(175, 255)
        draw.ellipse([(sx - sr, sy - sr), (sx + sr, sy + sr)], fill=(b, b, 255))

    # Sacred mandala rings in background
    for mult in (0.36, 0.28, 0.21):
        r = int(width * mult)
        draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)], outline=glow_col, width=3)

    # Motif-specific foreground illustration elements
    if motif == "THIRD_EYE":
        # Stylized luminous Trinetra + crescent + three horizontal Tripundra lines
        for offset_y in (-170, -142, -114):
            draw.line([(cx - 190, cy + offset_y), (cx + 190, cy + offset_y)], fill=(235, 240, 255), width=12)
        ew, eh = 135, 240
        draw.ellipse([(cx - ew, cy - eh), (cx + ew, cy + eh)], fill=(255, 235, 190), outline=(255, 120, 40), width=10)
        draw.ellipse([(cx - 72, cy - 110), (cx + 72, cy + 110)], fill=(255, 110, 35))
        draw.ellipse([(cx - 28, cy - 42), (cx + 28, cy + 42)], fill=(255, 250, 225))
    elif motif == "NEELKANTH":
        # Ocean waves + luminous cobalt-cyan glow aura + rising crescent moon
        draw.arc([(cx + 120, cy - 320), (cx + 290, cy - 150)], start=40, end=270, fill=(245, 250, 255), width=16)
        for wy in range(int(height * 0.56), int(height * 0.85), 42):
            pts = []
            for wx in range(0, width + 40, 40):
                pts.append((wx, wy + int(18 * math.sin(wx * 0.015 + wy * 0.1))))
            draw.line(pts, fill=(130, 230, 255), width=6)
        draw.ellipse([(cx - 110, cy - 110), (cx + 110, cy + 110)], fill=(45, 140, 255), outline=(195, 245, 255), width=10)
    elif motif == "GANGA":
        # Himalayan mountain peaks + silver-blue cascading Ganga stream
        peaks = [(-40, int(height * 0.72)), (int(width * 0.25), int(height * 0.44)), (int(width * 0.52), int(height * 0.34)), (int(width * 0.78), int(height * 0.48)), (width + 40, int(height * 0.72))]
        draw.polygon(peaks, fill=(22, 42, 72), outline=(165, 220, 255))
        for dx in (-26, 0, 26):
            stream = [(cx + dx + int(45 * math.sin(i * 0.35)), int(height * 0.34) + i * 48) for i in range(14)]
            draw.line(stream, fill=(175, 240, 255), width=14)
    elif motif == "TRISHUL":
        # Glowing golden/steel Trishul silhouette
        shaft_top, shaft_bot = int(height * 0.22), int(height * 0.78)
        draw.line([(cx, shaft_top), (cx, shaft_bot)], fill=glow_col, width=22)
        draw.polygon([(cx, shaft_top - 65), (cx - 32, shaft_top + 25), (cx + 32, shaft_top + 25)], fill=glow_col)
        draw.arc([(cx - 190, shaft_top + 10), (cx + 190, shaft_top + 260)], start=0, end=180, fill=glow_col, width=20)
        draw.polygon([(cx - 190, shaft_top - 10), (cx - 216, shaft_top + 135), (cx - 165, shaft_top + 135)], fill=glow_col)
        draw.polygon([(cx + 190, shaft_top - 10), (cx + 165, shaft_top + 135), (cx + 216, shaft_top + 135)], fill=glow_col)
    elif motif == "DAMRU":
        # Hourglass Damru drum + concentric rhythmic sound waves
        for rw in (280, 360, 440):
            draw.ellipse([(cx - rw, cy - rw), (cx + rw, cy + rw)], outline=(255, 210, 120), width=4)
        top_poly = [(cx - 170, cy - 170), (cx + 170, cy - 170), (cx + 35, cy), (cx - 35, cy)]
        bot_poly = [(cx - 35, cy), (cx + 35, cy), (cx + 170, cy + 170), (cx - 170, cy + 170)]
        draw.polygon(top_poly, fill=(180, 92, 36), outline=glow_col)
        draw.polygon(bot_poly, fill=(180, 92, 36), outline=glow_col)
        draw.rectangle([(cx - 48, cy - 22), (cx + 48, cy + 22)], fill=glow_col)
    elif motif == "TEMPLE_OUTRO":
        # Golden Himalayan temple silhouette + radiant sunrise aura
        base_y = int(height * 0.72)
        peaks = [(0, base_y), (width * 0.22, base_y - 260), (width * 0.5, base_y - 180), (width * 0.8, base_y - 280), (width, base_y)]
        draw.polygon([(int(x), int(y)) for x, y in peaks], fill=(32, 22, 48))
        shikhara = [(cx - 130, base_y), (cx - 90, base_y - 240), (cx, base_y - 360), (cx + 90, base_y - 240), (cx + 130, base_y)]
        draw.polygon(shikhara, fill=(215, 145, 55), outline=(255, 225, 140))
        draw.rectangle([(cx - 180, base_y), (cx + 180, base_y + 110)], fill=(48, 28, 22), outline=glow_col, width=4)
    else:
        # SHIVA_INTRO / general meditative horizon silhouette + crescent moon + Kailash peak
        base_y = int(height * 0.74)
        kailash = [(0, height), (0, base_y), (int(width * 0.28), int(height * 0.48)), (cx, int(height * 0.36)), (int(width * 0.74), int(height * 0.50)), (width, base_y), (width, height)]
        draw.polygon(kailash, fill=(24, 30, 56), outline=glow_col)
        draw.arc([(cx - 75, int(height * 0.22)), (cx + 75, int(height * 0.32))], start=20, end=230, fill=(255, 240, 200), width=12)

    img.save(output_path, quality=95)
    return output_path
