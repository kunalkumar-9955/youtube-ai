import logging
import os
import re
from typing import Any, Dict, Optional, Set
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from .asset_resolver import resolve_scene_visual_asset
from .thumbnail_generator import draw_shaped_text_region, get_font, wrap_text

logger = logging.getLogger('tubepilot.media.scene_visuals')


def _truncate_clean(text: str, max_chars: int = 44) -> str:
    txt = (text or '').strip()
    if len(txt) <= max_chars:
        return txt
    cut = txt[:max_chars]
    # Trim back to last space so we never split mid-word or mid-matra
    if ' ' in cut:
        cut = cut.rsplit(' ', 1)[0].strip()
    return cut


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

    m = re.match(r'^(\d+\.)\s*([^:—\-\n]+)', narr)
    if m:
        num = m.group(1)
        heading = m.group(2).strip()
        return _truncate_clean(f"{num} {heading}", 44)

    m_q = re.search(r"'([^']{3,45})'", visual_cue or '')
    if m_q:
        return _truncate_clean(m_q.group(1).strip(), 44)

    if scene_number == 1:
        if topic_title:
            return _truncate_clean(topic_title, 44)
        return "प्रस्तावना" if is_hi else "Introduction"

    if scene_number >= total_scenes:
        if 'शिव' in f"{narr} {topic_title}":
            return "ॐ नमः शिवाय • सार एवं संदेश"
        return "सार एवं संदेश" if is_hi else "Key Takeaway"

    clean_cue = re.sub(r'(?:बिंदु\s*\d+\s*:|Point\s*\d+\s*:|DIRECTOR.?S|VISUAL\s*CUE|B-ROLL).*', '', visual_cue or '', flags=re.IGNORECASE).strip()
    if clean_cue and len(clean_cue) >= 4:
        return _truncate_clean(clean_cue, 44)
    return f"अध्याय {scene_number}" if is_hi else f"Chapter {scene_number}"


def _prepare_clean_subtitle(audio_narration: str) -> str:
    text = (audio_narration or '').strip()
    text = re.sub(r'^(?:VOICEOVER\s*:\s*|SCENE\s*\d+\s*:\s*)', '', text, flags=re.IGNORECASE).strip()
    return text.strip('"').strip()


def _render_hud_overlay(
    width: int,
    height: int,
    badge_title: str,
    subtitle_text: str,
    format_type: str = 'SHORTS',
    is_illustration: bool = False,
) -> Image.Image:
    """
    Creates a transparent RGBA overlay keeping the central ~65% visual artwork open,
    with subtle top/bottom contrast scrims, clean heading pill, and shaped subtitle card.
    """
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    is_shorts = format_type.upper() == 'SHORTS'
    pad = 48 if is_shorts else 56

    top_scrim_h = int(height * 0.18)
    for y in range(top_scrim_h):
        alpha = int(170 * ((1.0 - (y / float(top_scrim_h))) ** 1.3))
        draw.line([(0, y), (width, y)], fill=(8, 10, 18, alpha))

    bot_scrim_h = int(height * 0.28)
    bot_start = height - bot_scrim_h
    for i in range(bot_scrim_h):
        alpha = int(205 * ((i / float(bot_scrim_h)) ** 1.15))
        draw.line([(0, bot_start + i), (width, bot_start + i)], fill=(8, 10, 18, alpha))

    # Top Title Pill
    badge_w = width - (pad * 2)
    badge_h = 84 if is_shorts else 66
    badge_y = 54 if is_shorts else 28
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

    # Explicit disclosure badge when local generated illustration is used (never disguise as photo)
    if is_illustration:
        tag_font = get_font(18, bold=True)
        tag_text = "ILLUSTRATION"
        tb = draw.textbbox((0, 0), tag_text, font=tag_font)
        tw = tb[2] - tb[0] + 22
        th = tb[3] - tb[1] + 12
        tx = width - pad - tw
        ty = badge_y + badge_h + 12
        draw.rounded_rectangle([(tx, ty), (tx + tw, ty + th)], radius=8, fill=(20, 24, 38, 190), outline=(140, 180, 240, 180), width=1)
        draw.text((tx + 11, ty + 5), tag_text, font=tag_font, fill=(200, 220, 255))

    # Bottom Synchronized Subtitle Box
    if subtitle_text:
        sub_box_h = 210 if is_shorts else 135
        sub_box_y = height - sub_box_h - (64 if is_shorts else 30)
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


def _compute_salient_centering(rgb_img: Image.Image) -> tuple[float, float]:
    """
    Estimates visual detail / subject centroid on an edge map so smart cropping keeps
    landmarks, deities, tridents, or focal objects centered instead of clipping them.
    """
    try:
        small = rgb_img.resize((64, 64), Image.Resampling.BILINEAR).convert("L").filter(ImageFilter.FIND_EDGES)
        px = list(small.get_flattened_data() if hasattr(small, 'get_flattened_data') else small.getdata())
        total_w = 0.0
        sum_x = 0.0
        sum_y = 0.0
        for idx, val in enumerate(px):
            if val < 12:
                continue
            y_i, x_i = divmod(idx, 64)
            # Favor central band slightly over extreme bottom margins (copyright/crowd edges)
            weight = float(val) * (0.75 if y_i > 54 else 1.0)
            total_w += weight
            sum_x += weight * (x_i / 63.0)
            sum_y += weight * (y_i / 63.0)
        if total_w > 0:
            cx = min(0.75, max(0.25, sum_x / total_w))
            cy = min(0.55, max(0.22, (sum_y / total_w) * 0.9))
            return (round(cx, 3), round(cy, 3))
    except Exception:
        pass
    return (0.5, 0.30)


def _compose_subject_preserving_background(
    raw_rgb: Image.Image,
    bg_w: int,
    bg_h: int,
    *,
    subject_type: str = '',
) -> Image.Image:
    """
    Renders a background image into (bg_w, bg_h) without cropping critical subject edges.
    Uses ambient blurred framing + contained centering whenever aspect-ratio crop loss exceeds
    22% (e.g., horizontal/square photos inside 9:16 Shorts) or for isolated OBJECT/ARTWORK frames,
    keeping prongs, drum cords, heads, and paintings completely intact inside the HUD-safe zone.
    """
    src_w, src_h = max(raw_rgb.width, 1), max(raw_rgb.height, 1)
    src_ratio = src_w / float(src_h)
    target_ratio = bg_w / float(bg_h)
    keep_frac = (target_ratio / src_ratio) if src_ratio > target_ratio else (src_ratio / target_ratio)
    crop_loss = 1.0 - keep_frac
    preserve_subject = (crop_loss > 0.22) or (subject_type.upper() in ('OBJECT', 'ARTWORK'))

    if not preserve_subject:
        centering = _compute_salient_centering(raw_rgb)
        return ImageOps.fit(raw_rgb, (bg_w, bg_h), method=Image.Resampling.LANCZOS, centering=centering)

    # Ambient blurred atmospheric canvas matching source palette
    backdrop = ImageOps.fit(raw_rgb, (bg_w, bg_h), method=Image.Resampling.BILINEAR)
    backdrop = backdrop.filter(ImageFilter.GaussianBlur(radius=34))
    backdrop = ImageEnhance.Brightness(backdrop).enhance(0.42).convert("RGBA")

    is_shorts = bg_h > bg_w
    if is_shorts:
        safe_box = (bg_w - 48, int(bg_h * 0.67))
        center_y = int(bg_h * 0.465)
    else:
        safe_box = (int(bg_w * 0.88), int(bg_h * 0.68))
        center_y = int(bg_h * 0.43)

    contained = ImageOps.contain(raw_rgb, safe_box, method=Image.Resampling.LANCZOS).convert("RGBA")
    cw, ch = contained.size
    paste_x = (bg_w - cw) // 2
    paste_y = max(int(bg_h * 0.115), min(center_y - ch // 2, int(bg_h * 0.80) - ch))

    # Subtle framing matte & warm accent border so isolated subjects read clearly
    shadow = Image.new("RGBA", (bg_w, bg_h), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rectangle(
        [(paste_x - 8, paste_y - 8), (paste_x + cw + 8, paste_y + ch + 8)],
        fill=(6, 8, 14, 150),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=12))
    backdrop = Image.alpha_composite(backdrop, shadow)
    backdrop.paste(contained, (paste_x, paste_y))

    bdraw = ImageDraw.Draw(backdrop)
    bdraw.rectangle(
        [(paste_x - 2, paste_y - 2), (paste_x + cw + 1, paste_y + ch + 1)],
        outline=(220, 185, 110, 160),
        width=2,
    )
    return backdrop.convert("RGB")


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
    used_hashes: Optional[Set[str]] = None,
    exclude_asset_ids: Optional[Set[str]] = None,
    force_offline: bool = False,
    custom_query: Optional[str] = None,
    category: Optional[str] = None,
    preset_asset_meta: Optional[Dict[str, Any]] = None,
    allow_fallback_on_fail: bool = True,
    diagnostics: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Renders a full-screen visual scene composition using intelligent free-source image
    selection (Wikimedia Commons / Wikipedia / NASA / Openverse / local illustration),
    smart subject crop, shaped Hindi/English overlays, and transparent HUD layer.
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    width, height = (1080, 1920) if format_type.upper() == 'SHORTS' else (1280, 720)

    if artwork_path and os.path.exists(artwork_path):
        resolved_art_path = artwork_path
        asset_meta = dict(preset_asset_meta or {'asset_mode': 'SUPPLIED_ARTWORK', 'local_path': artwork_path, 'license': 'LOCAL_CUSTOM'})
    else:
        asset_meta = resolve_scene_visual_asset(
            scene_number=scene_number,
            visual_cue=visual_cue,
            narration=audio_narration,
            topic_title=topic_title,
            format_type=format_type,
            output_dir=os.path.join(os.path.dirname(os.path.abspath(output_path)), 'assets'),
            used_urls=used_urls,
            used_hashes=used_hashes,
            exclude_asset_ids=exclude_asset_ids,
            force_offline=force_offline,
            custom_query=custom_query,
            category=category,
            total_scenes=total_scenes,
            allow_fallback_on_fail=allow_fallback_on_fail,
            diagnostics=diagnostics,
        )
        resolved_art_path = asset_meta['local_path']

    bg_w, bg_h = (1350, 2400) if format_type.upper() == 'SHORTS' else (1600, 900)
    bg_dir = os.path.dirname(os.path.abspath(output_path))
    stem = os.path.splitext(os.path.basename(output_path))[0]
    bg_fitted_path = os.path.join(bg_dir, f"{stem}_bg.jpg")
    overlay_path = os.path.join(bg_dir, f"{stem}_overlay.png")

    with Image.open(resolved_art_path) as raw_im:
        raw_rgb = raw_im.convert("RGB")
        fitted_bg = _compose_subject_preserving_background(
            raw_rgb,
            bg_w,
            bg_h,
            subject_type=str(asset_meta.get('subject_type') or ''),
        )
        fitted_bg.save(bg_fitted_path, quality=95)
        preview_bg = fitted_bg.resize((width, height), Image.Resampling.LANCZOS).convert("RGBA")

    badge_title = _extract_clean_scene_badge(visual_cue, audio_narration, topic_title, scene_number, total_scenes)
    subtitle_text = _prepare_clean_subtitle(audio_narration)
    overlay_rgba = _render_hud_overlay(
        width,
        height,
        badge_title,
        subtitle_text,
        format_type=format_type,
        is_illustration=bool(asset_meta.get('is_illustration', False)),
    )
    overlay_rgba.save(overlay_path)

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
