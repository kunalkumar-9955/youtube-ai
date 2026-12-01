import hashlib
import json
import logging
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx
from PIL import Image, ImageDraw, ImageOps, ImageStat

from .symbolic_illustrator import generate_symbolic_artwork

logger = logging.getLogger('tubepilot.media.assets')

WIKIMEDIA_COMMONS_API = "https://commons.wikimedia.org/w/api.php"
WIKIMEDIA_USER_AGENT = "TubePilotAI/1.0 (https://github.com/tubepilot; dev@tubepilot.local)"

ALLOWED_LICENSE_TOKENS = ('public domain', 'cc0', 'cc-by', 'cc by', 'pd-')
DISALLOWED_LICENSE_TOKENS = ('noncommercial', 'nc-', 'by-nc', 'nd', 'copyright', 'fair use', 'all rights reserved')


def get_asset_cache_dir() -> str:
    try:
        from django.conf import settings
        if settings.configured:
            base = os.path.abspath(os.path.join(settings.BASE_DIR, '..', 'media', 'asset_cache'))
            os.makedirs(base, exist_ok=True)
            return base
    except Exception:
        pass
    fallback = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'media', 'asset_cache'))
    os.makedirs(fallback, exist_ok=True)
    return fallback


def is_permissive_license(license_name: str) -> bool:
    """Strictly verifies Wikimedia license metadata is Public Domain, CC0, CC BY, or CC BY-SA."""
    low = (license_name or '').strip().lower()
    if not low:
        return False
    if any(bad in low for bad in DISALLOWED_LICENSE_TOKENS):
        return False
    return any(ok in low for ok in ALLOWED_LICENSE_TOKENS)


def build_scene_search_queries(
    visual_cue: str = '',
    narration: str = '',
    topic_title: str = '',
    scene_number: int = 1,
) -> List[str]:
    """Extracts prioritized Wikimedia Commons search queries for any scene topic."""
    combined = f"{visual_cue} {narration} {topic_title}".lower()
    queries: List[str] = []

    # Topic-aware cultural / domain visual mappings (Hindi + English)
    domain_rules = [
        (('तीसरा नेत्र', 'त्रिनेत्र', 'third eye'), ['Head of Shiva third eye', 'Brow Chakra Rajasthan', 'Shiva third eye']),
        (('नीलकंठ', 'हलाहल', 'मंथन', 'samudra manthan', 'neelkanth'), ['Churning of the ocean Manthan', 'Sagar Manthan', 'Samudra Manthan']),
        (('जटाओं', 'गंगा', 'gangadhara', 'ganga'), ['Elephanta Gangadhara', 'Gangadhara Elephanta', 'Shiva Ganga Visarjana']),
        (('त्रिशूल', 'trishul', 'trident'), ['Stone Trishul Pashupatinath', '11th century Trishul Shaivism', 'Trishul Shiva trident']),
        (('डमरू', 'नाद', 'damru', 'damaru'), ['Damaru instrument', 'Damaru MET', 'Nataraja Chola bronze']),
        (('सब्सक्राइब', 'सारांश', 'subscribe', 'outro', 'summary'), ['Kedarnath Temple', 'Mount Kailash', 'Shiva temple Himalaya']),
        (('भगवान शिव', 'महादेव', 'शिव', 'shiva', 'mahadev'), ['Lord Shiva statue Murdeshwar', 'MAHAKAL LOK UJJAIN', 'Standing Shiva Mahadeva Kashmir']),
    ]
    for keywords, mapped in domain_rules:
        if any(kw in combined for kw in keywords):
            queries.extend(mapped)

    # Extract meaningful ASCII/English words for general non-mythology topics
    stop_ascii = {
        'scene', 'point', 'title', 'slate', 'visual', 'diagram', 'card', 'illustrating',
        'editorial', 'motion', 'summary', 'with', 'clean', 'subscribe', 'overlay',
        'contextual', 'voiceover', 'about', 'from', 'that', 'this', 'your', 'more',
    }
    ascii_words = [
        w for w in re.findall(r'[a-zA-Z]{3,}', f"{visual_cue} {topic_title}")
        if w.lower() not in stop_ascii
    ]
    if ascii_words:
        queries.append(" ".join(ascii_words[:3]))

    # Deduplicate preserving priority order
    seen: Set[str] = set()
    unique: List[str] = []
    for q in queries:
        qn = q.strip()
        if qn and qn.lower() not in seen:
            seen.add(qn.lower())
            unique.append(qn)
    return unique[:4]


def _validate_image_bytes_or_file(path: str, min_bytes: int = 4000, min_stddev: float = 5.0) -> Tuple[int, int]:
    """Verifies image exists, decodes cleanly, and contains real visual variation (not blank)."""
    if not path or not os.path.exists(path):
        raise ValueError(f"Visual asset file missing: {path}")
    size = os.path.getsize(path)
    if size < min_bytes:
        raise ValueError(f"Visual asset file too small ({size} bytes): {path}")

    with Image.open(path) as im:
        im.verify()
    with Image.open(path) as im2:
        rgb = im2.convert("RGB")
        w, h = rgb.size
        stat = ImageStat.Stat(rgb)
        avg_std = sum(stat.stddev) / 3.0
    if w < 100 or h < 100:
        raise ValueError(f"Visual asset resolution too low ({w}x{h}): {path}")
    if avg_std < min_stddev:
        raise ValueError(f"Visual asset appears blank/solid color (stddev={avg_std:.2f}): {path}")
    return w, h


def search_wikimedia_commons(
    queries: List[str],
    prefer_portrait: bool = False,
    exclude_urls: Optional[Set[str]] = None,
    limit: int = 6,
) -> List[Dict[str, Any]]:
    """Queries Wikimedia Commons for verified permissively licensed high-res bitmap images."""
    headers = {'User-Agent': WIKIMEDIA_USER_AGENT}
    candidates: List[Dict[str, Any]] = []
    excluded = exclude_urls or set()

    with httpx.Client(timeout=12.0, headers=headers, follow_redirects=True) as client:
        for query in queries:
            resp = client.get(
                WIKIMEDIA_COMMONS_API,
                params={
                    'action': 'query',
                    'generator': 'search',
                    'gsrnamespace': 6,
                    'gsrsearch': f'{query} filetype:bitmap',
                    'gsrlimit': limit,
                    'prop': 'imageinfo',
                    'iiprop': 'url|size|mime|extmetadata',
                    'iiurlwidth': 1280,
                    'format': 'json',
                },
            )
            if resp.status_code != 200 or not resp.text.strip():
                continue
            pages = (resp.json().get('query') or {}).get('pages') or {}
            for page in pages.values():
                ii = (page.get('imageinfo') or [{}])[0]
                mime = (ii.get('mime') or '').lower()
                if mime not in ('image/jpeg', 'image/png', 'image/webp'):
                    continue
                w = int(ii.get('width') or 0)
                h = int(ii.get('height') or 0)
                if w < 600 or h < 500:
                    continue
                meta = ii.get('extmetadata') or {}
                lic_short = (meta.get('LicenseShortName') or {}).get('value', '')
                if not is_permissive_license(lic_short):
                    continue
                orig_url = (ii.get('url') or '').split('?')[0]
                dl_url = ii.get('thumburl') or orig_url
                if orig_url in excluded or dl_url in excluded:
                    continue
                artist_raw = (meta.get('Artist') or {}).get('value', 'Wikimedia Commons Contributor')
                artist_clean = re.sub(r'<[^>]+>', '', artist_raw).strip()[:120]
                aspect_bonus = 1.2 if (prefer_portrait and h >= w) else 1.0
                candidates.append({
                    'commons_title': page.get('title', ''),
                    'source_url': orig_url,
                    'download_url': dl_url,
                    'description_url': ii.get('descriptionurl') or f"https://commons.wikimedia.org/wiki/{page.get('title', '').replace(' ', '_')}",
                    'license': lic_short,
                    'artist': artist_clean or 'Wikimedia Commons Contributor',
                    'width': w,
                    'height': h,
                    'mime': mime,
                    'query': query,
                    'score': aspect_bonus * min(w, 2000),
                })
            if candidates:
                candidates.sort(key=lambda c: c['score'], reverse=True)
                return candidates
    return candidates


def resolve_scene_visual_asset(
    *,
    scene_number: int,
    visual_cue: str = '',
    narration: str = '',
    topic_title: str = '',
    format_type: str = 'SHORTS',
    output_dir: Optional[str] = None,
    used_urls: Optional[Set[str]] = None,
    force_offline: bool = False,
) -> Dict[str, Any]:
    """
    Retrieves & caches a genuine permissive Wikimedia Commons image for a scene, or
    generates rich local procedural artwork when offline/unavailable.
    """
    cache_dir = get_asset_cache_dir()
    prefer_portrait = format_type.upper() == 'SHORTS'
    queries = build_scene_search_queries(visual_cue, narration, topic_title, scene_number)

    if not force_offline and queries:
        try:
            candidates = search_wikimedia_commons(
                queries,
                prefer_portrait=prefer_portrait,
                exclude_urls=used_urls,
            )
            for cand in candidates:
                dl_url = cand['download_url']
                url_hash = hashlib.sha256(cand['source_url'].encode('utf-8')).hexdigest()[:24]
                ext = '.png' if cand['mime'] == 'image/png' else '.jpg'
                cached_path = os.path.join(cache_dir, f"{url_hash}{ext}")
                meta_path = os.path.join(cache_dir, f"{url_hash}.meta.json")

                if os.path.exists(cached_path) and os.path.exists(meta_path):
                    try:
                        w, h = _validate_image_bytes_or_file(cached_path)
                        with open(meta_path, 'r', encoding='utf-8') as mf:
                            meta = json.load(mf)
                        if used_urls is not None:
                            used_urls.add(cand['source_url'])
                            used_urls.add(dl_url)
                        return {**meta, 'local_path': cached_path, 'cached': True, 'width': w, 'height': h}
                    except Exception:
                        pass

                try:
                    with httpx.Client(
                        timeout=18.0,
                        headers={'User-Agent': WIKIMEDIA_USER_AGENT},
                        follow_redirects=True,
                    ) as dl_client:
                        img_resp = dl_client.get(dl_url)
                    if img_resp.status_code == 200 and len(img_resp.content) > 5000:
                        with open(cached_path, 'wb') as out_f:
                            out_f.write(img_resp.content)
                        w, h = _validate_image_bytes_or_file(cached_path)
                        sha256 = hashlib.sha256(img_resp.content).hexdigest()
                        meta = {
                            'asset_mode': 'WIKIMEDIA_COMMONS',
                            'commons_title': cand['commons_title'],
                            'source_url': cand['source_url'],
                            'download_url': dl_url,
                            'description_url': cand['description_url'],
                            'license': cand['license'],
                            'artist': cand['artist'],
                            'query': cand['query'],
                            'sha256': sha256,
                            'retrieved_at': datetime.now(timezone.utc).isoformat(),
                        }
                        with open(meta_path, 'w', encoding='utf-8') as mf:
                            json.dump(meta, mf, ensure_ascii=False, indent=2)
                        if used_urls is not None:
                            used_urls.add(cand['source_url'])
                            used_urls.add(dl_url)
                        return {**meta, 'local_path': cached_path, 'cached': False, 'width': w, 'height': h}
                except Exception as dl_err:
                    logger.warning("Failed downloading Wikimedia asset %s: %s", dl_url, dl_err)
        except Exception as search_err:
            logger.warning("Wikimedia Commons lookup unavailable (%s); using local procedural artwork.", search_err)

    # Local rich procedural illustration fallback (never an empty text card)
    w, h = (1080, 1920) if prefer_portrait else (1280, 720)
    target_dir = output_dir or cache_dir
    os.makedirs(target_dir, exist_ok=True)
    digest = hashlib.sha256(f"{scene_number}:{visual_cue}:{narration}:{topic_title}".encode('utf-8')).hexdigest()[:16]
    proc_path = os.path.join(target_dir, f"procedural_scene_{scene_number:02d}_{digest}.png")
    generate_symbolic_artwork(
        output_path=proc_path,
        hint_text=f"{visual_cue} {narration} {topic_title}",
        scene_number=scene_number,
        width=w,
        height=h,
    )
    pw, ph = _validate_image_bytes_or_file(proc_path)
    return {
        'asset_mode': 'LOCAL_PROCEDURAL_ILLUSTRATION',
        'commons_title': '',
        'source_url': '',
        'download_url': '',
        'description_url': '',
        'license': 'LOCAL_GENERATED',
        'artist': 'TubePilot Local Symbolic Illustrator',
        'query': queries[0] if queries else topic_title,
        'sha256': '',
        'local_path': proc_path,
        'cached': False,
        'width': pw,
        'height': ph,
    }


def validate_scene_visuals(scenes: List[Dict[str, Any]]) -> None:
    """
    Pre-render validation gate: rejects rendering if ANY scene lacks a valid decoded visual asset.
    """
    if not scenes:
        raise ValueError("Visual validation failed: No scenes supplied for rendering.")
    for idx, sc in enumerate(scenes, start=1):
        img_path = sc.get('image_path') or ''
        art_path = sc.get('artwork_path') or img_path
        _validate_image_bytes_or_file(img_path)
        if art_path and art_path != img_path:
            _validate_image_bytes_or_file(art_path)
        meta = sc.get('asset_metadata') or {}
        if meta.get('asset_mode') == 'EMPTY_TEXT_CARD':
            raise ValueError(f"Scene {idx} visual rejected: empty text storyboard cards are forbidden.")


def create_contact_sheet(
    image_paths: List[str],
    output_path: str,
    labels: Optional[List[str]] = None,
    cols: int = 4,
    thumb_size: Tuple[int, int] = (360, 640),
) -> str:
    """Builds a labeled multi-scene contact sheet PNG for fast human visual inspection."""
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    if not image_paths:
        raise ValueError("Cannot build contact sheet from zero images.")
    rows = (len(image_paths) + cols - 1) // cols
    pad = 20
    header_h = 34
    cell_w = thumb_size[0] + pad
    cell_h = thumb_size[1] + header_h + pad
    sheet = Image.new("RGB", (cols * cell_w + pad, rows * cell_h + pad), (16, 18, 26))
    draw = ImageDraw.Draw(sheet)

    for idx, p in enumerate(image_paths):
        r = idx // cols
        c = idx % cols
        x = pad + c * cell_w
        y = pad + r * cell_h
        lbl = (labels[idx] if labels and idx < len(labels) else f"Scene {idx + 1}")[:42]
        draw.text((x + 4, y + 6), lbl, fill=(245, 200, 90))
        with Image.open(p) as src:
            fitted = ImageOps.fit(src.convert("RGB"), thumb_size, method=Image.Resampling.LANCZOS)
            sheet.paste(fitted, (x, y + header_h))

    sheet.save(output_path, quality=95)
    return output_path
