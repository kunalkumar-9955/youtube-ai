import logging
import os
import re
from typing import Any, Dict, Optional, Set, Tuple
from PIL import Image, ImageDraw, ImageOps

from .asset_resolver import resolve_scene_visual_asset
from .thumbnail_generator import draw_shaped_text_region, get_font, wrap_text

logger = logging.getLogger('tubepilot.media.scene_visuals')


def _extract_clean_scene_badge(
    visual_cue: str,
    audio_narration: str,
    topic_title: str,
    scene_number: int,
    total_scenes: int,
) -> str:
    """Extracts a clean viewer-facing title badge (never leaks developer/director prompts)."""
    narr = (audio_narration or '').strip()
    is_hi = any('\u0900' <= c <= '\u097f' for c in f"{narr} {topic_title}")

    # Check numbered point in narration: e.g. "1. तीसरा नेत्र (त्रिनेत्र): ..."
    m = re.match(r'^(\d+\.)\s*([^:—\-\n]+)', narr)
    if m:
        num = m.group(1)
        heading = m.group(2).strip()
        return f"{num} {heading}"[:48]

    # Check quoted point heading in visual_cue: e.g. "बिंदु 3: 'जटाओं में गंगा का स्थान' ..."
    m_q = re.search(r"'([^']{3,45})'", visual_cue or '')
    if m_q:
        return m_q.group(1).strip()

    if scene_number == 1:
        if topic_title:
            return topic_title[:46]
        return "प्रस्तावना" if is_hi else "Introduction"

    if scene_number >= total_scenes:
        if 'शिव' in f"{narr} {topic_title}":
            return "ॐ नमः शिवाय • सार एवं संदेश"
        return "सार एवं संदेश" if is_hi else "Key Takeaway"

    clean_cue = re.sub(r'(?:बिंदु\s*\d+\s*:|Point\s*\d+\s*:|DIRECTOR.?S|VISUAL\s*CUE|B-ROLL).*', '', visual_cue or '', flags=re.IGNORECASE).strip()
    if clean_cue and len(clean_cue) >= 4:
        return clean_cue[:44]
    return f"अध्याय {scene_number}" if is_hi else f"Chapter {scene_number}"


def _prepare_clean_subtitle(audio_narration: str) -> str:
    """Strips cue prefixes/numbers if overly noisy while keeping exact spoken narration readable."""
    text = (audio_narration or '').strip()
    text = re.sub(r'^(?:VOICEOVER\s*:\s*|SCENE\s*\d+\s*:\s*)', '', text, flags=re.IGNORECASE).strip()
    return text.strip('"').strip()


def _render_hud_overlay(
    width: int,
    height: int,
    badge_title: str,
    subtitle_text: str,
    format_type: str = 'SHORTS',
) -> Image.Image:
    """
    Creates a transparent RGBA overlay keeping the central ~65% visual artwork open,
    with subtle top/bottom contrast scrims, clean heading pill, and shaped subtitle card.
    """
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    is_shorts = format_type.upper() == 'SHORTS'
    pad = 48 if is_shorts else 56

    # Top scrim (subtle gradient fading cleanly out by 18% height)
    top_scrim_h = int(height * 0.19)
    for y in range(top_scrim_h):
        alpha = int(175 * ((1.0 - (y / float(top_scrim_h))) ** 1.3))
        draw.line([(0, y), (width, y)], fill=(8, 10, 18, alpha))

    # Bottom scrim (subtle gradient rising from bottom 30%)
    bot_scrim_h = int(height * 0.30)
    bot_start = height - bot_scrim_h
    for i in range(bot_scrim_h):
        alpha = int(210 * ((i / float(bot_scrim_h)) ** 1.15))
        draw.line([(0, bot_start + i), (width, bot_start + i)], fill=(8, 10, 18, alpha))

    # Top Title Pill
    badge_w = width - (pad * 2)
    badge_h = 84 if is_shorts else 66
    badge_y = 58 if is_shorts else 30
    draw.rounded_rectangle(
        [(pad, badge_y), (pad + badge_w, badge_y + badge_h)],
        radius=20,
        fill=(14, 18, 30, 195),
        outline=(255, 195, 90, 210),
        width=2,
    )
    has_deva_badge = any('\u0900' <= c <= '\u097f' for c in badge_title)
    badge_font_size = 34 if is_shorts else 28
    if not (has_deva_badge and draw_shaped_text_region(
        overlay,
        (pad + 18, badge_y + 14, badge_w - 36, badge_h - 18),
        badge_title,
        font_size=badge_font_size,
        bold=True,
        color_rgb=(255, 225, 145),
        shadow=True,
        align='center',
    )):
        b_font = get_font(badge_font_size, bold=True, prefer_devanagari=has_deva_badge)
        lines = wrap_text(badge_title, b_font, badge_w - 36, draw)[:1]
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=b_font)
            tw = bbox[2] - bbox[0]
            draw.text((pad + (badge_w - tw) // 2, badge_y + 18), line, font=b_font, fill=(255, 225, 145))

    # Bottom Synchronized Subtitle Box (clean, readable, zero "VOICEOVER:" label)
    if subtitle_text:
        sub_box_h = 210 if is_shorts else 135
        sub_box_y = height - sub_box_h - (68 if is_shorts else 32)
        draw.rounded_rectangle(
            [(pad, sub_box_y), (width - pad, sub_box_y + sub_box_h)],
            radius=22,
            fill=(10, 13, 24, 212),
            outline=(255, 185, 75, 180),
            width=2,
        )
        has_deva_sub = any('\u0900' <= c <= '\u097f' for c in subtitle_text)
        sub_font_size = 38 if is_shorts else 28
        if not (has_deva_sub and draw_shaped_text_region(
            overlay,
            (pad + 24, sub_box_y + 18, width - (pad * 2) - 48, sub_box_h - 28),
            subtitle_text,
            font_size=sub_font_size,
            bold=True,
            color_rgb=(250, 252, 255),
            shadow=True,
            align='center',
        )):
            s_font = get_font(sub_font_size, bold=True, prefer_devanagari=has_deva_sub)
            s_lines = wrap_text(subtitle_text, s_font, width - (pad * 2) - 48, draw)[:3]
            ly = sub_box_y + 22
            for line in s_lines:
                bbox = draw.textbbox((0, 0), line, font=s_font)
                tw = bbox[2] - bbox[0]
                draw.text(((width - tw) // 2, ly), line, font=s_font, fill=(250, 252, 255))
                ly += (bbox[3] - bbox[1]) + 10

    return overlay


def generate_scene_card(
    scene_number: int,
    total_scenes: int,
    visual_cue: str,
    audio_narration: str,
    duration_sec: float,
    output_path: str,
    format_type: str = 'LONG_FORM',
    topic_title: str = '',
    artwork_path: Optional[str] = None,
    used_urls: Optional[Set[str]] = None,
    force_offline: bool = False,
) -> Dict[str, Any]:
    """
    Renders a full-screen visual scene composition using verified Wikimedia Commons artwork
    or rich local symbolic illustration, paired with clean shaped Hindi/English overlays
    and transparent HUD layer for FFmpeg Ken Burns motion assembly.
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    width, height = (1080, 1920) if format_type.upper() == 'SHORTS' else (1280, 720)

    # 1. Resolve real artwork asset (cached Wikimedia Commons or rich procedural artwork)
    asset_meta: Dict[str, Any] = {}
    if artwork_path and os.path.exists(artwork_path):
        resolved_art_path = artwork_path
        asset_meta = {'asset_mode': 'SUPPLIED_ARTWORK', 'local_path': artwork_path}
    else:
        asset_meta = resolve_scene_visual_asset(
            scene_number=scene_number,
            visual_cue=visual_cue,
            narration=audio_narration,
            topic_title=topic_title,
            format_type=format_type,
            output_dir=os.path.join(os.path.dirname(os.path.abspath(output_path)), 'assets'),
            used_urls=used_urls,
            force_offline=force_offline,
        )
        resolved_art_path = asset_meta['local_path']

    # 2. Prepare crisp high-res fitted background image (1.25x target dims for smooth Ken Burns zoompan)
    bg_w, bg_h = (1350, 2400) if format_type.upper() == 'SHORTS' else (1600, 900)
    bg_dir = os.path.dirname(os.path.abspath(output_path))
    stem = os.path.splitext(os.path.basename(output_path))[0]
    bg_fitted_path = os.path.join(bg_dir, f"{stem}_bg.jpg")
    overlay_path = os.path.join(bg_dir, f"{stem}_overlay.png")

    with Image.open(resolved_art_path) as raw_im:
        raw_rgb = raw_im.convert("RGB")
        # Slight upward centering keeps faces/sculptures above bottom subtitle overlay
        fitted_bg = ImageOps.fit(raw_rgb, (bg_w, bg_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.36))
        fitted_bg.save(bg_fitted_path, quality=95)
        preview_bg = fitted_bg.resize((width, height), Image.Resampling.LANCZOS).convert("RGBA")

    # 3. Render transparent overlay HUD (title pill + clean subtitle, ZERO raw cues)
    badge_title = _extract_clean_scene_badge(visual_cue, audio_narration, topic_title, scene_number, total_scenes)
    subtitle_text = _prepare_clean_subtitle(audio_narration)
    overlay_rgba = _render_hud_overlay(width, height, badge_title, subtitle_text, format_type=format_type)
    overlay_rgba.save(overlay_path)

    # 4. Save composed still preview frame (for contact sheet, validation & thumbnail reference)
    composed = Image.alpha_composite(preview_bg, overlay_rgba).convert("RGB")
    composed.save(output_path, quality=95)
    file_size = os.path.getsize(output_path)

    return {
        'scene_number': scene_number,
        'format': format_type,
        'resolution': f"{width}x{height}",
        'file_path': output_path,
        'artwork_path': bg_fitted_path,
        'raw_source_path': resolved_art_path,
        'overlay_path': overlay_path,
        'badge_title': badge_title,
        'file_size_bytes': file_size,
        'asset_metadata': asset_meta,
    }
