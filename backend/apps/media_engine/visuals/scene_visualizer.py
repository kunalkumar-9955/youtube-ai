import os
import logging
from typing import Dict, Any, Optional
from PIL import Image, ImageDraw, ImageFont
from .thumbnail_generator import get_font, wrap_text, draw_linear_gradient, draw_shaped_text_region

logger = logging.getLogger('tubepilot.media.scene_visuals')

def generate_scene_card(
    scene_number: int,
    total_scenes: int,
    visual_cue: str,
    audio_narration: str,
    duration_sec: float,
    output_path: str,
    format_type: str = 'LONG_FORM'
) -> Dict[str, Any]:
    """
    Renders a production slide image representing an individual scene cut.
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    if format_type.upper() == 'SHORTS':
        width, height = 1080, 1920
        title_font_size = 46
        sub_font_size = 36
    else:
        width, height = 1280, 720
        title_font_size = 38
        sub_font_size = 26

    # Modern dark cinematic slate background
    img = Image.new('RGB', (width, height), color=(12, 14, 20))
    draw = ImageDraw.Draw(img)

    # 1. Subtle Radial / Gradient glow
    draw_linear_gradient(draw, (width, height), (10, 12, 18), (28, 34, 50))

    # 2. Header Bar: Scene Index + Duration
    pad = 50
    header_font = get_font(24, bold=True)
    scene_header = f"SCENE {scene_number:02d} / {total_scenes:02d}"
    draw.text((pad, 40), scene_header, font=header_font, fill=(255, 45, 85))

    duration_str = f"TIME: {duration_sec:.1f}s"
    dur_bbox = draw.textbbox((0, 0), duration_str, font=header_font)
    draw.text((width - pad - (dur_bbox[2] - dur_bbox[0]), 40), duration_str, font=header_font, fill=(0, 210, 255))

    # 3. Visual Cue Slate Card (Center Area)
    card_y = 100
    card_h = height - 260
    draw.rounded_rectangle(
        [(pad, card_y), (width - pad, card_y + card_h)],
        radius=16,
        fill=(18, 22, 32),
        outline=(50, 65, 95),
        width=2
    )

    # Cue Label
    label_font = get_font(20, bold=True)
    draw.text((pad + 30, card_y + 25), "DIRECTOR'S VISUAL CUE & B-ROLL INSTRUCTION:", font=label_font, fill=(160, 175, 200))

    # Visual Cue Text (use GDI+ Indic shaping when Devanagari present on Windows)
    has_devanagari_cue = any('\u0900' <= c <= '\u097f' for c in (visual_cue or ''))
    max_w = width - (pad * 2) - 60
    if has_devanagari_cue and draw_shaped_text_region(
        img,
        (pad + 30, card_y + 80, max_w, card_h - 100),
        visual_cue,
        font_size=title_font_size,
        bold=True,
        color_rgb=(255, 255, 255),
    ):
        pass
    else:
        cue_font = get_font(title_font_size, bold=True, prefer_devanagari=has_devanagari_cue)
        cue_lines = wrap_text(visual_cue, cue_font, max_w, draw)[:5]
        text_y = card_y + 80
        for line in cue_lines:
            line_bbox = draw.textbbox((0, 0), line, font=cue_font)
            draw.text((pad + 30, text_y), line, font=cue_font, fill=(255, 255, 255))
            text_y += (line_bbox[3] - line_bbox[1]) + 14

    # 4. Subtitle / Voiceover Lower-Third Bar
    sub_y = height - 130
    draw.rectangle([(0, sub_y), (width, height)], fill=(0, 0, 0))
    draw.line([(0, sub_y), (width, sub_y)], fill=(255, 45, 85), width=3)

    has_devanagari_sub = any('\u0900' <= c <= '\u097f' for c in (audio_narration or ''))
    if has_devanagari_sub and draw_shaped_text_region(
        img,
        (pad, sub_y + 16, width - (pad * 2), 108),
        f'VOICEOVER: "{audio_narration}"',
        font_size=sub_font_size,
        bold=False,
        color_rgb=(240, 240, 240),
    ):
        pass
    else:
        sub_font = get_font(sub_font_size, bold=False, prefer_devanagari=has_devanagari_sub)
        sub_lines = wrap_text(f'VOICEOVER: "{audio_narration}"', sub_font, width - (pad * 2), draw)[:2]
        line_y = sub_y + 18
        for line in sub_lines:
            draw.text((pad, line_y), line, font=sub_font, fill=(240, 240, 240))
            line_y += 36

    img.save(output_path, quality=95)
    file_size = os.path.getsize(output_path)

    return {
        'scene_number': scene_number,
        'format': format_type,
        'resolution': f"{width}x{height}",
        'file_path': output_path,
        'file_size_bytes': file_size,
    }

