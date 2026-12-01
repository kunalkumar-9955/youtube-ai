import os
import math
import logging
from typing import Dict, Any, Optional, Tuple
from PIL import Image, ImageDraw, ImageFont, ImageFilter

logger = logging.getLogger('tubepilot.media.thumbnails')

THEMES = {
    'RED_CYBER': {
        'bg_start': (20, 5, 10),
        'bg_end': (140, 10, 30),
        'accent': (255, 45, 85),
        'text': (255, 255, 255),
        'badge_bg': (255, 45, 85),
        'badge_text': (255, 255, 255),
    },
    'ELECTRIC_BLUE': {
        'bg_start': (5, 15, 35),
        'bg_end': (15, 60, 140),
        'accent': (0, 210, 255),
        'text': (255, 255, 255),
        'badge_bg': (0, 210, 255),
        'badge_text': (10, 20, 35),
    },
    'SUNSET_AMBER': {
        'bg_start': (30, 15, 5),
        'bg_end': (160, 70, 10),
        'accent': (255, 170, 0),
        'text': (255, 255, 255),
        'badge_bg': (255, 170, 0),
        'badge_text': (20, 10, 5),
    },
    'OBSIDIAN_TECH': {
        'bg_start': (10, 12, 16),
        'bg_end': (35, 40, 55),
        'accent': (50, 230, 140),
        'text': (245, 245, 250),
        'badge_bg': (50, 230, 140),
        'badge_text': (10, 25, 15),
    }
}

def get_font(size: int, bold: bool = True, prefer_devanagari: bool = False) -> ImageFont.ImageFont:
    """Loads system font on Windows with Devanagari (Nirmala.ttc) and graceful fallback."""
    font_candidates = []
    if prefer_devanagari:
        font_candidates.append((r"C:\Windows\Fonts\Nirmala.ttc", 1 if bold else 0))
    font_candidates.extend([
        (r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf", 0),
        (r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf", 0),
        (r"C:\Windows\Fonts\Nirmala.ttc", 0),
        (r"C:\Windows\Fonts\calibrib.ttf" if bold else r"C:\Windows\Fonts\calibri.ttf", 0),
    ])
    for p, idx in font_candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size=size, index=idx)
            except Exception:
                try:
                    return ImageFont.truetype(p, size=size)
                except Exception:
                    pass
    return ImageFont.load_default()

def draw_linear_gradient(draw: ImageDraw.ImageDraw, size: Tuple[int, int], start_color: Tuple, end_color: Tuple):
    """Fills canvas with vertical-diagonal smooth color gradient."""
    width, height = size
    for y in range(height):
        factor = y / float(height)
        r = int(start_color[0] + (end_color[0] - start_color[0]) * factor)
        g = int(start_color[1] + (end_color[1] - start_color[1]) * factor)
        b = int(start_color[2] + (end_color[2] - start_color[2]) * factor)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

def wrap_text(text: str, font: ImageFont.ImageFont, max_width: int, draw: ImageDraw.ImageDraw) -> list:
    """Splits headline into visually balanced lines that fit thumbnail bounds."""
    words = text.split()
    lines = []
    current_line = []

    for word in words:
        test_line = " ".join(current_line + [word])
        bbox = draw.textbbox((0, 0), test_line, font=font)
        line_width = bbox[2] - bbox[0]
        if line_width <= max_width:
            current_line.append(word)
        else:
            if current_line:
                lines.append(" ".join(current_line))
            current_line = [word]
    if current_line:
        lines.append(" ".join(current_line))
    return lines

def generate_thumbnail(
    title: str,
    output_path: str,
    format_type: str = 'LONG_FORM', # 'LONG_FORM' (16:9) or 'SHORTS' (9:16)
    theme_name: str = 'RED_CYBER',
    badge_label: Optional[str] = 'AI GUIDE',
    channel_name: Optional[str] = 'TubePilot Studio'
) -> Dict[str, Any]:
    """
    Generates high-CTR thumbnail with bold contrast, category badge, and gradient backdrop.
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    theme = THEMES.get(theme_name, THEMES['RED_CYBER'])

    if format_type.upper() == 'SHORTS':
        width, height = 1080, 1920
        font_size = 80
        badge_font_size = 40
    else:
        width, height = 1280, 720
        font_size = 64
        badge_font_size = 28

    img = Image.new('RGB', (width, height), color=theme['bg_start'])
    draw = ImageDraw.Draw(img)

    # 1. Background Gradient
    draw_linear_gradient(draw, (width, height), theme['bg_start'], theme['bg_end'])

    # 2. Tech Grid Lines / Modern Glow Border
    draw.rectangle(
        [(24, 24), (width - 24, height - 24)],
        outline=theme['accent'],
        width=4
    )

    # 3. Badge Pill
    margin_x = 70
    current_y = 70
    badge_font = get_font(badge_font_size, bold=True)
    display_badge = badge_label.upper() if badge_label else 'TUBEPILOT AI'
    
    badge_bbox = draw.textbbox((0, 0), display_badge, font=badge_font)
    badge_w = badge_bbox[2] - badge_bbox[0] + 36
    badge_h = badge_bbox[3] - badge_bbox[1] + 18
    
    draw.rounded_rectangle(
        [(margin_x, current_y), (margin_x + badge_w, current_y + badge_h)],
        radius=10,
        fill=theme['badge_bg']
    )
    draw.text(
        (margin_x + 18, current_y + 8),
        display_badge,
        font=badge_font,
        fill=theme['badge_text']
    )

    current_y += badge_h + 40

    # 4. Bold Headline Text with High-Contrast Drop Shadow
    has_devanagari_title = any('\u0900' <= c <= '\u097f' for c in (title or ''))
    title_font = get_font(font_size, bold=True, prefer_devanagari=has_devanagari_title)
    max_text_width = width - (margin_x * 2) - 40
    display_title = title if has_devanagari_title else title.upper()
    lines = wrap_text(display_title, title_font, max_text_width, draw)

    # Limit to top 4 lines
    lines = lines[:4]

    for line in lines:
        line_bbox = draw.textbbox((0, 0), line, font=title_font)
        line_h = line_bbox[3] - line_bbox[1]
        
        # Drop shadow
        draw.text((margin_x + 4, current_y + 4), line, font=title_font, fill=(0, 0, 0))
        # Main text
        draw.text((margin_x, current_y), line, font=title_font, fill=theme['text'])
        current_y += line_h + 18

    # 5. Channel Branding / Watermark at bottom
    if channel_name:
        has_devanagari_chan = any('\u0900' <= c <= '\u097f' for c in (channel_name or ''))
        brand_font = get_font(24, bold=False, prefer_devanagari=has_devanagari_chan)
        brand_text = f"▶ {channel_name if has_devanagari_chan else channel_name.upper()}"
        draw.text(
            (margin_x, height - 70),
            brand_text,
            font=brand_font,
            fill=theme['accent']
        )

    img.save(output_path, quality=95)
    file_size = os.path.getsize(output_path)

    return {
        'success': True,
        'format': format_type,
        'resolution': f"{width}x{height}",
        'theme': theme_name,
        'file_path': output_path,
        'file_size_bytes': file_size,
    }

