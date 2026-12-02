import base64
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageFilter, ImageStat

logger = logging.getLogger('tubepilot.media.verifier')

ALLOWED_LICENSE_PREFIXES = (
    'public domain',
    'cc0',
    'cc-by',
    'cc by',
    'pd-',
    'nasa public domain',
    'gfdl',  # Only alongside permissive CC if dual-licensed; standalone GFDL handled strictly below
)
DISALLOWED_LICENSE_TOKENS = (
    'noncommercial',
    'nc-',
    'by-nc',
    'nd',
    'copyright',
    'fair use',
    'all rights reserved',
    'unknown',
    'unverified',
)
WATERMARK_INDICATORS = (
    'shutterstock', 'gettyimages', 'getty', 'istockphoto', 'alamy',
    'dreamstime', '123rf', 'depositphotos', 'vecteezy', 'watermark',
    'stockphoto', 'adobe stock', 'pond5', 'agefotostock',
)

_VISION_MODEL_CACHE: Dict[str, Any] = {'checked': False, 'model': None}


def detect_local_vision_model(force_refresh: bool = False) -> Optional[str]:
    """
    Probes the configured local Ollama instance for a multimodal vision-capable model.
    Returns None honestly if only text models (such as qwen2.5:3b) are installed —
    we NEVER claim visual AI inspection when no vision model exists.
    """
    if _VISION_MODEL_CACHE['checked'] and not force_refresh:
        return _VISION_MODEL_CACHE['model']
    base_url = os.environ.get('OLLAMA_BASE_URL', 'http://127.0.0.1:11434').rstrip('/')
    found: Optional[str] = None
    try:
        resp = httpx.get(f"{base_url}/api/tags", timeout=2.5)
        if resp.status_code == 200:
            models = (resp.json() or {}).get('models') or []
            for m in models:
                caps = [str(c).lower() for c in (m.get('capabilities') or [])]
                name = str(m.get('name') or m.get('model') or '')
                if 'vision' in caps or any(vk in name.lower() for vk in ('llava', 'vision', 'vl', 'minicpm-v', 'moondream')):
                    found = name
                    break
    except Exception:
        found = None
    _VISION_MODEL_CACHE['checked'] = True
    _VISION_MODEL_CACHE['model'] = found
    return found


def verify_image_license_strict(candidate: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Strictly verifies source licensing & attribution metadata before allowing candidate selection.
    Never classifies an asset as Public Domain without verifiable evidence.
    """
    lic = str(candidate.get('license') or '').strip()
    lic_url = str(candidate.get('license_url') or '').strip()
    cats = " ".join(str(c) for c in (candidate.get('categories') or [])).lower()
    asset_mode = str(candidate.get('asset_mode') or candidate.get('source_name') or '').upper()

    if asset_mode == 'LOCAL_GENERATED_ILLUSTRATION':
        return True, 'Local generated procedural artwork.'

    if not lic:
        return False, 'Missing license short name metadata.'

    low = lic.lower()
    if any(bad in low for bad in DISALLOWED_LICENSE_TOKENS):
        return False, f"Disallowed or restricted license: '{lic}'."

    if 'public domain' in low or 'pd' in low or 'cc0' in low:
        recognized_pd_tags = ('pd-old', 'pd-usgov', 'pd-self', 'pd-art', 'pd-user', 'cc-pd-mark')
        has_evidence = bool(
            ('nasa' in low and asset_mode == 'NASA_IMAGES')
            or low == 'cc0'
            or low == 'public domain'
            or 'creativecommons.org/publicdomain' in lic_url.lower()
            or any(tag in low or tag in cats for tag in recognized_pd_tags)
            or 'cc-zero' in cats
        )
        if not has_evidence:
            return False, f"Public domain claim '{lic}' lacks supporting Commons PD/CC0 metadata."
        return True, f"Verified public-domain / CC0 license ({lic})."

    if 'cc by-sa' in low or 'cc-by-sa' in low or 'cc by' in low or 'cc-by' in low:
        if lic_url and 'creativecommons.org/licenses/' not in lic_url.lower():
            return False, f"Invalid Creative Commons license URL: '{lic_url}'."
        return True, f"Verified Creative Commons attribution license ({lic})."

    return False, f"Unrecognized or unverified license '{lic}'."


def _inspect_with_local_vision_ai(
    image_path: str,
    requirement: Dict[str, Any],
    model_name: str,
) -> Optional[Dict[str, Any]]:
    """Executes genuine local multimodal Ollama inspection when a vision model is installed."""
    base_url = os.environ.get('OLLAMA_BASE_URL', 'http://127.0.0.1:11434').rstrip('/')
    try:
        with open(image_path, 'rb') as f:
            img_b64 = base64.b64encode(f.read()).decode('ascii')
        prompt = (
            "Inspect this image strictly for video scene suitability. Return ONLY valid JSON with keys: "
            "depicted_subject (string), subject_matches (boolean), forbidden_visible (boolean), "
            "foreground_people_distracting (boolean), confidence (number 0-100), reason (string). "
            f"Required subject: {requirement.get('primary_subject')}. "
            f"Required entities: {', '.join(requirement.get('required_entities', [])[:6])}. "
            f"Forbidden elements: {', '.join(requirement.get('forbidden_entities', [])[:8])}."
        )
        resp = httpx.post(
            f"{base_url}/api/generate",
            json={
                'model': model_name,
                'prompt': prompt,
                'images': [img_b64],
                'format': 'json',
                'stream': False,
            },
            timeout=25.0,
        )
        if resp.status_code != 200:
            return None
        parsed = json.loads((resp.json() or {}).get('response') or '{}')
        if not isinstance(parsed, dict) or 'subject_matches' not in parsed:
            return None
        return parsed
    except Exception as exc:
        logger.warning("Local vision AI check skipped (%s)", exc)
        return None


def _normalize_text_blob(value: str) -> str:
    cleaned = re.sub(r'[_\-/]+', ' ', str(value or '').lower())
    return re.sub(r'\s+', ' ', cleaned).strip()


def evaluate_candidate_semantic_accuracy(
    candidate: Dict[str, Any],
    requirement: Dict[str, Any],
    local_image_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Gate A (Hard Semantic Gate):
    Evaluates whether a candidate ACTUALLY depicts the scene's required subject/objects,
    independent of pixel sharpness/resolution.

    Anti-gaming rules enforced permanently:
    - Search query strings CANNOT justify relevance.
    - Filename match alone CANNOT pass without description/object/category corroboration
      (except explicit local vision AI verification).
    - Forbidden entities / conflicting deities / conflicting monuments / foreground people
      cause immediate hard failure.
    """
    title_raw = str(candidate.get('commons_title') or candidate.get('title') or '')
    obj_name_raw = str(candidate.get('object_name') or '')
    desc_raw = str(candidate.get('description') or '')
    cats_list = [str(c) for c in (candidate.get('categories') or [])]
    depicts_list = [str(d) for d in (candidate.get('depicts') or [])]
    url_raw = str(candidate.get('source_url') or '')
    human_verified = bool(candidate.get('human_verified', False))
    verified_subject = str(candidate.get('verified_subject') or candidate.get('actual_detected_subject') or '').strip()
    meta_label = (obj_name_raw or title_raw or 'Unnamed asset').strip()

    title_norm = _normalize_text_blob(title_raw)
    obj_norm = _normalize_text_blob(obj_name_raw)
    desc_norm = _normalize_text_blob(desc_raw)
    cats_norm = _normalize_text_blob(" ".join(cats_list))
    depicts_norm = _normalize_text_blob(" ".join(depicts_list))
    url_norm = _normalize_text_blob(url_raw)
    corroborating_text = f"{obj_norm} {desc_norm} {cats_norm} {depicts_norm}".strip()
    full_asset_text = f"{title_norm} {corroborating_text} {url_norm}".strip()

    # 1. License gate
    lic_ok, lic_reason = verify_image_license_strict(candidate)
    if not lic_ok:
        return {
            'semantic_passed': False,
            'metadata_passed': False,
            'visually_verified': False,
            'semantic_status': 'REJECTED',
            'semantic_score': 0.0,
            'verification_mode': 'CONSERVATIVE_METADATA_AND_PIXEL_CHECKS',
            'actual_detected_subject': f"Rejected before inspection ({lic_reason})",
            'rejection_reason': f"INVALID_LICENSE: {lic_reason}",
            'reason': lic_reason,
            'signals_matched': [],
        }

    # 2. Watermark / stock trap gate
    if any(wm in full_asset_text for wm in WATERMARK_INDICATORS):
        return {
            'semantic_passed': False,
            'metadata_passed': False,
            'visually_verified': False,
            'semantic_status': 'REJECTED',
            'semantic_score': 0.0,
            'verification_mode': 'CONSERVATIVE_METADATA_AND_PIXEL_CHECKS',
            'actual_detected_subject': f"Rejected watermarked asset ({meta_label})",
            'rejection_reason': 'WATERMARK_DETECTED: Commercial stock watermark marker detected.',
            'reason': 'Stock watermark indicator present.',
            'signals_matched': [],
        }

    # 3. Forbidden element / wrong monument / conflicting deity / foreground crowd check
    req_entities: List[str] = requirement.get('required_entities') or []
    forbidden_entities: List[str] = requirement.get('forbidden_entities') or []

    def _matches_phrase(blob: str, phrase: str) -> bool:
        p = _normalize_text_blob(phrase)
        if not p:
            return False
        return bool(re.search(rf'(?:^|\W){re.escape(p)}(?:$|\W)', blob))

    # Strict foreground people & personal-photo exclusion
    for forb in forbidden_entities:
        if _matches_phrase(full_asset_text, forb):
            # If the forbidden word IS literally part of the required entities, do not false-positive
            if any(_matches_phrase(forb, r) or _matches_phrase(r, forb) for r in req_entities):
                continue
            return {
                'semantic_passed': False,
                'metadata_passed': False,
                'visually_verified': False,
                'semantic_status': 'REJECTED',
                'semantic_score': 0.0,
                'verification_mode': 'CONSERVATIVE_METADATA_AND_PIXEL_CHECKS',
                'actual_detected_subject': f"Rejected conflicting metadata '{forb}' ({meta_label})",
                'rejection_reason': f"FORBIDDEN_ELEMENT_DETECTED: Asset metadata contains conflicting/forbidden subject '{forb}'.",
                'reason': f"Rejected due to forbidden/conflicting subject '{forb}'.",
                'signals_matched': [],
            }

    # Additional universal conflict: other named Hindu deities when an isolated object or different deity form is required
    if requirement.get('category') == 'DEVOTIONAL_MYTHOLOGY':
        subject_type = requirement.get('subject_type', '')
        other_deity_names = (
            'bhairava', 'virabhadra', 'ardhanarishvara', 'fusione maschile-femminile',
            'durga', 'mahisasuramardini', 'ganesha', 'hanuman', 'krishna', 'rama',
            'kali', 'lakshmi', 'saraswati', 'kartikeya', 'murugan', 'parvati riding',
            'dvarapala', 'entrance guardians',
        )
        for deity in other_deity_names:
            if _matches_phrase(full_asset_text, deity) and not any(deity in r or r in deity for r in req_entities):
                # Allow secondary context mention ONLY if the candidate's own ObjectName/Title IS the requested object/form
                obj_is_target = any(_matches_phrase(f"{obj_norm} {title_norm}", r) for r in req_entities)
                if subject_type == 'OBJECT' and not obj_is_target:
                    return {
                        'semantic_passed': False,
                        'metadata_passed': False,
                        'visually_verified': False,
                        'semantic_status': 'REJECTED',
                        'semantic_score': 0.0,
                        'verification_mode': 'CONSERVATIVE_METADATA_AND_PIXEL_CHECKS',
                        'actual_detected_subject': f"Depicts '{deity}' rather than isolated '{requirement.get('primary_subject')}'",
                        'rejection_reason': f"SUBJECT_MISMATCH: Candidate depicts deity '{deity}' rather than isolated object '{requirement.get('primary_subject')}'.",
                        'reason': f"Depicts '{deity}' instead of the required object.",
                        'signals_matched': [],
                    }
                if subject_type in ('DEITY_FORM', 'MONUMENT'):
                    return {
                        'semantic_passed': False,
                        'metadata_passed': False,
                        'visually_verified': False,
                        'semantic_status': 'REJECTED',
                        'semantic_score': 0.0,
                        'verification_mode': 'CONSERVATIVE_METADATA_AND_PIXEL_CHECKS',
                        'actual_detected_subject': f"Depicts distinct iconography '{deity}' instead of '{requirement.get('primary_subject')}'",
                        'rejection_reason': f"SUBJECT_MISMATCH: Candidate depicts distinct form '{deity}' instead of '{requirement.get('primary_subject')}'.",
                        'reason': f"Depicts distinct iconography '{deity}'.",
                        'signals_matched': [],
                    }

    # 4. Measure independent semantic signals (NEVER rely on filename alone or category alone!)
    signals_matched: List[str] = []
    title_match = any(_matches_phrase(title_norm, r) for r in req_entities)
    obj_match = any(_matches_phrase(obj_norm, r) for r in req_entities)
    desc_match = any(_matches_phrase(desc_norm, r) for r in req_entities)
    cat_match = any(_matches_phrase(cats_norm, r) for r in req_entities)
    depicts_match = any(_matches_phrase(depicts_norm, r) for r in req_entities)

    if title_match:
        signals_matched.append('filename_title')
    if obj_match:
        signals_matched.append('object_name')
    if desc_match:
        signals_matched.append('image_description')
    if cat_match:
        signals_matched.append('commons_categories')
    if depicts_match:
        signals_matched.append('structured_depicts')

    # Local Vision AI inspection if a vision model is installed
    vision_model = detect_local_vision_model()
    vision_result = None
    if vision_model and local_image_path and os.path.exists(local_image_path):
        vision_result = _inspect_with_local_vision_ai(local_image_path, requirement, vision_model)

    if vision_result is not None:
        if not vision_result.get('subject_matches') or vision_result.get('forbidden_visible') or (
            requirement.get('avoid_foreground_people') and vision_result.get('foreground_people_distracting')
        ):
            return {
                'semantic_passed': False,
                'metadata_passed': False,
                'visually_verified': True,
                'semantic_status': 'REJECTED',
                'semantic_score': float(vision_result.get('confidence', 20)),
                'verification_mode': 'LOCAL_VISION_AI',
                'vision_model': vision_model,
                'actual_detected_subject': str(vision_result.get('depicted_subject') or 'Unrecognized / mismatch in pixels'),
                'rejection_reason': f"VISION_AI_MISMATCH: {vision_result.get('reason', 'Required subject not clearly recognizable.')}",
                'reason': vision_result.get('reason', 'Vision model rejected candidate.'),
                'signals_matched': signals_matched,
            }
        signals_matched.append('local_vision_ai')

    # Anti-filename-only & anti-category-only rule:
    if not signals_matched and not human_verified:
        return {
            'semantic_passed': False,
            'metadata_passed': False,
            'visually_verified': False,
            'semantic_status': 'REJECTED',
            'semantic_score': 0.0,
            'verification_mode': 'LOCAL_VISION_AI' if vision_result else 'CONSERVATIVE_METADATA_AND_PIXEL_CHECKS',
            'actual_detected_subject': f"Missing required entity in metadata ({meta_label})",
            'rejection_reason': f"PRIMARY_SUBJECT_MISSING: None of required entities ({', '.join(req_entities[:4])}) verified in asset metadata.",
            'reason': 'Required subject not found in verified metadata.',
            'signals_matched': [],
        }

    # Check corroboration count: if ONLY filename_title or category matched -> cannot auto-verify or mark candidate eligible!
    metadata_missing = ('media lacking a description' in cats_norm) or (not desc_norm and not obj_norm)
    if not human_verified and (signals_matched == ['filename_title'] or (len(signals_matched) == 1 and 'local_vision_ai' not in signals_matched)):
        if signals_matched == ['commons_categories']:
            reason_txt = 'Category-only match without title/description corroboration; requires human review.'
            code_txt = 'CATEGORY_ONLY_UNVERIFIED'
        else:
            reason_txt = 'Filename match alone without description/object/category corroboration; requires human review.'
            code_txt = 'FILENAME_ONLY_UNVERIFIED'
        return {
            'semantic_passed': False,
            'metadata_passed': False,
            'visually_verified': False,
            'semantic_status': 'NEEDS_MANUAL_REVIEW',
            'semantic_score': 48.0,
            'verification_mode': 'CONSERVATIVE_METADATA_AND_PIXEL_CHECKS',
            'actual_detected_subject': f"Unverified visually ({signals_matched[0]} claim only: {meta_label})",
            'rejection_reason': f"{code_txt}: {reason_txt}",
            'reason': reason_txt,
            'signals_matched': signals_matched,
        }

    # 5. Compute Metadata / Visual Accuracy Score (0-100) cleanly separated from Visual Quality
    signal_pts = min(len(signals_matched) * 12.0, 40.0)
    if 'object_name' in signals_matched or 'image_description' in signals_matched:
        signal_pts = min(40.0, signal_pts + 8.0)

    matched_entities_count = sum(1 for r in req_entities if _matches_phrase(full_asset_text, r))
    coverage_pts = min(matched_entities_count / max(min(len(req_entities), 2), 1), 1.0) * 30.0

    sec_hits = sum(1 for s in (requirement.get('secondary_subjects') or []) if _matches_phrase(full_asset_text, s))
    pos_hits = sum(1 for p in (requirement.get('positive_hints') or []) if _matches_phrase(full_asset_text, p))
    domain_pts = min(10.0 + sec_hits * 3.0 + pos_hits * 2.0, 20.0)
    if metadata_missing and 'commons_categories' not in signals_matched:
        domain_pts = max(0.0, domain_pts - 8.0)

    clean_pts = 10.0
    raw_score = round(min(100.0, signal_pts + coverage_pts + domain_pts + clean_pts), 2)

    if vision_result is not None:
        if raw_score < 70.0:
            return {
                'semantic_passed': False,
                'metadata_passed': True,
                'visually_verified': False,
                'semantic_status': 'NEEDS_MANUAL_REVIEW',
                'semantic_score': raw_score,
                'verification_mode': 'LOCAL_VISION_AI',
                'vision_model': vision_model,
                'actual_detected_subject': str(vision_result.get('depicted_subject') or meta_label),
                'rejection_reason': f"LOW_SEMANTIC_CONFIDENCE: Combined score {raw_score}/100 below 70.0 threshold.",
                'reason': f"Combined score {raw_score}/100 requires human review.",
                'signals_matched': signals_matched,
            }
        return {
            'semantic_passed': True,
            'metadata_passed': True,
            'visually_verified': True,
            'semantic_status': 'VERIFIED_BY_VISION_AI',
            'semantic_score': raw_score,
            'verification_mode': 'LOCAL_VISION_AI',
            'vision_model': vision_model,
            'actual_detected_subject': str(vision_result.get('depicted_subject') or meta_label),
            'rejection_reason': None,
            'reason': f"Verified by local vision model ({vision_model}) and corroborated metadata ({', '.join(signals_matched)}).",
            'signals_matched': signals_matched,
        }

    if human_verified:
        return {
            'semantic_passed': True,
            'metadata_passed': True,
            'visually_verified': True,
            'semantic_status': 'VERIFIED_BY_HUMAN',
            'semantic_score': max(raw_score, 90.0),
            'verification_mode': 'HUMAN_PIXEL_INSPECTION',
            'actual_detected_subject': verified_subject or f"Verified in pixels: {requirement.get('primary_subject')}",
            'rejection_reason': None,
            'reason': f"Verified by human pixel inspection: {verified_subject or meta_label}.",
            'signals_matched': signals_matched + ['human_pixel_inspection'],
        }

    # STRICT HONESTY RULE: Metadata + pixel dimension/contrast checks alone CANNOT inspect image pixels.
    # Never claim VERIFIED or 100/100 from metadata alone! Cap score <= 75.0 and mark NEEDS_MANUAL_REVIEW.
    capped_score = round(min(75.0, raw_score * 0.75), 2)
    metadata_eligible = capped_score >= 52.0
    return {
        'semantic_passed': False,
        'metadata_passed': metadata_eligible,
        'visually_verified': False,
        'semantic_status': 'NEEDS_MANUAL_REVIEW',
        'semantic_score': capped_score,
        'verification_mode': 'CONSERVATIVE_METADATA_AND_PIXEL_CHECKS',
        'actual_detected_subject': (
            f"Unverified visually (metadata claim: {meta_label}; text-only Ollama cannot inspect pixels)"
        ),
        'rejection_reason': (
            f"UNVERIFIED_VISUALLY: Corroborated metadata score {capped_score}/75.0 cap, "
            f"but no multimodal Vision AI model is installed; human pixel inspection required."
        ),
        'reason': (
            f"Metadata corroborated across {len(signals_matched)} signals ({', '.join(signals_matched)}); "
            f"capped at {capped_score}/100 (NEEDS_MANUAL_REVIEW) until Vision AI or human pixel confirmation."
        ),
        'signals_matched': signals_matched,
    }


def evaluate_candidate_visual_quality(
    candidate: Dict[str, Any],
    *,
    metrics: Optional[Dict[str, Any]] = None,
    format_type: str = 'SHORTS',
) -> Dict[str, Any]:
    """
    Gate B (Evaluated ONLY AFTER Gate A Semantic Accuracy passes):
    Scores purely pixel resolution, sharpness, lighting/contrast, aspect alignment, and crop suitability.
    Cannot ever override a failed Gate A decision.
    """
    w = int((metrics or {}).get('width') or candidate.get('width') or 0)
    h = int((metrics or {}).get('height') or candidate.get('height') or 0)
    if w < 600 or h < 480:
        return {
            'quality_passed': False,
            'visual_quality_score': 0.0,
            'rejection_reason': f'LOW_RESOLUTION: {w}x{h}px below 600x480 minimum.',
            'breakdown': {},
        }

    # 1. Resolution & clarity (0-25)
    min_dim = min(w, h)
    res_pts = 25.0 if min_dim >= 1200 else (21.0 if min_dim >= 900 else (17.0 if min_dim >= 700 else 13.0))

    # 2. Sharpness & tonal contrast / lighting (0-30)
    if metrics:
        std = float(metrics.get('contrast_stddev', 0.0))
        edge = float(metrics.get('edge_sharpness', 0.0))
        if std < 8.0 or edge < 4.0:
            return {
                'quality_passed': False,
                'visual_quality_score': 0.0,
                'rejection_reason': 'CORRUPT_OR_BLURRY_IMAGE: Image contrast/sharpness failed threshold.',
                'breakdown': {},
            }
        contrast_pts = min(std / 48.0, 1.0) * 15.0
        sharp_pts = min(edge / 22.0, 1.0) * 15.0
        pixel_pts = round(contrast_pts + sharp_pts, 2)
    else:
        pixel_pts = 20.0

    # 3. Aspect ratio & crop suitability without distortion (0-25)
    ratio = (w / float(h)) if h > 0 else 1.0
    is_shorts = format_type.upper() == 'SHORTS'
    if is_shorts:
        if 0.45 <= ratio <= 0.85:
            aspect_pts = 25.0
        elif 0.85 < ratio <= 1.25:
            aspect_pts = 20.5
        elif ratio <= 1.65:
            aspect_pts = 15.5
        else:
            aspect_pts = 9.0
    else:
        if 1.3 <= ratio <= 2.0:
            aspect_pts = 25.0
        elif 0.9 <= ratio < 1.3:
            aspect_pts = 19.0
        else:
            aspect_pts = 12.0

    # 4. License bonus & composition head-room (0-20)
    lic = str(candidate.get('license') or '').lower()
    comp_pts = 20.0 if ('public domain' in lic or 'cc0' in lic) else 18.0

    quality_score = round(res_pts + pixel_pts + aspect_pts + comp_pts, 2)
    return {
        'quality_passed': quality_score >= 65.0,
        'visual_quality_score': quality_score,
        'rejection_reason': None if quality_score >= 65.0 else f'LOW_VISUAL_QUALITY: {quality_score}/100',
        'breakdown': {
            'resolution_clarity_25': res_pts,
            'sharpness_lighting_30': pixel_pts,
            'aspect_crop_25': aspect_pts,
            'composition_license_20': comp_pts,
        },
    }
