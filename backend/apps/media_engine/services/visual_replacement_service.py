import copy
import hashlib
import logging
import os
import tempfile
from datetime import timedelta
from typing import Any, Dict, List, Optional, Set
from PIL import Image
from django.db import transaction
from django.utils import timezone

from apps.media_engine.models import MediaAsset, VisualOperation
from apps.media_engine.visuals.asset_resolver import (
    build_attribution_report,
    compute_asset_id,
    create_contact_sheet,
    validate_scene_visuals,
)
from apps.media_engine.visuals.error_registry import (
    VISUAL_ERROR_REGISTRY,
    classify_visual_exception,
    get_error_spec,
    sanitize_log_text,
)
from apps.media_engine.visuals.visual_intelligence import classify_content_category, distill_search_queries

logger = logging.getLogger('tubepilot.media.visual_replacement')


class VisualOperationError(RuntimeError):
    """Structured domain exception carrying sanitized VisualOperation audit context."""

    def __init__(self, code: str, message: str, operation_data: Optional[Dict[str, Any]] = None, http_status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.operation_data = operation_data or {}
        self.http_status = http_status


def _file_sha256(path: str) -> str:
    if not path or not os.path.exists(path):
        return ''
    hasher = hashlib.sha256()
    with open(path, 'rb') as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def _verify_png_or_image(path: str) -> None:
    if not path or not os.path.exists(path) or os.path.getsize(path) < 1000:
        raise ValueError(f"MISSING_ASSET_FILE: File missing or empty at {path}")
    with Image.open(path) as im:
        im.verify()


def serialize_visual_operation(op: VisualOperation) -> Dict[str, Any]:
    return {
        'id': str(op.id),
        'draft_id': str(op.draft_id),
        'scene_number': op.scene_number,
        'action': op.action,
        'status': op.status,
        'provider': op.provider,
        'search_query': op.search_query,
        'resolved_queries': op.resolved_queries or [],
        'previous_asset_id': op.previous_asset_id,
        'previous_source_url': op.previous_source_url,
        'new_asset_id': op.new_asset_id,
        'attempted_asset_url': op.attempted_asset_url,
        'license_name': op.license_name,
        'quality_score': op.quality_score,
        'contact_sheet_hash': op.contact_sheet_hash,
        'contact_sheet_version': op.contact_sheet_version,
        'retry_count': op.retry_count,
        'error_code': op.error_code,
        'error_message': op.error_message,
        'recovery_actions': op.recovery_actions or [],
        'manual_action_hint': op.manual_action_hint,
        'source_metadata': op.source_metadata or {},
        'created_at': op.created_at.isoformat() if op.created_at else None,
        'completed_at': op.completed_at.isoformat() if op.completed_at else None,
    }


def _get_preview_dir(draft_id: str) -> str:
    from apps.media_engine.video.ffmpeg_assembler import _get_draft_media_dir
    out = _get_draft_media_dir(draft_id, 'preview')
    os.makedirs(out, exist_ok=True)
    return out


def _rebuild_and_verify_contact_sheet(
    scenes_data: List[Dict[str, Any]],
    output_dir: str,
    draft_id: str,
    topic_title: str,
    prev_version: int = 0,
) -> Dict[str, Any]:
    composed_paths: List[str] = []
    labels: List[str] = []
    rendered_for_report: List[Dict[str, Any]] = []
    visual_assets_report: List[Dict[str, Any]] = []

    for idx, sc in enumerate(scenes_data):
        sn = int(sc.get('scene_number', idx + 1))
        sp = os.path.join(output_dir, f"preview_scene_{sn:02d}.png")
        _verify_png_or_image(sp)
        meta = dict(sc.get('selected_visual_asset') or {})
        if not meta.get('asset_id'):
            meta['asset_id'] = compute_asset_id(
                meta.get('asset_mode', ''), meta.get('source_url', ''), meta.get('sha256', '')
            )
        composed_paths.append(sp)
        sem_short = {
            'VERIFIED_BY_HUMAN': 'HUMAN_OK',
            'VERIFIED_BY_VISION_AI': 'VISION_OK',
            'NEEDS_MANUAL_REVIEW': 'REVIEW_REQ',
            'OFFLINE_ILLUSTRATION': 'OFFLINE_OK',
            'REJECTED': 'REJECTED',
        }.get(str(meta.get('semantic_status') or ''), str(meta.get('semantic_status') or 'REVIEW')[:10])
        labels.append(
            f"S{sn} v{meta.get('asset_version', 1)}: {sem_short} ({int(round(meta.get('semantic_score') or 0))})"
        )
        rendered_for_report.append({'scene_number': sn, 'image_path': sp, 'asset_metadata': meta})
        visual_assets_report.append({
            'scene_number': sn,
            'composed_frame_path': sp,
            'custom_visual_query': sc.get('custom_visual_query', ''),
            'visual_accepted': bool(sc.get('visual_accepted', False)),
            **meta,
        })

    report = validate_scene_visuals(rendered_for_report, topic_title=topic_title, allow_manual_review=True)
    contact_sheet_path = os.path.join(output_dir, f"{draft_id}_contact_sheet.png")
    fd, tmp_cs_path = tempfile.mkstemp(prefix=f"{draft_id}_cs_", suffix=".png", dir=output_dir)
    os.close(fd)
    try:
        create_contact_sheet(composed_paths, tmp_cs_path, labels=labels, cols=4)
        _verify_png_or_image(tmp_cs_path)
        os.replace(tmp_cs_path, contact_sheet_path)
    finally:
        if os.path.exists(tmp_cs_path):
            try:
                os.remove(tmp_cs_path)
            except Exception:
                pass

    cs_hash = _file_sha256(contact_sheet_path)
    if not cs_hash:
        raise ValueError("STALE_CONTACT_SHEET: Failed to verify regenerated contact sheet hash.")

    return {
        'contact_sheet_path': contact_sheet_path,
        'contact_sheet_hash': cs_hash,
        'contact_sheet_version': max(1, int(prev_version or 0) + 1),
        'visual_quality_report': report,
        'visual_assets': visual_assets_report,
    }


def _next_contact_sheet_version(draft) -> int:
    latest = (
        VisualOperation.objects.filter(draft=draft, status='COMPLETED')
        .order_by('-contact_sheet_version', '-completed_at')
        .values_list('contact_sheet_version', flat=True)
        .first()
    )
    if latest:
        return int(latest)
    latest_asset = (
        MediaAsset.objects.filter(draft=draft, asset_type='SCENE_SLIDE', source_metadata__is_contact_sheet=True)
        .order_by('-created_at')
        .first()
    )
    if latest_asset and isinstance(latest_asset.source_metadata, dict):
        return int(latest_asset.source_metadata.get('contact_sheet_version', 1))
    return 0


def get_authoritative_draft_visual_state(draft_id: str, output_dir: Optional[str] = None) -> Dict[str, Any]:
    """
    Loads the authoritative persisted scene visual state from DB, self-heals a missing/stale
    contact sheet directly from persisted scene images if needed, and returns recent audit records.
    """
    from apps.channels.models import VideoDraft

    draft = VideoDraft.objects.filter(id=draft_id).first()
    if not draft:
        raise ValueError(f"Draft {draft_id} not found.")
    script_ver = draft.script_versions.order_by('-version_number').first()
    scenes_data = list(script_ver.scene_breakdown) if script_ver and script_ver.scene_breakdown else []
    out_dir = output_dir or _get_preview_dir(str(draft.id))
    detected_category = classify_content_category(draft.title, draft.script)

    recent_ops = [
        serialize_visual_operation(op)
        for op in VisualOperation.objects.filter(draft=draft).order_by('-created_at')[:15]
    ]

    if not scenes_data:
        return {
            'draft_id': str(draft.id),
            'status': draft.status,
            'category': detected_category,
            'contact_sheet_path': None,
            'contact_sheet_hash': '',
            'contact_sheet_version': 0,
            'visual_quality_report': None,
            'visual_assets': [],
            'visual_operations': recent_ops,
        }

    all_scene_files_exist = all(
        os.path.exists(os.path.join(out_dir, f"preview_scene_{int(sc.get('scene_number', idx + 1)):02d}.png"))
        and (sc.get('selected_visual_asset') or {})
        for idx, sc in enumerate(scenes_data)
    )
    if not all_scene_files_exist:
        return {
            'draft_id': str(draft.id),
            'status': draft.status,
            'category': detected_category,
            'contact_sheet_path': None,
            'contact_sheet_hash': '',
            'contact_sheet_version': 0,
            'visual_quality_report': None,
            'visual_assets': [],
            'visual_operations': recent_ops,
        }

    cs_path = os.path.join(out_dir, f"{draft.id}_contact_sheet.png")
    latest_asset = (
        MediaAsset.objects.filter(draft=draft, asset_type='SCENE_SLIDE', source_metadata__is_contact_sheet=True)
        .order_by('-created_at')
        .first()
    )
    cur_version = _next_contact_sheet_version(draft)
    expected_hash = (
        (latest_asset.source_metadata or {}).get('contact_sheet_hash')
        if latest_asset and isinstance(latest_asset.source_metadata, dict)
        else ''
    )
    actual_hash = _file_sha256(cs_path)

    visual_assets = []
    rendered_for_report = []
    for idx, sc in enumerate(scenes_data):
        sn = int(sc.get('scene_number', idx + 1))
        sp = os.path.join(out_dir, f"preview_scene_{sn:02d}.png")
        meta = dict(sc.get('selected_visual_asset') or {})
        meta.setdefault('asset_id', compute_asset_id(meta.get('asset_mode', ''), meta.get('source_url', ''), meta.get('sha256', '')))
        rendered_for_report.append({'scene_number': sn, 'image_path': sp, 'asset_metadata': meta})
        visual_assets.append({
            'scene_number': sn,
            'composed_frame_path': sp,
            'custom_visual_query': sc.get('custom_visual_query', ''),
            'visual_accepted': bool(sc.get('visual_accepted', False)),
            **meta,
        })

    if not actual_hash or (expected_hash and actual_hash != expected_hash):
        rebuilt = _rebuild_and_verify_contact_sheet(
            scenes_data, out_dir, str(draft.id), draft.title, prev_version=cur_version
        )
        cs_path = rebuilt['contact_sheet_path']
        actual_hash = rebuilt['contact_sheet_hash']
        cur_version = rebuilt['contact_sheet_version']
        report = rebuilt['visual_quality_report']
        visual_assets = rebuilt['visual_assets']
    else:
        report = validate_scene_visuals(rendered_for_report, topic_title=draft.title, allow_manual_review=True)

    attribution = build_attribution_report(rendered_for_report, draft_id=str(draft.id), topic_title=draft.title)
    return {
        'draft_id': str(draft.id),
        'status': draft.status,
        'category': detected_category,
        'contact_sheet_path': cs_path,
        'contact_sheet_hash': actual_hash,
        'contact_sheet_version': cur_version or 1,
        'visual_quality_report': report,
        'attribution_report': attribution,
        'visual_assets': visual_assets,
        'visual_operations': recent_ops,
    }


def execute_scene_visual_operation(
    *,
    draft_id: str,
    action: str,
    scene_number: Optional[int] = None,
    custom_query: Optional[str] = None,
    output_dir: Optional[str] = None,
    force_offline_visuals: bool = False,
    idempotency_key: Optional[str] = None,
    verified_subject: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Implements the Universal Scene Replacement Contract cleanly and atomically:
    User Query -> Search -> Candidate Evaluation -> Asset Selection -> Asset Validation ->
    Persistence -> Contact Sheet Refresh -> UI Verification Payload.

    Guarantees:
    - Excludes previous asset URL, download_url, asset_id, and perceptual hash on Replace & Regenerate.
    - Never returns the same asset when a replacement or regeneration is requested.
    - Rolls back file & database mutations if validation or contact-sheet refresh fails.
    - Preserves PENDING_APPROVAL, existing video cuts, and script narration untouched.
    """
    from apps.channels.models import VideoDraft
    from apps.ai_engine.services.quality_gate import strip_production_directions
    from apps.media_engine.visuals.scene_visualizer import generate_scene_card
    from apps.media_engine.video.ffmpeg_assembler import preview_draft_visuals

    draft = VideoDraft.objects.filter(id=draft_id).first()
    if not draft:
        spec = get_error_spec('MISSING_ASSET_FILE')
        raise VisualOperationError(spec.code, f"Draft {draft_id} not found.", http_status=404)

    # Check idempotency key to prevent duplicate operations on retries/double-clicks
    clean_idem = (idempotency_key or '').strip()
    if clean_idem:
        existing_op = VisualOperation.objects.filter(
            draft=draft,
            idempotency_key=clean_idem,
            status='COMPLETED',
            created_at__gte=timezone.now() - timedelta(minutes=5),
        ).order_by('-created_at').first()
        if existing_op and isinstance(existing_op.source_metadata, dict) and existing_op.source_metadata.get('response_payload'):
            return existing_op.source_metadata['response_payload']

    script_ver = draft.script_versions.order_by('-version_number').first()
    out_dir = output_dir or _get_preview_dir(str(draft.id))
    os.makedirs(out_dir, exist_ok=True)
    detected_category = classify_content_category(draft.title, draft.script)

    if not script_ver or not script_ver.scene_breakdown:
        return preview_draft_visuals(draft_id, output_dir=out_dir, force_offline_visuals=force_offline_visuals)

    def _promote_human_verified(sc_obj: Dict[str, Any], confirmed_subject: Optional[str]) -> None:
        meta = dict(sc_obj.get('selected_visual_asset') or {})
        if meta.get('semantic_status') == 'REJECTED':
            raise VisualOperationError(
                'IRRELEVANT_IMAGE',
                f"Scene {sc_obj.get('scene_number')} failed hard semantic/license validation and cannot be accepted. Replace it first.",
                http_status=400,
            )
        subj_note = (confirmed_subject or '').strip()
        existing_actual = str(meta.get('actual_detected_subject') or '')
        if not subj_note:
            if existing_actual and not existing_actual.lower().startswith('unverified'):
                subj_note = existing_actual
            else:
                subj_note = f"Human visual inspection confirmed: {meta.get('required_subject') or meta.get('object_name') or meta.get('commons_title') or 'scene asset'}"
        sc_obj['visual_accepted'] = True
        if meta:
            sem_score = max(float(meta.get('semantic_score') or 0.0), 92.0)
            vis_score = float(meta.get('visual_quality_score') or 80.0)
            meta['visually_verified'] = True
            meta['semantic_passed'] = True
            meta['semantic_status'] = 'VERIFIED_BY_HUMAN'
            meta['verification_mode'] = 'HUMAN_PIXEL_INSPECTION'
            meta['actual_detected_subject'] = subj_note
            meta['semantic_score'] = round(sem_score, 2)
            meta['selection_score'] = round(sem_score * 0.65 + vis_score * 0.35, 2)
            meta['rejection_reason'] = None
            meta['verification_reason'] = f"Verified by human pixel inspection: {subj_note}."
            sc_obj['selected_visual_asset'] = meta

    if action in ('accept_all', 'accept_scene'):
        scenes_data = copy.deepcopy(list(script_ver.scene_breakdown))
        if action == 'accept_scene':
            if not scene_number:
                raise VisualOperationError('API_REQUEST_FAILURE', 'scene_number is required for accept_scene.', http_status=400)
            found_scene = False
            for sc in scenes_data:
                if int(sc.get('scene_number', 0)) == scene_number:
                    _promote_human_verified(sc, verified_subject)
                    found_scene = True
                    break
            if not found_scene:
                raise VisualOperationError('MISSING_ASSET_FILE', f'Scene {scene_number} not found.', http_status=404)
        else:
            for sc in scenes_data:
                _promote_human_verified(sc, None)
        script_ver.scene_breakdown = scenes_data
        script_ver.save(update_fields=['scene_breakdown', 'updated_at'])

        cur_ver = _next_contact_sheet_version(draft)
        missing = [
            idx for idx, sc in enumerate(scenes_data)
            if not os.path.exists(os.path.join(out_dir, f"preview_scene_{int(sc.get('scene_number', idx + 1)):02d}.png"))
        ]
        if missing:
            return preview_draft_visuals(draft_id, output_dir=out_dir, force_offline_visuals=force_offline_visuals)

        rebuilt = _rebuild_and_verify_contact_sheet(scenes_data, out_dir, str(draft.id), draft.title, prev_version=max(0, cur_ver - 1))
        op = VisualOperation.objects.create(
            organization=draft.organization,
            draft=draft,
            scene_number=scene_number if action == 'accept_scene' else None,
            action=action,
            idempotency_key=clean_idem,
            status='COMPLETED',
            contact_sheet_hash=rebuilt['contact_sheet_hash'],
            contact_sheet_version=rebuilt['contact_sheet_version'],
            quality_score=rebuilt['visual_quality_report']['average_score'],
            completed_at=timezone.now(),
        )
        return {
            'operation_id': str(op.id),
            'operation_status': 'COMPLETED',
            'draft_id': str(draft.id),
            'status': draft.status,
            'accepted': True,
            'category': detected_category,
            'contact_sheet_path': rebuilt['contact_sheet_path'],
            'contact_sheet_hash': rebuilt['contact_sheet_hash'],
            'contact_sheet_version': rebuilt['contact_sheet_version'],
            'visual_quality_report': rebuilt['visual_quality_report'],
            'visual_assets': rebuilt['visual_assets'],
            'visual_operation': serialize_visual_operation(op),
        }

    if not scene_number:
        spec = get_error_spec('API_REQUEST_FAILURE')
        raise VisualOperationError(spec.code, "scene_number is required for replace/regenerate actions.", http_status=400)

    scenes_snapshot = copy.deepcopy(list(script_ver.scene_breakdown))
    target_idx: Optional[int] = None
    used_urls: Set[str] = set()
    used_hashes: Set[str] = set()
    exclude_asset_ids: Set[str] = set()

    for idx, sc in enumerate(scenes_snapshot):
        snum = int(sc.get('scene_number', idx + 1))
        cur_asset = sc.get('selected_visual_asset') or {}
        cur_id = cur_asset.get('asset_id') or (
            compute_asset_id(cur_asset.get('asset_mode', ''), cur_asset.get('source_url', ''), cur_asset.get('sha256', ''))
            if (cur_asset.get('source_url') or cur_asset.get('sha256'))
            else ''
        )
        if snum == scene_number:
            target_idx = idx
            # CRITICAL FIX: Exclude previous asset for BOTH 'replace' AND 'regenerate'
            if cur_asset.get('source_url'):
                used_urls.add(cur_asset['source_url'])
            if cur_asset.get('download_url'):
                used_urls.add(cur_asset['download_url'])
            if cur_asset.get('perceptual_hash'):
                used_hashes.add(cur_asset['perceptual_hash'])
            if cur_id:
                exclude_asset_ids.add(cur_id)
        else:
            if cur_asset.get('source_url'):
                used_urls.add(cur_asset['source_url'])
            if cur_asset.get('download_url'):
                used_urls.add(cur_asset['download_url'])
            if cur_asset.get('perceptual_hash'):
                used_hashes.add(cur_asset['perceptual_hash'])
            if cur_id:
                exclude_asset_ids.add(cur_id)

    if target_idx is None:
        spec = get_error_spec('MISSING_ASSET_FILE')
        raise VisualOperationError(spec.code, f"Scene {scene_number} not found in draft {draft_id}.", http_status=404)

    target_sc = scenes_snapshot[target_idx]
    prev_asset = dict(target_sc.get('selected_visual_asset') or {})
    prev_asset_id = prev_asset.get('asset_id') or (
        compute_asset_id(prev_asset.get('asset_mode', ''), prev_asset.get('source_url', ''), prev_asset.get('sha256', ''))
        if (prev_asset.get('source_url') or prev_asset.get('sha256'))
        else ''
    )
    prev_source_url = prev_asset.get('source_url', '')
    prev_version = int(prev_asset.get('asset_version') or 1)
    effective_query = (
        custom_query.strip()
        if (custom_query is not None and action == 'replace')
        else (custom_query.strip() if custom_query and custom_query.strip() else target_sc.get('custom_visual_query', ''))
    )

    op = VisualOperation.objects.create(
        organization=draft.organization,
        draft=draft,
        scene_number=scene_number,
        action=action,
        idempotency_key=clean_idem,
        search_query=effective_query or str(target_sc.get('visual_cue', '')),
        previous_asset_id=prev_asset_id,
        previous_source_url=prev_source_url,
        status='SEARCHING',
    )

    # Validate explicit Replace query cleanly up-front before touching files/DB
    if action == 'replace':
        if custom_query is not None or target_sc.get('custom_visual_query'):
            try:
                distilled = distill_search_queries(effective_query)
                op.resolved_queries = distilled['queries']
                op.save(update_fields=['resolved_queries', 'updated_at'])
            except ValueError as q_err:
                spec = get_error_spec('INVALID_CUSTOM_QUERY')
                op.status = 'NEEDS_MANUAL_ACTION'
                op.error_code = spec.code
                op.error_message = sanitize_log_text(q_err)
                op.manual_action_hint = spec.manual_action
                op.completed_at = timezone.now()
                op.save(update_fields=['status', 'error_code', 'error_message', 'manual_action_hint', 'completed_at', 'updated_at'])
                raise VisualOperationError(spec.code, op.error_message, operation_data=serialize_visual_operation(op), http_status=400)

    # Snapshot files on disk so we can cleanly roll back on validation/DB/contact-sheet error
    img_path = os.path.join(out_dir, f"preview_scene_{scene_number:02d}.png")
    bg_path = os.path.join(out_dir, f"preview_scene_{scene_number:02d}_bg.jpg")
    ov_path = os.path.join(out_dir, f"preview_scene_{scene_number:02d}_overlay.png")
    cs_path = os.path.join(out_dir, f"{draft.id}_contact_sheet.png")
    backups: Dict[str, bytes] = {}
    for bp in (img_path, bg_path, ov_path, cs_path):
        if os.path.exists(bp):
            with open(bp, 'rb') as rf:
                backups[bp] = rf.read()

    diag: Dict[str, Any] = {}
    staging_path = os.path.join(out_dir, f"preview_scene_{scene_number:02d}.staging.png")

    def _rollback_all() -> None:
        # Restore DB snapshot
        try:
            script_ver.scene_breakdown = scenes_snapshot
            script_ver.save(update_fields=['scene_breakdown', 'updated_at'])
        except Exception as rb_db_err:
            logger.error("Rollback DB failed: %s", rb_db_err)
        # Restore disk snapshots & clean staging
        for fp in (img_path, bg_path, ov_path, cs_path):
            if fp in backups:
                with open(fp, 'wb') as wf:
                    wf.write(backups[fp])
        for tmp_p in (staging_path, staging_path.replace('.png', '_bg.jpg'), staging_path.replace('.png', '_overlay.png')):
            if os.path.exists(tmp_p):
                try:
                    os.remove(tmp_p)
                except Exception:
                    pass

    try:
        cue = target_sc.get('visual_generation_prompt') or target_sc.get('visual_cue') or draft.title
        raw_narration = target_sc.get('audio_narration') or target_sc.get('narration') or draft.title
        narration = strip_production_directions(raw_narration) or draft.title
        dur = float(target_sc.get('duration_sec') or target_sc.get('estimated_duration_sec') or 6.0)
        format_type = script_ver.format or 'LONG_FORM'

        op.status = 'EVALUATING'
        op.save(update_fields=['status', 'updated_at'])

        vis_res = generate_scene_card(
            scene_number=scene_number,
            total_scenes=len(scenes_snapshot),
            visual_cue=cue,
            audio_narration=narration,
            duration_sec=dur,
            output_path=staging_path,
            format_type=format_type,
            topic_title=draft.title,
            used_urls=used_urls,
            used_hashes=used_hashes,
            exclude_asset_ids=exclude_asset_ids,
            force_offline=force_offline_visuals,
            custom_query=effective_query or None,
            category=detected_category,
            # Online replace/regenerate never silently fall back to unrelated symbolic graphics
            allow_fallback_on_fail=bool(force_offline_visuals),
            diagnostics=diag,
        )

        op.status = 'VALIDATING'
        op.retry_count = int(diag.get('retry_count', 0))
        op.recovery_actions = list(diag.get('recovery_actions') or [])
        op.resolved_queries = list(diag.get('queries_tried') or op.resolved_queries or [])
        op.save(update_fields=['status', 'retry_count', 'recovery_actions', 'resolved_queries', 'updated_at'])

        meta = dict(vis_res.get('asset_metadata') or {})
        new_asset_id = meta.get('asset_id') or compute_asset_id(
            meta.get('asset_mode', ''), meta.get('source_url', ''), meta.get('sha256', '')
        )
        new_source_url = meta.get('source_url', '')
        meta['asset_id'] = new_asset_id
        meta['asset_version'] = prev_version + 1
        meta['visual_operation_id'] = str(op.id)
        meta['replaced_at'] = timezone.now().isoformat()

        op.provider = str(meta.get('asset_mode') or '')
        op.new_asset_id = new_asset_id
        op.attempted_asset_url = new_source_url
        op.license_name = str(meta.get('license') or '')
        op.quality_score = float(meta.get('selection_score') or 0.0)

        # Contract Check: replacement MUST produce a distinct valid asset unless offline single-placeholder
        if prev_asset_id and new_asset_id == prev_asset_id and not force_offline_visuals:
            raise ValueError("SAME_ASSET_REPEATED: Replacement selected the identical visual asset as before.")
        if prev_source_url and new_source_url and new_source_url == prev_source_url and not force_offline_visuals:
            raise ValueError("SAME_ASSET_REPEATED: Replacement returned the exact same source URL as the previous image.")

        _verify_png_or_image(staging_path)

        # Move staged scene assets atomically into live preview paths
        op.status = 'PERSISTING'
        op.save(update_fields=['status', 'updated_at'])

        os.replace(staging_path, img_path)
        st_bg = staging_path.replace('.png', '_bg.jpg')
        st_ov = staging_path.replace('.png', '_overlay.png')
        if os.path.exists(st_bg):
            os.replace(st_bg, bg_path)
        if os.path.exists(st_ov):
            os.replace(st_ov, ov_path)

        updated_scenes = copy.deepcopy(scenes_snapshot)
        updated_target = updated_scenes[target_idx]
        if effective_query:
            updated_target['custom_visual_query'] = effective_query
        updated_target['selected_visual_asset'] = meta
        updated_target['visual_accepted'] = False
        updated_scenes[target_idx] = updated_target

        with transaction.atomic():
            script_ver.scene_breakdown = updated_scenes
            script_ver.save(update_fields=['scene_breakdown', 'updated_at'])

        # Ensure all scene PNGs exist and regenerate contact sheet with updated hash + version
        op.status = 'REFRESHING_PREVIEW'
        op.save(update_fields=['status', 'updated_at'])

        for idx, sc in enumerate(updated_scenes):
            sn = int(sc.get('scene_number', idx + 1))
            sp = os.path.join(out_dir, f"preview_scene_{sn:02d}.png")
            if not os.path.exists(sp):
                cue_m = sc.get('visual_generation_prompt') or sc.get('visual_cue') or draft.title
                narr_m = strip_production_directions(sc.get('audio_narration') or sc.get('narration') or draft.title) or draft.title
                generate_scene_card(
                    scene_number=sn,
                    total_scenes=len(updated_scenes),
                    visual_cue=cue_m,
                    audio_narration=narr_m,
                    duration_sec=float(sc.get('duration_sec') or 6.0),
                    output_path=sp,
                    format_type=format_type,
                    topic_title=draft.title,
                    used_urls=used_urls,
                    used_hashes=used_hashes,
                    force_offline=force_offline_visuals,
                    custom_query=sc.get('custom_visual_query'),
                    category=detected_category,
                )

        cur_cs_version = _next_contact_sheet_version(draft)
        rebuilt = _rebuild_and_verify_contact_sheet(
            updated_scenes, out_dir, str(draft.id), draft.title, prev_version=cur_cs_version
        )

        # Record single authoritative MediaAsset entry for updated scene contact sheet
        width, height = (1080, 1920) if format_type.upper() == 'SHORTS' else (1280, 720)
        MediaAsset.objects.create(
            organization=draft.organization,
            draft=draft,
            asset_type='SCENE_SLIDE',
            title=f"Contact Sheet v{rebuilt['contact_sheet_version']} (S{scene_number}): {draft.title}"[:255],
            file_path=rebuilt['contact_sheet_path'],
            file_hash=rebuilt['contact_sheet_hash'],
            resolution=f"{width}x{height}",
            mime_type='image/png',
            source_metadata={
                'is_contact_sheet': True,
                'category': detected_category,
                'average_score': rebuilt['visual_quality_report']['average_score'],
                'contact_sheet_hash': rebuilt['contact_sheet_hash'],
                'contact_sheet_version': rebuilt['contact_sheet_version'],
                'updated_scene_number': scene_number,
                'visual_operation_id': str(op.id),
            },
        )

        op.status = 'COMPLETED'
        op.contact_sheet_hash = rebuilt['contact_sheet_hash']
        op.contact_sheet_version = rebuilt['contact_sheet_version']
        op.completed_at = timezone.now()

        recent_ops = [serialize_visual_operation(o) for o in VisualOperation.objects.filter(draft=draft).order_by('-created_at')[:15]]
        attribution = build_attribution_report(rebuilt['visual_assets'], draft_id=str(draft.id), topic_title=draft.title)
        import json as _json
        attr_path = os.path.join(out_dir, f"{draft.id}_attribution_report.json")
        with open(attr_path, 'w', encoding='utf-8') as af:
            _json.dump(attribution, af, ensure_ascii=False, indent=2)
        payload = {
            'operation_id': str(op.id),
            'operation_status': 'COMPLETED',
            'draft_id': str(draft.id),
            'status': draft.status,
            'updated_scene_number': scene_number,
            'previous_asset_id': prev_asset_id,
            'new_asset_id': new_asset_id,
            'category': detected_category,
            'contact_sheet_path': rebuilt['contact_sheet_path'],
            'contact_sheet_hash': rebuilt['contact_sheet_hash'],
            'contact_sheet_version': rebuilt['contact_sheet_version'],
            'visual_quality_report': rebuilt['visual_quality_report'],
            'attribution_report': attribution,
            'attribution_report_path': attr_path,
            'visual_assets': rebuilt['visual_assets'],
            'visual_operation': serialize_visual_operation(op),
            'visual_operations': recent_ops,
        }
        op.source_metadata = {
            'asset_metadata': meta,
            'providers_tried': diag.get('providers_tried', []),
            'rejected_reasons': list(dict.fromkeys(diag.get('rejected_reasons', []))),
            'response_payload': {k: v for k, v in payload.items() if k != 'visual_operations'},
        }
        op.save(
            update_fields=[
                'status', 'provider', 'new_asset_id', 'attempted_asset_url', 'license_name',
                'quality_score', 'contact_sheet_hash', 'contact_sheet_version',
                'source_metadata', 'completed_at', 'updated_at',
            ]
        )
        return payload

    except VisualOperationError:
        _rollback_all()
        raise
    except Exception as exc:
        _rollback_all()
        spec = classify_visual_exception(exc)
        op.status = 'NEEDS_MANUAL_ACTION' if spec.code in (
            'INVALID_CUSTOM_QUERY', 'EMPTY_SEARCH_RESULTS', 'SAME_ASSET_REPEATED', 'IRRELEVANT_IMAGE', 'INVALID_LICENSE'
        ) else 'FAILED'
        op.error_code = spec.code
        op.error_message = sanitize_log_text(exc)
        op.retry_count = int(diag.get('retry_count', 0))
        op.recovery_actions = list(diag.get('recovery_actions') or [])
        op.manual_action_hint = spec.manual_action
        op.completed_at = timezone.now()
        op.source_metadata = {
            'providers_tried': diag.get('providers_tried', []),
            'queries_tried': diag.get('queries_tried', []),
            'rejected_reasons': list(dict.fromkeys(diag.get('rejected_reasons', []))),
        }
        op.save(
            update_fields=[
                'status', 'error_code', 'error_message', 'retry_count', 'recovery_actions',
                'manual_action_hint', 'source_metadata', 'completed_at', 'updated_at',
            ]
        )
        http_code = 400 if spec.code == 'INVALID_CUSTOM_QUERY' else (422 if op.status == 'NEEDS_MANUAL_ACTION' else 502)
        raise VisualOperationError(
            spec.code,
            f"{spec.code}: {op.error_message}",
            operation_data=serialize_visual_operation(op),
            http_status=http_code,
        ) from exc
