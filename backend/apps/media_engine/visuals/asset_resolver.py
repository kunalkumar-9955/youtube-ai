import hashlib
import json
import logging
import os
import re
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

import httpx
from PIL import Image, ImageDraw, ImageOps, ImageStat

from .error_registry import sanitize_log_text
from .scene_requirements import extract_scene_visual_requirements
from .symbolic_illustrator import generate_symbolic_artwork
from .visual_intelligence import (
    WATERMARK_KEYWORDS,
    analyze_scene_visual_intent,
    classify_content_category,
    compute_image_metrics,
    distill_search_queries,
    hamming_distance_hex,
    score_visual_candidate,
)
from .visual_verifier import (
    detect_local_vision_model,
    evaluate_candidate_semantic_accuracy,
    evaluate_candidate_visual_quality,
    verify_image_license_strict,
)

logger = logging.getLogger('tubepilot.media.assets')

WIKIMEDIA_COMMONS_API = "https://commons.wikimedia.org/w/api.php"
WIKIPEDIA_EN_API = "https://en.wikipedia.org/w/api.php"
NASA_IMAGES_API = "https://images-api.nasa.gov/search"
OPENVERSE_API = "https://api.openverse.org/v1/images/"
WIKIMEDIA_USER_AGENT = "TubePilotAI/1.0 (https://github.com/tubepilot; dev@tubepilot.local)"

ALLOWED_LICENSE_TOKENS = ('public domain', 'cc0', 'cc-by', 'cc by', 'pd-', 'nasa public domain')
DISALLOWED_LICENSE_TOKENS = ('noncommercial', 'nc-', 'by-nc', 'nd', 'copyright', 'fair use', 'all rights reserved')


def compute_asset_id(source_name: str, source_url: str, sha256: str = '') -> str:
    key = f"{(source_name or 'UNKNOWN').upper()}:{source_url or sha256}"
    return hashlib.sha256(key.encode('utf-8')).hexdigest()[:16]


def _request_with_retry(
    client: httpx.Client,
    url: str,
    *,
    params: Optional[Dict[str, Any]] = None,
    max_attempts: int = 3,
    provider: str = '',
    diagnostics: Optional[Dict[str, Any]] = None,
) -> Optional[httpx.Response]:
    """Executes bounded GET requests with Retry-After respect on 429/503 and exponential backoff."""
    bounded = max(1, min(int(max_attempts), 3))
    for attempt in range(bounded):
        try:
            resp = client.get(url, params=params)
            if resp.status_code in (429, 503):
                if diagnostics is not None:
                    diagnostics['last_error_code'] = 'PROVIDER_RATE_LIMIT'
                    diagnostics.setdefault('recovery_actions', []).append(
                        f"{provider or 'provider'} returned HTTP {resp.status_code}; backoff retry {attempt + 1}/{bounded}"
                    )
                if attempt + 1 < bounded:
                    retry_after = resp.headers.get('Retry-After', '')
                    try:
                        delay = min(max(float(retry_after), 0.3), 3.0)
                    except (TypeError, ValueError):
                        delay = min(0.5 * (2 ** attempt), 3.0)
                    time.sleep(delay)
                    continue
                return None
            return resp
        except httpx.TimeoutException as exc:
            if diagnostics is not None:
                diagnostics['last_error_code'] = 'REQUEST_TIMEOUT'
                diagnostics.setdefault('recovery_actions', []).append(
                    f"{provider or 'provider'} timed out ({sanitize_log_text(exc, 120)}); retry {attempt + 1}/{bounded}"
                )
            if attempt + 1 < bounded:
                time.sleep(min(0.4 * (2 ** attempt), 2.0))
                continue
            return None
        except httpx.RequestError as exc:
            if diagnostics is not None:
                diagnostics['last_error_code'] = 'NETWORK_INTERRUPTION'
                diagnostics.setdefault('recovery_actions', []).append(
                    f"{provider or 'provider'} network error ({sanitize_log_text(exc, 120)}); retry {attempt + 1}/{bounded}"
                )
            if attempt + 1 < bounded:
                time.sleep(min(0.4 * (2 ** attempt), 2.0))
                continue
            return None
    return None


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


def _strip_html(raw: str, max_len: int = 300) -> str:
    cleaned = re.sub(r'<[^>]+>', ' ', str(raw or ''))
    return re.sub(r'\s+', ' ', cleaned).strip()[:max_len]


def _extract_page_categories(page: Dict[str, Any], meta: Dict[str, Any]) -> List[str]:
    cats: List[str] = []
    seen: Set[str] = set()
    for c_obj in (page.get('categories') or []):
        title = str(c_obj.get('title') or '').replace('Category:', '').strip()
        if title and title.lower() not in seen:
            seen.add(title.lower())
            cats.append(title)
    raw_ext = (meta.get('Categories') or {}).get('value', '')
    for part in str(raw_ext).split('|'):
        p = _strip_html(part, 120)
        if p and p.lower() not in seen:
            seen.add(p.lower())
            cats.append(p)
    return cats


def _fetch_commons_depicts_map(client: httpx.Client, pageids: List[int]) -> Dict[int, List[str]]:
    """
    Queries Wikimedia Commons Structured Data (SDC P180 depicts claims) for candidate page IDs
    and resolves Wikidata entity English labels cleanly. Best-effort bounded to 10 pages.
    """
    valid_ids = [int(pid) for pid in pageids if pid][:10]
    if not valid_ids:
        return {}
    try:
        m_ids = '|'.join(f"M{pid}" for pid in valid_ids)
        resp = client.get(
            WIKIMEDIA_COMMONS_API,
            params={'action': 'wbgetentities', 'ids': m_ids, 'props': 'claims', 'format': 'json'},
            timeout=5.0,
        )
        if resp.status_code != 200:
            return {}
        entities = (resp.json().get('entities') or {})
        page_qids: Dict[int, List[str]] = {}
        all_qids: Set[str] = set()
        for mid, ent in entities.items():
            if not mid.startswith('M'):
                continue
            pid = int(mid[1:])
            qids: List[str] = []
            for stmt in ((ent.get('claims') or {}).get('P180') or []):
                qid = (((stmt.get('mainsnak') or {}).get('datavalue') or {}).get('value') or {}).get('id')
                if qid:
                    qids.append(qid)
                    all_qids.add(qid)
            if qids:
                page_qids[pid] = qids

        if not all_qids:
            return {}
        wd_resp = client.get(
            "https://www.wikidata.org/w/api.php",
            params={'action': 'wbgetentities', 'ids': '|'.join(sorted(all_qids)[:25]), 'props': 'labels', 'languages': 'en', 'format': 'json'},
            timeout=5.0,
        )
        if wd_resp.status_code != 200:
            return {pid: qids for pid, qids in page_qids.items()}
        wd_entities = (wd_resp.json().get('entities') or {})
        qid_labels = {
            qid: ((ent.get('labels') or {}).get('en') or {}).get('value', qid)
            for qid, ent in wd_entities.items()
        }
        return {pid: [qid_labels.get(q, q) for q in qids] for pid, qids in page_qids.items()}
    except Exception:
        return {}


def _build_commons_candidate(
    page: Dict[str, Any],
    *,
    source_name: str,
    q_idx: int,
    query: str,
    prefer_portrait: bool,
    seen_urls: Set[str],
    requirement: Optional[Dict[str, Any]] = None,
    depicts_list: Optional[List[str]] = None,
    diagnostics: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    ii = (page.get('imageinfo') or [{}])[0]
    mime = (ii.get('mime') or '').lower()
    if mime not in ('image/jpeg', 'image/png', 'image/webp'):
        if diagnostics is not None:
            diagnostics['rejected_reasons'].append('UNSUPPORTED_FORMAT')
        return None
    w = int(ii.get('width') or 0)
    h = int(ii.get('height') or 0)
    if w < 600 or h < 480:
        if diagnostics is not None:
            diagnostics['rejected_reasons'].append('LOW_RESOLUTION')
        return None

    orig_url = (ii.get('url') or '').split('?')[0]
    dl_url = ii.get('thumburl') or orig_url
    if not orig_url or orig_url in seen_urls or dl_url in seen_urls:
        return None

    meta = ii.get('extmetadata') or {}
    lic_short = str((meta.get('LicenseShortName') or {}).get('value', '') or '').strip()
    lic_url = str((meta.get('LicenseUrl') or {}).get('value', '') or '').strip()
    title_str = page.get('title', '')
    obj_clean = _strip_html((meta.get('ObjectName') or {}).get('value', ''), 160)
    desc_clean = _strip_html((meta.get('ImageDescription') or {}).get('value', ''), 360)
    cats = _extract_page_categories(page, meta)
    artist_raw = (meta.get('Artist') or {}).get('value') or (meta.get('Credit') or {}).get('value') or 'Wikimedia Commons Contributor'
    artist_clean = _strip_html(artist_raw, 120) or 'Wikimedia Commons Contributor'

    cand = {
        'source_name': source_name,
        'asset_id': compute_asset_id(source_name, orig_url),
        'pageid': page.get('pageid'),
        'commons_title': title_str,
        'object_name': obj_clean,
        'description': desc_clean,
        'categories': cats,
        'depicts': list(depicts_list or []),
        'source_url': orig_url,
        'original_url': orig_url,
        'download_url': dl_url,
        'description_url': ii.get('descriptionurl') or f"https://commons.wikimedia.org/wiki/{title_str.replace(' ', '_')}",
        'license': lic_short,
        'license_url': lic_url,
        'artist': artist_clean,
        'width': w,
        'height': h,
        'mime': mime,
        'query': query,
        'query_index': q_idx,
    }

    seen_urls.add(orig_url)
    seen_urls.add(dl_url)

    fmt = 'SHORTS' if prefer_portrait else 'LONG_FORM'
    if requirement is not None:
        sem = evaluate_candidate_semantic_accuracy(cand, requirement)
        cand['pre_semantic'] = sem
        if not (sem.get('semantic_passed') or sem.get('metadata_passed')):
            if diagnostics is not None:
                code = str(sem.get('rejection_reason') or 'IRRELEVANT_IMAGE').split(':', 1)[0]
                diagnostics['rejected_reasons'].append(code)
            return None
        qual = evaluate_candidate_visual_quality(cand, metrics=None, format_type=fmt)
        cand['pre_score'] = round(sem['semantic_score'] * 0.7 + qual['visual_quality_score'] * 0.3, 2)
    else:
        cand['pre_score'] = evaluate_candidate_visual_quality(cand, metrics=None, format_type=fmt)['visual_quality_score']
    return cand


def search_wikimedia_commons(
    queries: List[str],
    prefer_portrait: bool = False,
    exclude_urls: Optional[Set[str]] = None,
    limit: int = 12,
    intent: Optional[Dict[str, Any]] = None,
    diagnostics: Optional[Dict[str, Any]] = None,
    requirement: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Queries Wikimedia Commons across focused multi-angle queries, parsing full extmetadata
    (ObjectName, ImageDescription, Categories, LicenseShortName, LicenseUrl, Artist) and
    Structured Data depicts claims, enforcing hard semantic accuracy BEFORE quality ranking.
    """
    headers = {'User-Agent': WIKIMEDIA_USER_AGENT}
    candidates: List[Dict[str, Any]] = []
    seen_urls: Set[str] = set(exclude_urls or set())
    raw_pages: List[Tuple[Dict[str, Any], int, str]] = []

    with httpx.Client(timeout=12.0, headers=headers, follow_redirects=True) as client:
        for q_idx, query in enumerate(queries):
            if len(raw_pages) >= 24:
                break
            resp = _request_with_retry(
                client,
                WIKIMEDIA_COMMONS_API,
                params={
                    'action': 'query',
                    'generator': 'search',
                    'gsrnamespace': 6,
                    'gsrsearch': f'{query} filetype:bitmap',
                    'gsrlimit': limit,
                    'prop': 'imageinfo|categories',
                    'iiprop': 'url|size|mime|extmetadata',
                    'cllimit': 15,
                    'iiurlwidth': 1280,
                    'format': 'json',
                },
                max_attempts=2,
                provider='WIKIMEDIA_COMMONS',
                diagnostics=diagnostics,
            )
            if resp is None or resp.status_code != 200 or not resp.text.strip():
                continue
            pages = (resp.json().get('query') or {}).get('pages') or {}
            for page in sorted(pages.values(), key=lambda x: x.get('index', 999)):
                raw_pages.append((page, q_idx, query))

        depicts_map = _fetch_commons_depicts_map(client, [p.get('pageid') for p, _, _ in raw_pages[:10]])

    for page, q_idx, query in raw_pages:
        pid = page.get('pageid')
        cand = _build_commons_candidate(
            page,
            source_name='WIKIMEDIA_COMMONS',
            q_idx=q_idx,
            query=query,
            prefer_portrait=prefer_portrait,
            seen_urls=seen_urls,
            requirement=requirement,
            depicts_list=depicts_map.get(pid, []),
            diagnostics=diagnostics,
        )
        if cand is not None:
            candidates.append(cand)

    candidates.sort(key=lambda c: c.get('pre_score', 0.0), reverse=True)
    return candidates


def search_wikipedia_pageimages(
    queries: List[str],
    prefer_portrait: bool = False,
    exclude_urls: Optional[Set[str]] = None,
    limit: int = 8,
    intent: Optional[Dict[str, Any]] = None,
    diagnostics: Optional[Dict[str, Any]] = None,
    requirement: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Alternate free provider: queries English Wikipedia articles for visual matches, then resolves
    and verifies underlying Wikimedia Commons file metadata, categories, license, and semantics.
    """
    headers = {'User-Agent': WIKIMEDIA_USER_AGENT}
    candidates: List[Dict[str, Any]] = []
    seen_urls: Set[str] = set(exclude_urls or set())
    file_titles: List[Tuple[str, int, str]] = []

    with httpx.Client(timeout=10.0, headers=headers, follow_redirects=True) as client:
        for q_idx, query in enumerate(queries[:3]):
            resp = _request_with_retry(
                client,
                WIKIPEDIA_EN_API,
                params={
                    'action': 'query',
                    'generator': 'search',
                    'gsrsearch': query,
                    'gsrlimit': min(limit, 6),
                    'prop': 'pageimages|images',
                    'piprop': 'name',
                    'imlimit': 8,
                    'format': 'json',
                },
                max_attempts=2,
                provider='WIKIPEDIA_PAGEIMAGES',
                diagnostics=diagnostics,
            )
            if resp is None or resp.status_code != 200 or not resp.text.strip():
                continue
            pages = (resp.json().get('query') or {}).get('pages') or {}
            for page in pages.values():
                if page.get('pageimage'):
                    file_titles.append((f"File:{page['pageimage']}", q_idx, query))
                for im_obj in (page.get('images') or []):
                    t = im_obj.get('title', '')
                    if t and any(t.lower().endswith(ext) for ext in ('.jpg', '.jpeg', '.png', '.webp')):
                        if 'commons-logo' not in t.lower() and 'icon' not in t.lower() and 'flag_of' not in t.lower():
                            file_titles.append((t, q_idx, query))

        if not file_titles:
            return []

        unique_titles = list(dict.fromkeys(ft[0] for ft in file_titles))[:15]
        title_meta_map = {ft[0]: (ft[1], ft[2]) for ft in reversed(file_titles)}
        info_resp = _request_with_retry(
            client,
            WIKIMEDIA_COMMONS_API,
            params={
                'action': 'query',
                'titles': '|'.join(unique_titles),
                'prop': 'imageinfo|categories',
                'iiprop': 'url|size|mime|extmetadata',
                'cllimit': 15,
                'iiurlwidth': 1280,
                'format': 'json',
            },
            max_attempts=2,
            provider='WIKIPEDIA_PAGEIMAGES',
            diagnostics=diagnostics,
        )
        if info_resp is None or info_resp.status_code != 200 or not info_resp.text.strip():
            return []
        pages = (info_resp.json().get('query') or {}).get('pages') or {}
        depicts_map = _fetch_commons_depicts_map(client, [p.get('pageid') for p in list(pages.values())[:10]])

        for page in pages.values():
            title_str = page.get('title', '')
            q_idx, q_text = title_meta_map.get(title_str, (0, queries[0] if queries else ''))
            cand = _build_commons_candidate(
                page,
                source_name='WIKIPEDIA_PAGEIMAGES',
                q_idx=q_idx,
                query=q_text,
                prefer_portrait=prefer_portrait,
                seen_urls=seen_urls,
                requirement=requirement,
                depicts_list=depicts_map.get(page.get('pageid'), []),
                diagnostics=diagnostics,
            )
            if cand is not None:
                candidates.append(cand)

    candidates.sort(key=lambda c: c.get('pre_score', 0.0), reverse=True)
    return candidates


def search_openverse_images(
    queries: List[str],
    exclude_urls: Optional[Set[str]] = None,
    limit: int = 8,
    intent: Optional[Dict[str, Any]] = None,
    diagnostics: Optional[Dict[str, Any]] = None,
    requirement: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Queries free anonymous Openverse API strictly for CC0 / PD / CC-BY permissive bitmap photos."""
    headers = {'User-Agent': WIKIMEDIA_USER_AGENT}
    candidates: List[Dict[str, Any]] = []
    seen_urls: Set[str] = set(exclude_urls or set())

    with httpx.Client(timeout=8.0, headers=headers, follow_redirects=True) as client:
        for q_idx, query in enumerate(queries[:2]):
            resp = _request_with_retry(
                client,
                OPENVERSE_API,
                params={'q': query, 'license_type': 'commercial,modification', 'page_size': limit},
                max_attempts=1,
                provider='OPENVERSE',
                diagnostics=diagnostics,
            )
            if resp is None or resp.status_code != 200 or not resp.text.strip():
                continue
            for item in (resp.json().get('results') or []):
                orig_url = (item.get('url') or '').split('?')[0]
                if not orig_url or orig_url in seen_urls:
                    continue
                w = int(item.get('width') or 0)
                h = int(item.get('height') or 0)
                if w < 600 or h < 480:
                    continue
                lic = str(item.get('license') or '').upper()
                if lic not in ('CC0', 'PDM', 'BY', 'BY-SA'):
                    continue
                lic_readable = 'CC0' if lic in ('CC0', 'PDM') else f"CC {lic}"
                lic_url = str(item.get('license_url') or '')
                title_str = str(item.get('title') or '')
                tags = [str(t.get('name')) for t in (item.get('tags') or []) if isinstance(t, dict) and t.get('name')]
                seen_urls.add(orig_url)
                cand = {
                    'source_name': 'OPENVERSE',
                    'asset_id': compute_asset_id('OPENVERSE', orig_url),
                    'commons_title': title_str[:160] or query,
                    'object_name': title_str[:160],
                    'description': title_str[:250],
                    'categories': tags,
                    'depicts': [],
                    'source_url': orig_url,
                    'original_url': orig_url,
                    'download_url': orig_url,
                    'description_url': item.get('foreign_landing_url') or orig_url,
                    'license': lic_readable,
                    'license_url': lic_url,
                    'artist': str(item.get('creator') or 'Openverse Contributor')[:120],
                    'width': w,
                    'height': h,
                    'mime': 'image/jpeg',
                    'query': query,
                    'query_index': q_idx,
                }
                if requirement is not None:
                    sem = evaluate_candidate_semantic_accuracy(cand, requirement)
                    if not (sem.get('semantic_passed') or sem.get('metadata_passed')):
                        continue
                    qual = evaluate_candidate_visual_quality(cand, metrics=None, format_type='LONG_FORM')
                    cand['pre_score'] = round(sem['semantic_score'] * 0.7 + qual['visual_quality_score'] * 0.3, 2)
                else:
                    cand['pre_score'] = evaluate_candidate_visual_quality(cand, metrics=None, format_type='LONG_FORM')['visual_quality_score']
                candidates.append(cand)

    candidates.sort(key=lambda c: c.get('pre_score', 0.0), reverse=True)
    return candidates


def search_nasa_images(
    queries: List[str],
    exclude_urls: Optional[Set[str]] = None,
    limit: int = 8,
    intent: Optional[Dict[str, Any]] = None,
    diagnostics: Optional[Dict[str, Any]] = None,
    requirement: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Queries free NASA Image & Video Library API (no key, Public Domain) for Space/Science."""
    candidates: List[Dict[str, Any]] = []
    seen_urls: Set[str] = set(exclude_urls or set())

    with httpx.Client(timeout=10.0, headers={'User-Agent': WIKIMEDIA_USER_AGENT}, follow_redirects=True) as client:
        for q_idx, query in enumerate(queries[:2]):
            resp = _request_with_retry(
                client,
                NASA_IMAGES_API,
                params={'q': query, 'media_type': 'image', 'page_size': limit},
                max_attempts=2,
                provider='NASA_IMAGES',
                diagnostics=diagnostics,
            )
            if resp is None or resp.status_code != 200 or not resp.text.strip():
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
                keywords = [str(k) for k in (data.get('keywords') or []) if k]
                cand = {
                    'source_name': 'NASA_IMAGES',
                    'asset_id': compute_asset_id('NASA_IMAGES', img_link),
                    'commons_title': f"NASA:{nasa_id} {title_str}",
                    'object_name': title_str,
                    'description': desc_str,
                    'categories': keywords,
                    'depicts': [],
                    'source_url': img_link,
                    'original_url': img_link,
                    'download_url': img_link,
                    'description_url': f"https://images.nasa.gov/details/{nasa_id}" if nasa_id else img_link,
                    'license': 'Public domain (NASA)',
                    'license_url': 'https://www.nasa.gov/multimedia/guidelines/index.html',
                    'artist': data.get('center') or 'NASA',
                    'width': 1280,
                    'height': 853,
                    'mime': 'image/jpeg',
                    'query': query,
                    'query_index': q_idx,
                }
                if requirement is not None:
                    sem = evaluate_candidate_semantic_accuracy(cand, requirement)
                    if not (sem.get('semantic_passed') or sem.get('metadata_passed')):
                        continue
                    cand['pre_score'] = round(sem['semantic_score'] * 0.7 + 25.0, 2)
                else:
                    cand['pre_score'] = 90.0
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
            meta.setdefault('asset_id', compute_asset_id(meta.get('asset_mode', cand.get('source_name', '')), cand['source_url'], meta.get('sha256', '')))
            for k in ('object_name', 'categories', 'depicts', 'license_url', 'original_url', 'description_url'):
                if cand.get(k) and not meta.get(k):
                    meta[k] = cand[k]
            return {**meta, 'local_path': cached_path, 'cached': True, 'metrics': metrics, 'width': metrics['width'], 'height': metrics['height']}
        except Exception:
            pass

    try:
        if http_client is not None:
            img_resp = _request_with_retry(http_client, dl_url, max_attempts=2, provider=cand.get('source_name', 'DOWNLOAD'))
        else:
            with httpx.Client(timeout=18.0, headers={'User-Agent': WIKIMEDIA_USER_AGENT}, follow_redirects=True) as dl_client:
                img_resp = _request_with_retry(dl_client, dl_url, max_attempts=2, provider=cand.get('source_name', 'DOWNLOAD'))
        if img_resp is None or img_resp.status_code != 200 or len(img_resp.content) < 5000:
            return None
        with open(cached_path, 'wb') as out_f:
            out_f.write(img_resp.content)
        metrics = _validate_image_bytes_or_file(cached_path)
        sha256 = hashlib.sha256(img_resp.content).hexdigest()
        source_mode = cand.get('source_name', 'WIKIMEDIA_COMMONS')
        meta = {
            'asset_id': cand.get('asset_id') or compute_asset_id(source_mode, cand['source_url'], sha256),
            'asset_mode': source_mode,
            'commons_title': cand.get('commons_title', ''),
            'object_name': cand.get('object_name', ''),
            'description': cand.get('description', ''),
            'categories': list(cand.get('categories') or []),
            'depicts': list(cand.get('depicts') or []),
            'source_url': cand['source_url'],
            'original_url': cand.get('original_url', cand['source_url']),
            'download_url': dl_url,
            'description_url': cand.get('description_url', cand['source_url']),
            'license': cand['license'],
            'license_url': cand.get('license_url', ''),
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
        logger.warning("Candidate download/validation failed (%s): %s", dl_url, sanitize_log_text(dl_err))
        if os.path.exists(cached_path):
            try:
                os.remove(cached_path)
            except Exception:
                pass
        return None


def _generate_broadened_queries(queries: List[str], intent: Dict[str, Any]) -> List[str]:
    """Builds secondary keyword relaxations when primary queries return empty or exhausted sets."""
    out: List[str] = []
    seen = {q.lower() for q in queries}
    tokens = list(intent.get('custom_tokens') or intent.get('entity_tokens') or [])
    if len(tokens) >= 2:
        pair = f"{tokens[0]} {tokens[1]}"
        if pair.lower() not in seen:
            out.append(pair)
            seen.add(pair.lower())
    if tokens:
        for tok in tokens[:3]:
            if len(tok) >= 4 and tok.lower() not in seen:
                out.append(tok)
                seen.add(tok.lower())
    for q in intent.get('queries') or []:
        if q.lower() not in seen:
            out.append(q)
            seen.add(q.lower())
    return out[:6]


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
    exclude_asset_ids: Optional[Set[str]] = None,
    force_offline: bool = False,
    custom_query: Optional[str] = None,
    category: Optional[str] = None,
    total_scenes: int = 1,
    max_retries: int = 3,
    allow_fallback_on_fail: bool = True,
    diagnostics: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Self-healing universal visual asset selector:
    1. Distills natural-language or custom queries cleanly into searchable keyword variants.
    2. Queries multiple free permissive providers (Wikimedia Commons, Wikipedia PageImages,
       NASA Images, Openverse) with bounded retries (max 3), Retry-After backoff, and fallback.
    3. Downloads and inspects ACTUAL pixel integrity & perceptual hash, rejecting duplicates,
       previously used assets (by URL/hash/asset_id), low resolution, watermarks, or invalid licenses.
    4. Returns structured diagnostic telemetry cleanly; on explicit replacement with all strategies
       exhausted and allow_fallback_on_fail=False, raises structured error instead of silent repeat.
    """
    cache_dir = get_asset_cache_dir()
    prefer_portrait = format_type.upper() == 'SHORTS'
    diag = diagnostics if diagnostics is not None else {}
    diag.setdefault('retry_count', 0)
    diag.setdefault('recovery_actions', [])
    diag.setdefault('providers_tried', [])
    diag.setdefault('queries_tried', [])
    diag.setdefault('rejected_reasons', [])
    diag.setdefault('last_error_code', '')

    if custom_query is not None and not custom_query.strip():
        diag['last_error_code'] = 'INVALID_CUSTOM_QUERY'
        raise ValueError("INVALID_CUSTOM_QUERY: Custom search query cannot be blank.")

    scene_obj = {'visual_cue': visual_cue, 'narration': narration, 'visual_generation_prompt': visual_cue}
    requirement = extract_scene_visual_requirements(
        topic_title=topic_title or visual_cue,
        scene=scene_obj,
        category=category,
        custom_query=custom_query,
        scene_number=scene_number,
        total_scenes=total_scenes,
        format_type=format_type,
    )
    intent = analyze_scene_visual_intent(
        topic_title=topic_title or visual_cue,
        scene=scene_obj,
        category=requirement['category'],
        scene_number=scene_number,
        total_scenes=total_scenes,
        custom_query=custom_query,
    )
    queries = list(requirement['search_queries'])
    excl_ids = set(exclude_asset_ids or set())
    max_attempts = max(1, min(int(max_retries), 3))

    if not force_offline and queries:
        current_queries = list(queries)
        seen_attempt_urls: Set[str] = set(used_urls or set())
        best_choice: Optional[Dict[str, Any]] = None
        best_sort_key: Tuple[float, float] = (-1.0, -1.0)

        for attempt_idx in range(max_attempts):
            diag['retry_count'] = attempt_idx
            raw_candidates: List[Dict[str, Any]] = []
            diag['queries_tried'].extend(q for q in current_queries if q not in diag['queries_tried'])

            try:
                if attempt_idx == 0:
                    if requirement['category'] == 'SCIENCE_SPACE':
                        diag['providers_tried'].append('NASA_IMAGES')
                        raw_candidates.extend(search_nasa_images(
                            current_queries, exclude_urls=seen_attempt_urls, limit=8, intent=intent, diagnostics=diag, requirement=requirement
                        ))
                    diag['providers_tried'].append('WIKIMEDIA_COMMONS')
                    raw_candidates.extend(search_wikimedia_commons(
                        current_queries, prefer_portrait=prefer_portrait, exclude_urls=seen_attempt_urls,
                        limit=12, intent=intent, diagnostics=diag, requirement=requirement
                    ))
                elif attempt_idx == 1:
                    diag['recovery_actions'].append('Alternate provider WIKIPEDIA_PAGEIMAGES + secondary focused queries')
                    alt_queries = _generate_broadened_queries(current_queries, intent)
                    # Filter overly broad single-word queries cleanly
                    alt_queries = [aq for aq in alt_queries if aq.lower() not in {'shiva', 'temple', 'hindu', 'religion'}]
                    diag['queries_tried'].extend(q for q in alt_queries if q not in diag['queries_tried'])
                    diag['providers_tried'].append('WIKIPEDIA_PAGEIMAGES')
                    raw_candidates.extend(search_wikipedia_pageimages(
                        current_queries + alt_queries, prefer_portrait=prefer_portrait, exclude_urls=seen_attempt_urls,
                        limit=8, intent=intent, diagnostics=diag, requirement=requirement
                    ))
                    if alt_queries:
                        raw_candidates.extend(search_wikimedia_commons(
                            alt_queries, prefer_portrait=prefer_portrait, exclude_urls=seen_attempt_urls,
                            limit=12, intent=intent, diagnostics=diag, requirement=requirement
                        ))
                else:
                    diag['recovery_actions'].append('Retry attempt 3: Openverse + NASA/Commons focused verification')
                    broad_queries = [aq for aq in _generate_broadened_queries(current_queries, intent) if len(aq.split()) >= 2]
                    diag['providers_tried'].append('OPENVERSE')
                    raw_candidates.extend(search_openverse_images(
                        broad_queries or current_queries, exclude_urls=seen_attempt_urls,
                        limit=8, intent=intent, diagnostics=diag, requirement=requirement
                    ))
                    if not raw_candidates and broad_queries:
                        raw_candidates.extend(search_wikimedia_commons(
                            broad_queries, prefer_portrait=prefer_portrait, exclude_urls=seen_attempt_urls,
                            limit=12, intent=intent, diagnostics=diag, requirement=requirement
                        ))
            except Exception as search_err:
                logger.warning("Visual lookup attempt %d failed (%s)", attempt_idx + 1, sanitize_log_text(search_err))
                diag['recovery_actions'].append(f"Attempt {attempt_idx + 1} provider exception: {sanitize_log_text(search_err, 120)}")
                continue

            # Exclude previously rejected asset IDs cleanly
            raw_candidates = [
                c for c in raw_candidates
                if (c.get('asset_id') or compute_asset_id(c.get('source_name', ''), c.get('source_url', ''))) not in excl_ids
            ]
            raw_candidates.sort(key=lambda c: c.get('pre_score', 0.0), reverse=True)

            if not raw_candidates:
                if not diag['last_error_code']:
                    diag['last_error_code'] = 'EMPTY_SEARCH_RESULTS'
                continue

            evaluated: List[Dict[str, Any]] = []
            with httpx.Client(timeout=18.0, headers={'User-Agent': WIKIMEDIA_USER_AGENT}, follow_redirects=True) as dl_client:
                for idx_c, cand in enumerate(raw_candidates[:8]):
                    if best_choice and idx_c >= 3 and best_sort_key[0] >= 92.0 and best_sort_key[1] >= 85.0:
                        break
                    dl = _download_or_load_candidate(cand, cache_dir, http_client=dl_client)
                    if not dl:
                        diag['rejected_reasons'].append('DOWNLOAD_FAILED')
                        diag['last_error_code'] = 'DOWNLOAD_FAILED'
                        continue
                    dl_id = dl.get('asset_id') or compute_asset_id(dl.get('asset_mode', ''), dl.get('source_url', ''), dl.get('sha256', ''))
                    if dl_id in excl_ids or dl.get('source_url') in seen_attempt_urls:
                        diag['rejected_reasons'].append('SAME_ASSET_REPEATED')
                        diag['last_error_code'] = 'SAME_ASSET_REPEATED'
                        continue

                    metrics = dl['metrics']
                    ahash = metrics['ahash']
                    if used_hashes and any(hamming_distance_hex(ahash, uh) <= 6 for uh in used_hashes):
                        diag['rejected_reasons'].append('SAME_ASSET_REPEATED')
                        diag['last_error_code'] = 'SAME_ASSET_REPEATED'
                        evaluated.append({
                            'commons_title': cand.get('commons_title'),
                            'source_url': cand['source_url'],
                            'semantic_score': 0.0,
                            'visual_quality_score': 0.0,
                            'rejected': 'PERCEPTUAL_DUPLICATE',
                        })
                        continue

                    # GATE A: Hard Semantic Accuracy Verification (including Vision AI if installed)
                    sem = evaluate_candidate_semantic_accuracy(
                        {**dl, **cand},
                        requirement,
                        local_image_path=dl.get('local_path'),
                    )
                    is_candidate_eligible = bool(sem.get('semantic_passed') or sem.get('metadata_passed'))
                    if not is_candidate_eligible:
                        rej_code = str(sem.get('rejection_reason') or 'IRRELEVANT_IMAGE').split(':', 1)[0]
                        diag['rejected_reasons'].append(rej_code)
                        diag['last_error_code'] = rej_code if sem.get('semantic_status') != 'NEEDS_MANUAL_REVIEW' else 'NEEDS_MANUAL_REVIEW'
                        evaluated.append({
                            'commons_title': cand.get('commons_title'),
                            'source_url': cand['source_url'],
                            'license': cand.get('license'),
                            'semantic_passed': False,
                            'visually_verified': False,
                            'semantic_status': sem['semantic_status'],
                            'semantic_score': sem['semantic_score'],
                            'visual_quality_score': 0.0,
                            'actual_detected_subject': sem.get('actual_detected_subject', ''),
                            'rejected': sem.get('rejection_reason'),
                        })
                        continue

                    # GATE B: Visual Quality Evaluation (executed after Gate A metadata/vision eligibility)
                    qual = evaluate_candidate_visual_quality(
                        {**dl, **cand},
                        metrics=metrics,
                        format_type=format_type,
                    )
                    eval_entry = {
                        'commons_title': cand.get('commons_title'),
                        'source_url': cand['source_url'],
                        'license': cand.get('license'),
                        'semantic_passed': bool(sem['semantic_passed']),
                        'visually_verified': bool(sem.get('visually_verified', False)),
                        'semantic_status': sem['semantic_status'],
                        'semantic_score': sem['semantic_score'],
                        'visual_quality_score': qual['visual_quality_score'],
                        'actual_detected_subject': sem.get('actual_detected_subject', ''),
                        'rejected': qual.get('rejection_reason') or sem.get('rejection_reason'),
                        'breakdown': qual.get('breakdown'),
                    }
                    evaluated.append(eval_entry)
                    if not qual['quality_passed']:
                        diag['rejected_reasons'].append(str(qual.get('rejection_reason') or 'LOW_RESOLUTION').split(':', 1)[0])
                        continue

                    sort_key = (bool(sem.get('visually_verified')), float(sem['semantic_score']), float(qual['visual_quality_score']))
                    if best_sort_key == (0.0, 0.0) or sort_key > best_sort_key:
                        best_sort_key = sort_key
                        combined_score = round(sem['semantic_score'] * 0.65 + qual['visual_quality_score'] * 0.35, 2)
                        best_choice = {
                            **dl,
                            'asset_id': dl_id,
                            'category': requirement['category'],
                            'required_subject': requirement['primary_subject'],
                            'subject_type': requirement['subject_type'],
                            'actual_detected_subject': sem.get('actual_detected_subject', ''),
                            'semantic_passed': bool(sem['semantic_passed']),
                            'visually_verified': bool(sem.get('visually_verified', False)),
                            'metadata_passed': bool(sem.get('metadata_passed', False)),
                            'semantic_status': sem['semantic_status'],
                            'semantic_score': sem['semantic_score'],
                            'visual_quality_score': qual['visual_quality_score'],
                            'visual_quality_breakdown': qual['breakdown'],
                            'verification_mode': sem['verification_mode'],
                            'verification_reason': sem['reason'],
                            'rejection_reason': sem.get('rejection_reason'),
                            'signals_matched': sem['signals_matched'],
                            'selection_score': combined_score,
                            'score_breakdown': {
                                'semantic_accuracy_100': sem['semantic_score'],
                                'visual_quality_100': qual['visual_quality_score'],
                                **qual['breakdown'],
                            },
                            'visual_search_query': cand.get('query', current_queries[0]),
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

            diag['recovery_actions'].append(f"Attempt {attempt_idx + 1} yielded no verified semantic match; escalating recovery.")

        if not allow_fallback_on_fail:
            err_code = diag.get('last_error_code') or 'EMPTY_SEARCH_RESULTS'
            raise RuntimeError(
                f"{err_code}: Self-healing exhausted {max_attempts} attempts for '{requirement['primary_subject']}' across {', '.join(dict.fromkeys(diag['providers_tried'])) or 'providers'} without a semantically verified asset."
            )

    # Intelligent Fallback ONLY when offline fixture mode OR abstract/non-specific fallback allowed
    if not force_offline and not allow_fallback_on_fail:
        raise RuntimeError("EMPTY_SEARCH_RESULTS: No verified candidate passed semantic accuracy.")

    w, h = (1080, 1920) if prefer_portrait else (1280, 720)
    target_dir = output_dir or cache_dir
    os.makedirs(target_dir, exist_ok=True)
    digest = hashlib.sha256(f"{scene_number}:{visual_cue}:{narration}:{topic_title}:{custom_query or ''}".encode('utf-8')).hexdigest()[:16]
    proc_path = os.path.join(target_dir, f"illustration_scene_{scene_number:02d}_{digest}.png")
    generate_symbolic_artwork(
        output_path=proc_path,
        hint_text=f"{custom_query or ''} {visual_cue} {narration} {topic_title}",
        scene_number=scene_number,
        width=w,
        height=h,
    )
    metrics = _validate_image_bytes_or_file(proc_path)
    with open(proc_path, 'rb') as pf:
        file_sha = hashlib.sha256(pf.read()).hexdigest()
    asset_id = compute_asset_id('LOCAL_GENERATED_ILLUSTRATION', '', file_sha)
    sem_passed = bool(force_offline)
    return {
        'asset_id': asset_id,
        'asset_mode': 'LOCAL_GENERATED_ILLUSTRATION',
        'is_illustration': True,
        'category': requirement['category'],
        'required_subject': requirement['primary_subject'],
        'subject_type': requirement['subject_type'],
        'semantic_passed': sem_passed,
        'semantic_status': 'OFFLINE_ILLUSTRATION' if force_offline else 'NEEDS_MANUAL_REVIEW',
        'semantic_score': 75.0 if force_offline else 0.0,
        'visual_quality_score': 74.0,
        'verification_mode': 'OFFLINE_SYMBOLIC_FALLBACK' if force_offline else 'CONSERVATIVE_METADATA_AND_PIXEL_CHECKS',
        'verification_reason': 'Offline symbolic illustration generated in test/offline mode.' if force_offline else 'No verified external candidate matched required subject; manual image selection required.',
        'signals_matched': [],
        'commons_title': f"Local Symbolic Illustration (Scene {scene_number})",
        'object_name': f"Symbolic Illustration (Scene {scene_number})",
        'description': f"Generated illustration for: {(custom_query or visual_cue)[:120]}",
        'categories': [],
        'depicts': [],
        'source_url': '',
        'original_url': '',
        'download_url': '',
        'description_url': '',
        'license': 'LOCAL_GENERATED_ILLUSTRATION',
        'license_url': '',
        'artist': 'TubePilot Local Symbolic Illustrator',
        'query': queries[0] if queries else topic_title,
        'visual_search_query': queries[0] if queries else topic_title,
        'sha256': file_sha,
        'retrieved_at': datetime.now(timezone.utc).isoformat(),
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

        sc_sem_passed = meta.get('semantic_passed')
        is_local_fixture = (
            mode in ('', 'CUSTOM_LOCAL_IMAGE', 'SUPPLIED_ARTWORK', 'LOCAL_GENERATED_ILLUSTRATION')
            and lic in ('', 'LOCAL_CUSTOM', 'LOCAL_GENERATED_ILLUSTRATION')
            and sc_sem_passed is not False
        )
        default_sem = (
            'OFFLINE_ILLUSTRATION'
            if lic == 'LOCAL_GENERATED_ILLUSTRATION'
            else ('LOCAL_CUSTOM' if is_local_fixture else 'UNVERIFIED')
        )
        sc_sem_status = meta.get('semantic_status') or default_sem
        sc_visually_verified = bool(meta.get('visually_verified')) or sc_sem_status in (
            'VERIFIED_BY_VISION_AI',
            'VERIFIED_BY_HUMAN',
            'OFFLINE_ILLUSTRATION',
            'LOCAL_CUSTOM',
        )
        sc_sem_score = float(meta.get('semantic_score') or (75.0 if sc_visually_verified else 0.0))
        sc_vis_score = float(meta.get('visual_quality_score') or meta.get('selection_score') or (80.0 if not issues else 20.0))

        # Hard Semantic Gate: NEVER allow high visual quality to compensate for semantic failure or unverified metadata
        hard_issues = list(issues)
        if sc_sem_status in ('REJECTED', 'UNVERIFIED') or (sc_sem_passed is False and sc_sem_status != 'NEEDS_MANUAL_REVIEW'):
            msg = f"Semantic verification did not pass ({sc_sem_status}): {meta.get('rejection_reason') or meta.get('verification_reason') or 'Subject not verified.'}"
            issues.append(msg)
            hard_issues.append(msg)
        elif sc_sem_status == 'NEEDS_MANUAL_REVIEW' or not sc_visually_verified:
            issues.append(
                f"Semantic verification pending manual review ({sc_sem_status}): {meta.get('verification_reason') or 'Pixels require Vision AI or human verification.'}"
            )
        elif mode in ('WIKIMEDIA_COMMONS', 'WIKIPEDIA_PAGEIMAGES', 'NASA_IMAGES', 'OPENVERSE') and sc_sem_score < 70.0:
            msg = f"Semantic accuracy score {sc_sem_score}/100 below 70.0 minimum threshold."
            issues.append(msg)
            hard_issues.append(msg)

        if mode in ('WIKIMEDIA_COMMONS', 'WIKIPEDIA_PAGEIMAGES', 'NASA_IMAGES', 'OPENVERSE'):
            lic_ok, lic_msg = verify_image_license_strict({**meta, 'asset_mode': mode})
            if not lic_ok and lic_msg not in ' '.join(issues):
                issues.append(lic_msg)
                hard_issues.append(lic_msg)

        sc_score = sc_vis_score
        sc_passed = len(issues) == 0
        if not sc_passed:
            all_passed = False

        report_scenes.append({
            'scene_number': sc.get('scene_number', idx),
            'passed': sc_passed,
            'hard_passed': len(hard_issues) == 0,
            'semantic_passed': sc_sem_passed is True and sc_visually_verified and not hard_issues,
            'visually_verified': sc_visually_verified,
            'semantic_status': sc_sem_status,
            'semantic_score': sc_sem_score,
            'visual_quality_score': sc_vis_score,
            'selection_score': round((sc_sem_score * 0.65 + sc_vis_score * 0.35), 2) if sc_sem_score else sc_score,
            'required_subject': meta.get('required_subject') or '',
            'actual_detected_subject': meta.get('actual_detected_subject') or (
                f"Verified: {meta.get('commons_title') or meta.get('object_name')}"
                if sc_visually_verified
                else f"Unverified visually ({meta.get('commons_title') or meta.get('object_name') or 'unknown'})"
            ),
            'verification_mode': meta.get('verification_mode') or 'CONSERVATIVE_METADATA_AND_PIXEL_CHECKS',
            'verification_reason': meta.get('verification_reason') or '',
            'rejection_reason': meta.get('rejection_reason') or '',
            'asset_mode': mode or 'CUSTOM_LOCAL_IMAGE',
            'is_illustration': bool(meta.get('is_illustration', False)),
            'visual_search_query': meta.get('visual_search_query') or meta.get('query') or '',
            'commons_title': meta.get('commons_title', ''),
            'source_url': meta.get('source_url', ''),
            'description_url': meta.get('description_url', ''),
            'original_url': meta.get('original_url', meta.get('source_url', '')),
            'artist': meta.get('artist', ''),
            'license': lic or 'LOCAL_CUSTOM',
            'license_url': meta.get('license_url', ''),
            'sha256': meta.get('sha256', ''),
            'retrieved_at': meta.get('retrieved_at', ''),
            'resolution': f"{img_metrics['width']}x{img_metrics['height']}",
            'contrast_stddev': img_metrics['contrast_stddev'],
            'edge_sharpness': img_metrics['edge_sharpness'],
            'issues': issues,
            'hard_issues': hard_issues,
        })

    avg_score = round(sum(s['selection_score'] for s in report_scenes) / len(report_scenes), 2)
    avg_semantic = round(sum(s['semantic_score'] for s in report_scenes) / len(report_scenes), 2)
    avg_quality = round(sum(s['visual_quality_score'] for s in report_scenes) / len(report_scenes), 2)
    has_hard_failures = any(bool(s['hard_issues']) for s in report_scenes)
    has_manual_review = any(s['semantic_status'] == 'NEEDS_MANUAL_REVIEW' or not s['visually_verified'] for s in report_scenes)
    overall_sem_status = 'FAILED' if has_hard_failures else ('NEEDS_MANUAL_REVIEW' if has_manual_review else 'VERIFIED')
    return {
        'topic_title': topic_title,
        'overall_passed': all_passed,
        'overall_semantic_status': overall_sem_status,
        'scenes_count': len(report_scenes),
        'average_score': avg_score,
        'average_semantic_score': avg_semantic,
        'average_visual_quality_score': avg_quality,
        'verification_mode': detect_local_vision_model() and 'LOCAL_VISION_AI' or 'CONSERVATIVE_METADATA_AND_PIXEL_CHECKS',
        'scenes': report_scenes,
    }


def build_attribution_report(scenes: List[Dict[str, Any]], draft_id: str = '', topic_title: str = '') -> Dict[str, Any]:
    """Builds complete licensing and creator attribution report for all scene assets."""
    entries = []
    for idx, sc in enumerate(scenes, start=1):
        meta = sc.get('asset_metadata') or sc
        entries.append({
            'scene_number': sc.get('scene_number', idx),
            'commons_title': meta.get('commons_title', ''),
            'source_provider': meta.get('asset_mode', ''),
            'source_url': meta.get('source_url', ''),
            'original_image_url': meta.get('original_url') or meta.get('source_url', ''),
            'description_url': meta.get('description_url', ''),
            'artist': meta.get('artist', ''),
            'license': meta.get('license', ''),
            'license_url': meta.get('license_url', ''),
            'sha256': meta.get('sha256', ''),
            'download_timestamp': meta.get('retrieved_at', ''),
            'verification_mode': meta.get('verification_mode', 'CONSERVATIVE_METADATA_AND_PIXEL_CHECKS'),
            'semantic_status': meta.get('semantic_status', ''),
            'actual_detected_subject': meta.get('actual_detected_subject', ''),
        })
    return {
        'draft_id': draft_id,
        'topic_title': topic_title,
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'assets_count': len(entries),
        'assets': entries,
    }


def validate_scene_visuals(
    scenes: List[Dict[str, Any]],
    topic_title: str = '',
    allow_manual_review: bool = False,
) -> Dict[str, Any]:
    """
    Pre-render validation gate: raises ValueError if any scene fails hard visual quality/semantic checks,
    or if unverified scenes exist when allow_manual_review is False.
    """
    report = generate_visual_quality_report(scenes, topic_title=topic_title)
    if not report['overall_passed']:
        if allow_manual_review:
            bad = [f"Scene {s['scene_number']}: {'; '.join(s['hard_issues'])}" for s in report['scenes'] if s.get('hard_issues')]
        else:
            bad = [f"Scene {s['scene_number']}: {'; '.join(s['issues'])}" for s in report['scenes'] if not s['passed']]
        if bad:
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
            rgb_src = src.convert("RGB")
            src_ratio = rgb_src.width / max(rgb_src.height, 1)
            tgt_ratio = thumb_size[0] / max(thumb_size[1], 1)
            if abs(src_ratio - tgt_ratio) > 0.25:
                fitted = ImageOps.contain(rgb_src, thumb_size, method=Image.Resampling.LANCZOS)
                tile = Image.new("RGB", thumb_size, (20, 24, 34))
                tile.paste(fitted, ((thumb_size[0] - fitted.width) // 2, (thumb_size[1] - fitted.height) // 2))
            else:
                tile = ImageOps.fit(rgb_src, thumb_size, method=Image.Resampling.LANCZOS)
            sheet.paste(tile, (x, y + header_h))

    sheet.save(output_path, quality=95)
    return output_path
