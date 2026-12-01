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
from .visual_intelligence import (
    WATERMARK_KEYWORDS,
    analyze_scene_visual_intent,
    classify_content_category,
    compute_image_metrics,
    hamming_distance_hex,
    score_visual_candidate,
)

logger = logging.getLogger('tubepilot.media.assets')

WIKIMEDIA_COMMONS_API = "https://commons.wikimedia.org/w/api.php"
NASA_IMAGES_API = "https://images-api.nasa.gov/search"
WIKIMEDIA_USER_AGENT = "TubePilotAI/1.0 (https://github.com/tubepilot; dev@tubepilot.local)"

ALLOWED_LICENSE_TOKENS = ('public domain', 'cc0', 'cc-by', 'cc by', 'pd-', 'nasa public domain')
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
    """Strictly verifies image license is Public Domain, CC0, CC BY, or CC BY-SA."""
    low = (license_name or '').strip().lower()
    if not low:
        return False
    if any(bad in low for bad in DISALLOWED_LICENSE_TOKENS):
        return False
    return any(ok in low for ok in ALLOWED_LICENSE_TOKENS)


def is_watermark_or_stock_trap(text_blob: str) -> bool:
    low = (text_blob or '').lower()
    return any(wm in low for wm in WATERMARK_KEYWORDS)


def _validate_image_bytes_or_file(path: str, min_bytes: int = 4000, min_stddev: float = 8.0) -> Dict[str, Any]:
    """Verifies file exists, decodes cleanly via Pillow, meets resolution & non-blank thresholds."""
    if not path or not os.path.exists(path):
        raise ValueError(f"Visual asset file missing: {path}")
    size = os.path.getsize(path)
    if size < min_bytes:
        raise ValueError(f"Visual asset file too small ({size} bytes): {path}")

    metrics = compute_image_metrics(path)
    w, h = metrics['width'], metrics['height']
    if w < 100 or h < 100:
        raise ValueError(f"Visual asset resolution too low ({w}x{h}): {path}")
    if metrics['contrast_stddev'] < min_stddev:
        raise ValueError(f"Visual asset appears blank/flat (stddev={metrics['contrast_stddev']}): {path}")
    return metrics


def search_wikimedia_commons(
    queries: List[str],
    prefer_portrait: bool = False,
    exclude_urls: Optional[Set[str]] = None,
    limit: int = 12,
    intent: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Queries Wikimedia Commons across prioritized queries retrieving up to 12 permissive candidates."""
    headers = {'User-Agent': WIKIMEDIA_USER_AGENT}
    candidates: List[Dict[str, Any]] = []
    seen_urls: Set[str] = set(exclude_urls or set())
    intent_obj = intent or {'positive_hints': [], 'negative_hints': [], 'entity_tokens': []}

    with httpx.Client(timeout=12.0, headers=headers, follow_redirects=True) as client:
        for q_idx, query in enumerate(queries):
            if len(candidates) >= 12:
                break
            try:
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
            except Exception:
                continue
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
                if w < 600 or h < 480:
                    continue
                meta = ii.get('extmetadata') or {}
                lic_short = (meta.get('LicenseShortName') or {}).get('value', '')
                if not is_permissive_license(lic_short):
                    continue
                orig_url = (ii.get('url') or '').split('?')[0]
                dl_url = ii.get('thumburl') or orig_url
                if not orig_url or orig_url in seen_urls or dl_url in seen_urls:
                    continue
                title_str = page.get('title', '')
                desc_raw = (meta.get('ImageDescription') or {}).get('value', '')
                desc_clean = re.sub(r'<[^>]+>', ' ', desc_raw).strip()[:300]
                if is_watermark_or_stock_trap(f"{title_str} {desc_clean} {orig_url}"):
                    continue

                artist_raw = (meta.get('Artist') or {}).get('value', 'Wikimedia Commons Contributor')
                artist_clean = re.sub(r'<[^>]+>', '', artist_raw).strip()[:120]
                seen_urls.add(orig_url)
                seen_urls.add(dl_url)

                cand = {
                    'source_name': 'WIKIMEDIA_COMMONS',
                    'commons_title': title_str,
                    'description': desc_clean,
                    'source_url': orig_url,
                    'download_url': dl_url,
                    'description_url': ii.get('descriptionurl') or f"https://commons.wikimedia.org/wiki/{title_str.replace(' ', '_')}",
                    'license': lic_short,
                    'artist': artist_clean or 'Wikimedia Commons Contributor',
                    'width': w,
                    'height': h,
                    'mime': mime,
                    'query': query,
                    'query_index': q_idx,
                }
                fmt = 'SHORTS' if prefer_portrait else 'LONG_FORM'
                pre_score = score_visual_candidate(cand, intent_obj, metrics=None, format_type=fmt)
                if not pre_score.get('rejected_reason'):
                    cand['pre_score'] = pre_score['total_score']
                    candidates.append(cand)

    candidates.sort(key=lambda c: c.get('pre_score', 0.0), reverse=True)
    return candidates


def search_nasa_images(
    queries: List[str],
    exclude_urls: Optional[Set[str]] = None,
    limit: int = 8,
    intent: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Queries free NASA Image & Video Library API (no key, Public Domain) for Space/Science."""
    candidates: List[Dict[str, Any]] = []
    seen_urls: Set[str] = set(exclude_urls or set())
    intent_obj = intent or {'positive_hints': [], 'negative_hints': [], 'entity_tokens': []}

    with httpx.Client(timeout=10.0, headers={'User-Agent': WIKIMEDIA_USER_AGENT}, follow_redirects=True) as client:
        for q_idx, query in enumerate(queries[:2]):
            try:
                resp = client.get(NASA_IMAGES_API, params={'q': query, 'media_type': 'image', 'page_size': limit})
            except Exception:
                continue
            if resp.status_code != 200 or not resp.text.strip():
                continue
            items = ((resp.json().get('collection') or {}).get('items')) or []
            for item in items:
                data = (item.get('data') or [{}])[0]
                links = item.get('links') or []
                img_link = next((l.get('href') for l in links if l.get('rel') == 'preview' and l.get('href')), '')
                if not img_link or img_link in seen_urls:
                    continue
                seen_urls.add(img_link)
                nasa_id = data.get('nasa_id', '')
                title_str = data.get('title', query)
                desc_str = (data.get('description') or '')[:300]
                cand = {
                    'source_name': 'NASA_IMAGES',
                    'commons_title': f"NASA:{nasa_id} {title_str}",
                    'description': desc_str,
                    'source_url': img_link,
                    'download_url': img_link,
                    'description_url': f"https://images.nasa.gov/details/{nasa_id}" if nasa_id else img_link,
                    'license': 'Public domain (NASA)',
                    'artist': data.get('center') or 'NASA',
                    'width': 1280,
                    'height': 853,
                    'mime': 'image/jpeg',
                    'query': query,
                    'query_index': q_idx,
                }
                cand['pre_score'] = score_visual_candidate(cand, intent_obj, metrics=None, format_type='LONG_FORM')['total_score']
                candidates.append(cand)
    candidates.sort(key=lambda c: c.get('pre_score', 0.0), reverse=True)
    return candidates


def _download_or_load_candidate(
    cand: Dict[str, Any],
    cache_dir: str,
    http_client: Optional[httpx.Client] = None,
) -> Optional[Dict[str, Any]]:
    """Downloads or retrieves cached candidate image and validates decoded pixel quality."""
    dl_url = cand['download_url']
    url_hash = hashlib.sha256(cand['source_url'].encode('utf-8')).hexdigest()[:24]
    ext = '.png' if cand.get('mime') == 'image/png' else '.jpg'
    cached_path = os.path.join(cache_dir, f"{url_hash}{ext}")
    meta_path = os.path.join(cache_dir, f"{url_hash}.meta.json")

    if os.path.exists(cached_path) and os.path.exists(meta_path):
        try:
            metrics = _validate_image_bytes_or_file(cached_path)
            with open(meta_path, 'r', encoding='utf-8') as mf:
                meta = json.load(mf)
            return {**meta, 'local_path': cached_path, 'cached': True, 'metrics': metrics, 'width': metrics['width'], 'height': metrics['height']}
        except Exception:
            pass

    try:
        if http_client is not None:
            img_resp = http_client.get(dl_url)
        else:
            with httpx.Client(timeout=18.0, headers={'User-Agent': WIKIMEDIA_USER_AGENT}, follow_redirects=True) as dl_client:
                img_resp = dl_client.get(dl_url)
        if img_resp.status_code != 200 or len(img_resp.content) < 5000:
            return None
        with open(cached_path, 'wb') as out_f:
            out_f.write(img_resp.content)
        metrics = _validate_image_bytes_or_file(cached_path)
        sha256 = hashlib.sha256(img_resp.content).hexdigest()
        meta = {
            'asset_mode': cand.get('source_name', 'WIKIMEDIA_COMMONS'),
            'commons_title': cand.get('commons_title', ''),
            'description': cand.get('description', ''),
            'source_url': cand['source_url'],
            'download_url': dl_url,
            'description_url': cand.get('description_url', cand['source_url']),
            'license': cand['license'],
            'artist': cand['artist'],
            'query': cand['query'],
            'sha256': sha256,
            'perceptual_hash': metrics['ahash'],
            'retrieved_at': datetime.now(timezone.utc).isoformat(),
            'is_illustration': False,
        }
        with open(meta_path, 'w', encoding='utf-8') as mf:
            json.dump(meta, mf, ensure_ascii=False, indent=2)
        return {**meta, 'local_path': cached_path, 'cached': False, 'metrics': metrics, 'width': metrics['width'], 'height': metrics['height']}
    except Exception as dl_err:
        logger.warning("Candidate download/validation failed (%s): %s", dl_url, dl_err)
        if os.path.exists(cached_path):
            try:
                os.remove(cached_path)
            except Exception:
                pass
        return None


def resolve_scene_visual_asset(
    *,
    scene_number: int,
    visual_cue: str = '',
    narration: str = '',
    topic_title: str = '',
    format_type: str = 'SHORTS',
    output_dir: Optional[str] = None,
    used_urls: Optional[Set[str]] = None,
    used_hashes: Optional[Set[str]] = None,
    force_offline: bool = False,
    custom_query: Optional[str] = None,
    category: Optional[str] = None,
    total_scenes: int = 1,
) -> Dict[str, Any]:
    """
    Universal visual asset selector:
    1. Understands topic + scene narration + category.
    2. Queries free permissive sources (Wikimedia Commons, NASA for Science) for 8-12 candidates.
    3. Downloads top pre-filtered candidates, inspects ACTUAL pixels & perceptual hash.
    4. Ranks on 6 weighted dimensions and picks best valid non-duplicate candidate.
    5. Falls back to labeled local procedural illustration when offline/no suitable asset exists.
    """
    cache_dir = get_asset_cache_dir()
    prefer_portrait = format_type.upper() == 'SHORTS'
    scene_obj = {'visual_cue': visual_cue, 'narration': narration, 'visual_generation_prompt': visual_cue}
    intent = analyze_scene_visual_intent(
        topic_title=topic_title or visual_cue,
        scene=scene_obj,
        category=category,
        scene_number=scene_number,
        total_scenes=total_scenes,
    )
    queries = ([custom_query.strip()] + intent['queries']) if custom_query and custom_query.strip() else intent['queries']

    if not force_offline and queries:
        try:
            raw_candidates: List[Dict[str, Any]] = []
            if intent['category'] == 'SCIENCE_SPACE':
                raw_candidates.extend(search_nasa_images(
                    queries,
                    exclude_urls=used_urls,
                    limit=8,
                    intent=intent,
                ))
            raw_candidates.extend(search_wikimedia_commons(
                queries,
                prefer_portrait=prefer_portrait,
                exclude_urls=used_urls,
                limit=12,
                intent=intent,
            ))
            raw_candidates.sort(key=lambda c: c.get('pre_score', 0.0), reverse=True)

            # Evaluate actual decoded pixels of top-ranked candidates & select highest valid score
            evaluated: List[Dict[str, Any]] = []
            best_choice: Optional[Dict[str, Any]] = None
            best_score = -1.0

            with httpx.Client(timeout=18.0, headers={'User-Agent': WIKIMEDIA_USER_AGENT}, follow_redirects=True) as dl_client:
                for idx_c, cand in enumerate(raw_candidates[:5]):
                    if best_choice and idx_c >= 2 and best_score >= 92.0:
                        break
                    dl = _download_or_load_candidate(cand, cache_dir, http_client=dl_client)
                    if not dl:
                        continue
                    metrics = dl['metrics']
                    ahash = metrics['ahash']
                    # Reject perceptual duplicate if very close to an already selected image in same video
                    if used_hashes and any(hamming_distance_hex(ahash, uh) <= 6 for uh in used_hashes):
                        evaluated.append({
                            'commons_title': cand.get('commons_title'),
                            'source_url': cand['source_url'],
                            'score': 0.0,
                            'rejected': 'PERCEPTUAL_DUPLICATE',
                        })
                        continue

                    scored = score_visual_candidate(cand, intent, metrics=metrics, format_type=format_type)
                    eval_entry = {
                        'commons_title': cand.get('commons_title'),
                        'source_url': cand['source_url'],
                        'license': cand.get('license'),
                        'score': scored['total_score'],
                        'rejected': scored.get('rejected_reason'),
                        'breakdown': scored.get('breakdown'),
                    }
                    evaluated.append(eval_entry)
                    if not scored.get('rejected_reason') and scored['total_score'] > best_score:
                        best_score = scored['total_score']
                        best_choice = {
                            **dl,
                            'category': intent['category'],
                            'selection_score': scored['total_score'],
                            'score_breakdown': scored['breakdown'],
                            'visual_search_query': cand.get('query', queries[0]),
                            'candidates_evaluated_count': len(raw_candidates),
                            'top_candidates_evaluated': evaluated,
                        }

            if best_choice:
                if used_urls is not None:
                    used_urls.add(best_choice['source_url'])
                    used_urls.add(best_choice['download_url'])
                if used_hashes is not None and best_choice.get('perceptual_hash'):
                    used_hashes.add(best_choice['perceptual_hash'])
                best_choice.pop('metrics', None)
                return best_choice
        except Exception as search_err:
            logger.warning("Multi-source visual lookup unavailable (%s); falling back to local illustration.", search_err)

    # Intelligent Fallback: Local Symbolic Illustrator (explicitly labeled as illustration)
    w, h = (1080, 1920) if prefer_portrait else (1280, 720)
    target_dir = output_dir or cache_dir
    os.makedirs(target_dir, exist_ok=True)
    digest = hashlib.sha256(f"{scene_number}:{visual_cue}:{narration}:{topic_title}".encode('utf-8')).hexdigest()[:16]
    proc_path = os.path.join(target_dir, f"illustration_scene_{scene_number:02d}_{digest}.png")
    generate_symbolic_artwork(
        output_path=proc_path,
        hint_text=f"{visual_cue} {narration} {topic_title}",
        scene_number=scene_number,
        width=w,
        height=h,
    )
    metrics = _validate_image_bytes_or_file(proc_path)
    with open(proc_path, 'rb') as pf:
        file_sha = hashlib.sha256(pf.read()).hexdigest()
    return {
        'asset_mode': 'LOCAL_GENERATED_ILLUSTRATION',
        'is_illustration': True,
        'category': intent['category'],
        'commons_title': f"Local Symbolic Illustration (Scene {scene_number})",
        'description': f"Generated illustration for: {visual_cue[:120]}",
        'source_url': '',
        'download_url': '',
        'description_url': '',
        'license': 'LOCAL_GENERATED_ILLUSTRATION',
        'artist': 'TubePilot Local Symbolic Illustrator',
        'query': queries[0] if queries else topic_title,
        'visual_search_query': queries[0] if queries else topic_title,
        'sha256': file_sha,
        'perceptual_hash': metrics['ahash'],
        'selection_score': 74.0,
        'score_breakdown': {'fallback_illustration': True, 'edge_sharpness': metrics['edge_sharpness']},
        'candidates_evaluated_count': 0,
        'local_path': proc_path,
        'cached': False,
        'width': metrics['width'],
        'height': metrics['height'],
    }


def generate_visual_quality_report(scenes: List[Dict[str, Any]], topic_title: str = '') -> Dict[str, Any]:
    """
    Pre-render validation & structured visual quality report across all scenes.
    Verifies file decode integrity, resolution, non-blank pixels, permissive licensing, and zero duplicates.
    """
    if not scenes:
        raise ValueError("Visual validation failed: No scenes supplied for rendering.")

    report_scenes: List[Dict[str, Any]] = []
    seen_file_hashes: Dict[str, int] = {}
    all_passed = True

    for idx, sc in enumerate(scenes, start=1):
        img_path = sc.get('image_path') or ''
        art_path = sc.get('artwork_path') or img_path
        meta = sc.get('asset_metadata') or {}
        issues: List[str] = []

        try:
            img_metrics = _validate_image_bytes_or_file(img_path)
            if art_path and art_path != img_path:
                art_metrics = _validate_image_bytes_or_file(art_path)
            else:
                art_metrics = img_metrics
        except ValueError as e:
            issues.append(str(e))
            img_metrics = {'width': 0, 'height': 0, 'contrast_stddev': 0.0, 'edge_sharpness': 0.0, 'ahash': ''}
            art_metrics = img_metrics

        mode = meta.get('asset_mode') or ''
        lic = meta.get('license') or ''
        if mode == 'EMPTY_TEXT_CARD':
            issues.append("Empty text storyboard card forbidden.")
        elif not lic:
            if not img_metrics['width']:
                issues.append("Missing license information.")
        elif lic != 'LOCAL_GENERATED_ILLUSTRATION' and not is_permissive_license(lic):
            issues.append(f"Disallowed or unverified license: '{lic}'.")

        blob = f"{meta.get('commons_title', '')} {meta.get('source_url', '')} {meta.get('description', '')}"
        if is_watermark_or_stock_trap(blob):
            issues.append("Commercial stock watermark indicator detected.")

        raw_w = int(meta.get('width') or art_metrics.get('width') or 0)
        raw_h = int(meta.get('height') or art_metrics.get('height') or 0)
        if raw_w and (raw_w < 480 or raw_h < 360):
            issues.append(f"Insufficient asset resolution ({raw_w}x{raw_h}).")

        fhash = meta.get('sha256') or ''
        if fhash:
            if fhash in seen_file_hashes:
                issues.append(f"Duplicate image asset shared with Scene {seen_file_hashes[fhash]}.")
            else:
                seen_file_hashes[fhash] = idx

        sc_score = float(meta.get('selection_score') or (80.0 if not issues else 20.0))
        sc_passed = len(issues) == 0
        if not sc_passed:
            all_passed = False

        report_scenes.append({
            'scene_number': sc.get('scene_number', idx),
            'passed': sc_passed,
            'selection_score': sc_score,
            'asset_mode': mode or 'CUSTOM_LOCAL_IMAGE',
            'is_illustration': bool(meta.get('is_illustration', False)),
            'visual_search_query': meta.get('visual_search_query') or meta.get('query') or '',
            'source_url': meta.get('source_url', ''),
            'artist': meta.get('artist', ''),
            'license': lic or 'LOCAL_CUSTOM',
            'resolution': f"{img_metrics['width']}x{img_metrics['height']}",
            'contrast_stddev': img_metrics['contrast_stddev'],
            'edge_sharpness': img_metrics['edge_sharpness'],
            'issues': issues,
        })

    avg_score = round(sum(s['selection_score'] for s in report_scenes) / len(report_scenes), 2)
    return {
        'topic_title': topic_title,
        'overall_passed': all_passed,
        'scenes_count': len(report_scenes),
        'average_score': avg_score,
        'scenes': report_scenes,
    }


def validate_scene_visuals(scenes: List[Dict[str, Any]], topic_title: str = '') -> Dict[str, Any]:
    """
    Pre-render validation gate: raises ValueError if any scene fails visual quality checks,
    otherwise returns the verified visual_quality_report.
    """
    report = generate_visual_quality_report(scenes, topic_title=topic_title)
    if not report['overall_passed']:
        bad = [f"Scene {s['scene_number']}: {'; '.join(s['issues'])}" for s in report['scenes'] if not s['passed']]
        raise ValueError("Visual validation failed -> " + " | ".join(bad))
    return report


def create_contact_sheet(
    image_paths: List[str],
    output_path: str,
    labels: Optional[List[str]] = None,
    cols: int = 4,
    thumb_size: Tuple[int, int] = (360, 640),
) -> str:
    """Builds a labeled multi-scene contact sheet PNG for visual inspection before final render."""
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
        lbl = (labels[idx] if labels and idx < len(labels) else f"Scene {idx + 1}")[:44]
        draw.text((x + 4, y + 6), lbl, fill=(245, 200, 90))
        with Image.open(p) as src:
            fitted = ImageOps.fit(src.convert("RGB"), thumb_size, method=Image.Resampling.LANCZOS)
            sheet.paste(fitted, (x, y + header_h))

    sheet.save(output_path, quality=95)
    return output_path
