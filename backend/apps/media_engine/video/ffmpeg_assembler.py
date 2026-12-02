import hashlib
import logging
import math
import os
import subprocess
from typing import Any, Callable, Dict, List, Optional, Set
import imageio_ffmpeg

from apps.media_engine.visuals.asset_resolver import (
    create_contact_sheet,
    generate_visual_quality_report,
    resolve_scene_visual_asset,
    validate_scene_visuals,
)
from apps.media_engine.visuals.visual_intelligence import classify_content_category

logger = logging.getLogger('tubepilot.media.assembler')


def calculate_file_sha256(file_path: str) -> str:
    """Calculates cryptographic SHA-256 hash of a local binary file in 64KB blocks."""
    hasher = hashlib.sha256()
    with open(file_path, 'rb') as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def _get_draft_media_dir(draft_id: str, *subdirs: str) -> str:
    """Resolves canonical workspace media/videos/<draft_id>/ directory consistent with MediaPreviewFileView."""
    try:
        from django.conf import settings
        if settings.configured:
            base = os.path.abspath(os.path.join(settings.BASE_DIR, '..', 'media', 'videos', str(draft_id), *subdirs))
            os.makedirs(base, exist_ok=True)
            return base
    except Exception:
        pass
    base = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'media', 'videos', str(draft_id), *subdirs))
    os.makedirs(base, exist_ok=True)
    return base


def assemble_single_scene_clip(
    image_path: str,
    audio_path: str,
    output_clip_path: str,
    duration_sec: float,
    artwork_path: Optional[str] = None,
    overlay_path: Optional[str] = None,
    width: int = 1080,
    height: int = 1920,
    scene_index: int = 0,
    enable_motion: bool = True,
) -> str:
    """
    Renders a single scene MP4 clip combining full-screen artwork (with subtle Ken Burns
    zoom/pan & fade transitions when overlay_path/artwork_path provided) with audio narration.
    """
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    os.makedirs(os.path.dirname(os.path.abspath(output_clip_path)), exist_ok=True)
    dur = max(float(duration_sec), 1.0)
    fps = 25
    total_frames = max(int(math.ceil(dur * fps)) + 4, fps)
    fade_d = min(0.30, dur * 0.2)
    fade_out_st = max(dur - fade_d, 0.2)

    if enable_motion and artwork_path and overlay_path and os.path.exists(artwork_path) and os.path.exists(overlay_path):
        # Alternate gentle zoom-in vs zoom-out/pan across scenes for organic visual flow
        mode = scene_index % 3
        if mode == 0:
            zp = f"zoompan=z='min(zoom+0.0007,1.10)':d={total_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}"
        elif mode == 1:
            zp = f"zoompan=z='1.08':d={total_frames}:x='(iw-iw/zoom)*on/{total_frames}':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}"
        else:
            zp = f"zoompan=z='if(eq(on,1),1.10,max(1.00,zoom-0.0007))':d={total_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}"

        filter_complex = (
            f"[0:v]{zp}[bg];"
            f"[1:v]scale={width}:{height}[hud];"
            f"[bg][hud]overlay=0:0:shortest=1,"
            f"fade=t=in:st=0:d={fade_d:.2f},fade=t=out:st={fade_out_st:.2f}:d={fade_d:.2f},"
            f"format=yuv420p[v]"
        )
        cmd = [
            ffmpeg_exe,
            '-y',
            '-i', artwork_path,
            '-loop', '1',
            '-i', overlay_path,
            '-i', audio_path,
            '-filter_complex', filter_complex,
            '-map', '[v]',
            '-map', '2:a',
            '-c:v', 'libx264',
            '-preset', 'veryfast',
            '-c:a', 'aac',
            '-b:a', '192k',
            '-t', f"{dur:.3f}",
            '-shortest',
            output_clip_path,
        ]
    else:
        cmd = [
            ffmpeg_exe,
            '-y',
            '-loop', '1',
            '-i', image_path,
            '-i', audio_path,
            '-vf', f"scale={width}:{height},fade=t=in:st=0:d={fade_d:.2f},fade=t=out:st={fade_out_st:.2f}:d={fade_d:.2f},format=yuv420p",
            '-c:v', 'libx264',
            '-tune', 'stillimage',
            '-preset', 'veryfast',
            '-c:a', 'aac',
            '-b:a', '192k',
            '-t', f"{dur:.3f}",
            '-shortest',
            output_clip_path,
        ]

    res = subprocess.run(cmd, capture_output=True, text=True, errors='ignore')
    if res.returncode != 0:
        logger.error("FFmpeg clip assembly failed: %s", res.stderr)
        raise RuntimeError(f"FFmpeg clip rendering failed: {res.stderr[-400:]}")
    return output_clip_path


def assemble_video_from_scenes(
    scenes: List[Dict[str, Any]],
    output_video_path: str,
    temp_dir: Optional[str] = None,
    width: int = 1080,
    height: int = 1920,
    enable_motion: bool = True,
) -> Dict[str, Any]:
    """
    Validates every scene visual, renders scene clips with motion & transitions,
    concatenates into a synchronized MP4, and computes SHA-256 hash.
    """
    validate_scene_visuals(scenes)

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    os.makedirs(os.path.dirname(os.path.abspath(output_video_path)), exist_ok=True)
    temp_dir = temp_dir or os.path.join(os.path.dirname(output_video_path), 'temp_clips')
    os.makedirs(temp_dir, exist_ok=True)

    clip_paths = []
    total_duration = 0.0

    for idx, sc in enumerate(scenes):
        img_p = sc['image_path']
        aud_p = sc['audio_path']
        dur = float(sc.get('duration_sec', 5.0))
        total_duration += dur

        clip_path = os.path.join(temp_dir, f"clip_{idx:03d}.mp4")
        assemble_single_scene_clip(
            image_path=img_p,
            audio_path=aud_p,
            output_clip_path=clip_path,
            duration_sec=dur,
            artwork_path=sc.get('artwork_path'),
            overlay_path=sc.get('overlay_path'),
            width=width,
            height=height,
            scene_index=idx,
            enable_motion=enable_motion,
        )
        clip_paths.append(clip_path)

    concat_list_file = os.path.join(temp_dir, 'concat_list.txt')
    with open(concat_list_file, 'w', encoding='utf-8') as f:
        for cp in clip_paths:
            norm_path = cp.replace('\\', '/')
            f.write(f"file '{norm_path}'\n")

    concat_cmd = [
        ffmpeg_exe,
        '-y',
        '-f', 'concat',
        '-safe', '0',
        '-i', concat_list_file,
        '-c', 'copy',
        output_video_path,
    ]
    res = subprocess.run(concat_cmd, capture_output=True, text=True, errors='ignore')
    if res.returncode != 0:
        concat_cmd_reencode = [
            ffmpeg_exe,
            '-y',
            '-f', 'concat',
            '-safe', '0',
            '-i', concat_list_file,
            '-c:v', 'libx264',
            '-c:a', 'aac',
            output_video_path,
        ]
        res = subprocess.run(concat_cmd_reencode, capture_output=True, text=True, errors='ignore')
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg concat failed: {res.stderr[-400:]}")

    file_size = os.path.getsize(output_video_path)
    video_sha256 = calculate_file_sha256(output_video_path)

    for cp in clip_paths:
        try:
            if os.path.exists(cp):
                os.remove(cp)
        except Exception:
            pass
    try:
        if os.path.exists(concat_list_file):
            os.remove(concat_list_file)
    except Exception:
        pass

    return {
        'success': True,
        'output_video_path': output_video_path,
        'sha256_hash': video_sha256,
        'duration_sec': round(total_duration, 2),
        'file_size_bytes': file_size,
        'scenes_count': len(scenes),
    }


def assemble_draft_video(
    draft_id: str,
    output_dir: Optional[str] = None,
    force_offline_audio: bool = False,
    force_offline_visuals: bool = False,
    enable_motion: bool = True,
    preview_only: bool = False,
    output_filename: Optional[str] = None,
) -> Dict[str, Any]:
    """
    End-to-end synthesizer taking a VideoDraft and its ScriptVersion:
    1. Resolves distinct, legally reusable Wikimedia Commons artwork (or local symbolic art) per scene.
    2. Generates voiceover narration for each scene (English or Hindi).
    3. Composes visual frames + transparent subtitle HUDs and validates every visual before render.
    4. Assembles multi-scene MP4 with subtle Ken Burns motion and fade transitions via FFmpeg.
    5. Optionally binds output cut + MediaAsset records while preserving PENDING_APPROVAL safety.
    """
    from apps.channels.models import VideoDraft
    from apps.media_engine.models import MediaAsset
    from apps.media_engine.audio.factory import get_audio_engine
    from apps.media_engine.visuals.scene_visualizer import generate_scene_card
    from apps.media_engine.visuals.thumbnail_generator import generate_thumbnail
    from apps.ai_engine.services.quality_gate import strip_production_directions

    draft = VideoDraft.objects.filter(id=draft_id).first()
    if not draft:
        raise ValueError(f"Draft {draft_id} not found.")

    if draft.status in ('QUALITY_FAILED', 'NEEDS_REVISION', 'REJECTED', 'GENERATING'):
        raise ValueError(f"Video rendering blocked: Draft status is '{draft.status}'. Script must pass quality review first.")

    script_ver = draft.script_versions.order_by('-version_number').first()
    if script_ver and script_ver.quality_status in ('QUALITY_FAILED', 'NEEDS_REVISION'):
        raise ValueError(f"Video rendering blocked: ScriptVersion quality status is '{script_ver.quality_status}'.")

    output_dir = output_dir or _get_draft_media_dir(str(draft.id))
    os.makedirs(output_dir, exist_ok=True)

    scenes_data = script_ver.scene_breakdown if script_ver and script_ver.scene_breakdown else [
        {
            'scene_number': 1,
            'visual_cue': f"Topic illustration for {draft.title}",
            'audio_narration': draft.script or draft.title,
            'duration_sec': 8.0,
        }
    ]

    lang = script_ver.language if script_ver else 'en'
    format_type = script_ver.format if script_ver else 'LONG_FORM'
    width, height = (1080, 1920) if format_type.upper() == 'SHORTS' else (1280, 720)
    audio_engine = get_audio_engine(language=lang, force_offline=force_offline_audio)

    rendered_scenes: List[Dict[str, Any]] = []
    visual_assets_report: List[Dict[str, Any]] = []
    used_urls: Set[str] = set()
    used_hashes: Set[str] = set()
    detected_category = classify_content_category(draft.title, draft.script)

    for idx, sc in enumerate(scenes_data):
        sc_num = sc.get('scene_number', idx + 1)
        cue = sc.get('visual_generation_prompt') or sc.get('visual_cue') or draft.title
        raw_narration = sc.get('audio_narration') or sc.get('narration') or draft.title
        narration = strip_production_directions(raw_narration) or draft.title
        dur = float(sc.get('duration_sec') or sc.get('estimated_duration_sec') or 6.0)

        audio_path = os.path.join(output_dir, f"audio_scene_{sc_num:02d}.mp3")
        audio_res = audio_engine.synthesize(text=narration, output_path=audio_path)
        actual_duration = float(audio_res.get('duration_sec', dur))

        # Reuse user-accepted/selected visual asset if already cached & valid for this scene
        selected_override = sc.get('selected_visual_asset') or {}
        preset_raw_path = selected_override.get('local_path') if selected_override.get('local_path') and os.path.exists(selected_override.get('local_path', '')) else None
        custom_q = sc.get('custom_visual_query')

        img_path = os.path.join(output_dir, f"visual_scene_{sc_num:02d}.png")
        vis_res = generate_scene_card(
            scene_number=sc_num,
            total_scenes=len(scenes_data),
            visual_cue=cue,
            audio_narration=narration,
            duration_sec=actual_duration,
            output_path=img_path,
            format_type=format_type,
            topic_title=draft.title,
            artwork_path=preset_raw_path,
            preset_asset_meta=selected_override if preset_raw_path else None,
            used_urls=used_urls,
            used_hashes=used_hashes,
            force_offline=force_offline_visuals,
            custom_query=custom_q,
            category=detected_category,
        )

        rendered_scenes.append({
            'scene_number': sc_num,
            'image_path': vis_res['file_path'],
            'artwork_path': vis_res['artwork_path'],
            'overlay_path': vis_res['overlay_path'],
            'audio_path': audio_res['file_path'],
            'duration_sec': actual_duration,
            'asset_metadata': vis_res.get('asset_metadata', {}),
        })
        visual_assets_report.append({
            'scene_number': sc_num,
            'badge_title': vis_res.get('badge_title', ''),
            'composed_frame_path': vis_res['file_path'],
            'artwork_path': vis_res['artwork_path'],
            **vis_res.get('asset_metadata', {}),
        })

    # Pre-render validation gate + structured visual quality report
    visual_quality_report = validate_scene_visuals(rendered_scenes, topic_title=draft.title)
    contact_sheet_path = os.path.join(output_dir, f"{draft.id}_contact_sheet.png")
    create_contact_sheet(
        [va['composed_frame_path'] for va in visual_assets_report],
        contact_sheet_path,
        labels=[f"S{va['scene_number']}: {va.get('asset_mode', '')[:10]} ({int(round(va.get('selection_score', 0)))}pt)" for va in visual_assets_report],
        cols=4,
    )

    final_name = output_filename or f"{draft.id}_final_cut.mp4"
    final_video_path = os.path.join(output_dir, final_name)
    assembly_res = assemble_video_from_scenes(
        rendered_scenes,
        final_video_path,
        width=width,
        height=height,
        enable_motion=enable_motion,
    )

    thumb_path = os.path.join(output_dir, f"{draft.id}_thumbnail.png")
    generate_thumbnail(
        title=draft.title,
        output_path=thumb_path,
        format_type=format_type,
        channel_name=draft.channel.title if draft.channel else "TubePilot Studio",
    )

    script_est_sec = int(script_ver.estimated_duration_sec) if script_ver and script_ver.estimated_duration_sec else int(round(assembly_res['duration_sec']))
    dur_diff = abs(assembly_res['duration_sec'] - script_est_sec)
    aligned = dur_diff <= max(script_est_sec * 0.6, 15.0)

    has_wikimedia = any(v.get('asset_mode') == 'WIKIMEDIA_COMMONS' for v in visual_assets_report)
    all_wikimedia = bool(visual_assets_report) and all(v.get('asset_mode') == 'WIKIMEDIA_COMMONS' for v in visual_assets_report)
    if all_wikimedia and enable_motion:
        renderer_mode = 'WIKIMEDIA_KEN_BURNS_COMPOSITION'
    elif has_wikimedia:
        renderer_mode = 'MIXED_ARTWORK_MOTION_COMPOSITION' if enable_motion else 'MIXED_ARTWORK_SLIDESHOW'
    else:
        renderer_mode = 'PROCEDURAL_ILLUSTRATION_MOTION' if enable_motion else 'PROCEDURAL_ILLUSTRATION_SLIDESHOW'

    if not preview_only:
        for idx, va in enumerate(visual_assets_report, start=1):
            MediaAsset.objects.create(
                organization=draft.organization,
                draft=draft,
                asset_type='SCENE_SLIDE',
                title=f"Scene {idx}: {va.get('badge_title') or draft.title}"[:255],
                file_path=va['composed_frame_path'],
                resolution=f"{width}x{height}",
                mime_type='image/png',
                source_metadata=va,
            )

        draft.video_file_path = final_video_path
        draft.video_file_hash = assembly_res['sha256_hash']
        if script_ver:
            draft.approved_script_version = script_ver.version_number
        if draft.status != 'APPROVED':
            draft.status = 'PENDING_APPROVAL'
        draft.save()

    return {
        'draft_id': str(draft.id),
        'status': draft.status,
        'video_file_path': final_video_path,
        'video_file_hash': assembly_res['sha256_hash'],
        'duration_sec': assembly_res['duration_sec'],
        'thumbnail_path': thumb_path,
        'scenes_count': len(rendered_scenes),
        'renderer_mode': renderer_mode,
        'is_motion_video': bool(enable_motion),
        'category': detected_category,
        'contact_sheet_path': contact_sheet_path,
        'visual_quality_report': visual_quality_report,
        'visual_assets': visual_assets_report,
        'duration_alignment': {
            'script_estimated_sec': script_est_sec,
            'rendered_duration_sec': assembly_res['duration_sec'],
            'aligned': aligned,
        },
    }


def preview_draft_visuals(
    draft_id: str,
    output_dir: Optional[str] = None,
    force_offline_visuals: bool = False,
    progress_callback: Optional[Callable[[int, str], None]] = None,
) -> Dict[str, Any]:
    """
    Runs topic & scene visual intelligence, selects best ranked images across all scenes,
    generates a labeled contact sheet and visual quality report, and persists scene mappings
    WITHOUT encoding MP4 or modifying PENDING_APPROVAL safety status.
    """
    from apps.channels.models import VideoDraft
    from apps.media_engine.models import MediaAsset
    from apps.media_engine.visuals.scene_visualizer import generate_scene_card
    from apps.ai_engine.services.quality_gate import strip_production_directions

    draft = VideoDraft.objects.filter(id=draft_id).first()
    if not draft:
        raise ValueError(f"Draft {draft_id} not found.")

    script_ver = draft.script_versions.order_by('-version_number').first()
    scenes_data = list(script_ver.scene_breakdown) if script_ver and script_ver.scene_breakdown else [
        {
            'scene_number': 1,
            'visual_cue': f"Topic illustration for {draft.title}",
            'audio_narration': draft.script or draft.title,
            'duration_sec': 8.0,
        }
    ]
    format_type = script_ver.format if script_ver else 'LONG_FORM'
    width, height = (1080, 1920) if format_type.upper() == 'SHORTS' else (1280, 720)
    output_dir = output_dir or _get_draft_media_dir(str(draft.id), 'preview')
    os.makedirs(output_dir, exist_ok=True)

    detected_category = classify_content_category(draft.title, draft.script)
    used_urls: Set[str] = set()
    used_hashes: Set[str] = set()
    rendered_scenes: List[Dict[str, Any]] = []
    visual_assets_report: List[Dict[str, Any]] = []

    total_scenes = max(len(scenes_data), 1)
    if progress_callback:
        progress_callback(5, f"preparing_scenes_{total_scenes}")

    for idx, sc in enumerate(scenes_data):
        sc_num = int(sc.get('scene_number', idx + 1))
        if progress_callback:
            pct = min(85, max(8, int(10 + (idx / total_scenes) * 75)))
            progress_callback(pct, f"scene_{sc_num}_of_{total_scenes}")
        cue = sc.get('visual_generation_prompt') or sc.get('visual_cue') or draft.title
        raw_narration = sc.get('audio_narration') or sc.get('narration') or draft.title
        narration = strip_production_directions(raw_narration) or draft.title
        dur = float(sc.get('duration_sec') or sc.get('estimated_duration_sec') or 6.0)
        custom_q = sc.get('custom_visual_query')

        img_path = os.path.join(output_dir, f"preview_scene_{sc_num:02d}.png")
        vis_res = generate_scene_card(
            scene_number=sc_num,
            total_scenes=len(scenes_data),
            visual_cue=cue,
            audio_narration=narration,
            duration_sec=dur,
            output_path=img_path,
            format_type=format_type,
            topic_title=draft.title,
            used_urls=used_urls,
            used_hashes=used_hashes,
            force_offline=force_offline_visuals,
            custom_query=custom_q,
            category=detected_category,
        )
        meta = vis_res.get('asset_metadata', {})
        sc['selected_visual_asset'] = meta
        rendered_scenes.append({
            'scene_number': sc_num,
            'image_path': vis_res['file_path'],
            'artwork_path': vis_res['artwork_path'],
            'asset_metadata': meta,
        })
        visual_assets_report.append({
            'scene_number': sc_num,
            'badge_title': vis_res.get('badge_title', ''),
            'composed_frame_path': vis_res['file_path'],
            'artwork_path': vis_res['artwork_path'],
            **meta,
        })
        if progress_callback:
            pct_done = min(88, int(10 + ((idx + 1) / total_scenes) * 75))
            progress_callback(pct_done, f"completed_scene_{sc_num}_of_{total_scenes}")

    if script_ver and script_ver.scene_breakdown:
        script_ver.scene_breakdown = scenes_data
        script_ver.save(update_fields=['scene_breakdown', 'updated_at'])

    if progress_callback:
        progress_callback(92, 'composing_contact_sheet')
    report = validate_scene_visuals(rendered_scenes, topic_title=draft.title)
    contact_sheet_path = os.path.join(output_dir, f"{draft.id}_contact_sheet.png")
    create_contact_sheet(
        [va['composed_frame_path'] for va in visual_assets_report],
        contact_sheet_path,
        labels=[f"S{va['scene_number']}: {va.get('asset_mode', '')[:10]} ({int(round(va.get('selection_score', 0)))}pt)" for va in visual_assets_report],
        cols=4,
    )

    MediaAsset.objects.create(
        organization=draft.organization,
        draft=draft,
        asset_type='SCENE_SLIDE',
        title=f"Contact Sheet: {draft.title}"[:255],
        file_path=contact_sheet_path,
        resolution=f"{width}x{height}",
        mime_type='image/png',
        source_metadata={'is_contact_sheet': True, 'category': detected_category, 'average_score': report['average_score']},
    )

    return {
        'draft_id': str(draft.id),
        'status': draft.status,
        'category': detected_category,
        'contact_sheet_path': contact_sheet_path,
        'visual_quality_report': report,
        'visual_assets': visual_assets_report,
    }


def update_draft_scene_visual(
    draft_id: str,
    action: str,
    scene_number: Optional[int] = None,
    custom_query: Optional[str] = None,
    output_dir: Optional[str] = None,
    force_offline_visuals: bool = False,
) -> Dict[str, Any]:
    """
    Allows operator to regenerate a single scene image (picking the next-best candidate),
    replace it with a custom search query, or accept all current selections.
    """
    from apps.channels.models import VideoDraft
    from apps.media_engine.visuals.scene_visualizer import generate_scene_card
    from apps.ai_engine.services.quality_gate import strip_production_directions

    draft = VideoDraft.objects.filter(id=draft_id).first()
    if not draft:
        raise ValueError(f"Draft {draft_id} not found.")
    script_ver = draft.script_versions.order_by('-version_number').first()
    if not script_ver or not script_ver.scene_breakdown:
        return preview_draft_visuals(draft_id, output_dir=output_dir, force_offline_visuals=force_offline_visuals)

    scenes_data = list(script_ver.scene_breakdown)
    format_type = script_ver.format or 'LONG_FORM'
    output_dir = output_dir or _get_draft_media_dir(str(draft.id), 'preview')
    os.makedirs(output_dir, exist_ok=True)
    detected_category = classify_content_category(draft.title, draft.script)

    if action == 'accept_all':
        for sc in scenes_data:
            sc['visual_accepted'] = True
        script_ver.scene_breakdown = scenes_data
        script_ver.save(update_fields=['scene_breakdown', 'updated_at'])
        # Ensure contact sheet exists or refresh
        existing_imgs = [os.path.join(output_dir, f"preview_scene_{int(sc.get('scene_number', idx + 1)):02d}.png") for idx, sc in enumerate(scenes_data)]
        if not all(os.path.exists(p) for p in existing_imgs):
            return preview_draft_visuals(draft_id, output_dir=output_dir, force_offline_visuals=force_offline_visuals)
        contact_sheet_path = os.path.join(output_dir, f"{draft.id}_contact_sheet.png")
        report = validate_scene_visuals(
            [
                {
                    'scene_number': int(sc.get('scene_number', idx + 1)),
                    'image_path': os.path.join(output_dir, f"preview_scene_{int(sc.get('scene_number', idx + 1)):02d}.png"),
                    'asset_metadata': sc.get('selected_visual_asset') or {},
                }
                for idx, sc in enumerate(scenes_data)
            ],
            topic_title=draft.title,
        )
        return {
            'draft_id': str(draft.id),
            'status': draft.status,
            'accepted': True,
            'category': detected_category,
            'contact_sheet_path': contact_sheet_path,
            'visual_quality_report': report,
        }

    # For 'regenerate' or 'replace' on a single scene
    if not scene_number:
        raise ValueError("scene_number is required for regenerate/replace actions.")

    used_urls: Set[str] = set()
    used_hashes: Set[str] = set()
    target_idx: Optional[int] = None
    for idx, sc in enumerate(scenes_data):
        snum = int(sc.get('scene_number', idx + 1))
        cur_asset = sc.get('selected_visual_asset') or {}
        if snum == scene_number:
            target_idx = idx
            # Exclude current URL so regenerate picks the next best alternative candidate
            if action == 'regenerate' and cur_asset.get('source_url'):
                used_urls.add(cur_asset['source_url'])
                if cur_asset.get('download_url'):
                    used_urls.add(cur_asset['download_url'])
        else:
            if cur_asset.get('source_url'):
                used_urls.add(cur_asset['source_url'])
            if cur_asset.get('perceptual_hash'):
                used_hashes.add(cur_asset['perceptual_hash'])

    if target_idx is None:
        raise ValueError(f"Scene {scene_number} not found in draft {draft_id}.")

    target_sc = scenes_data[target_idx]
    cue = target_sc.get('visual_generation_prompt') or target_sc.get('visual_cue') or draft.title
    raw_narration = target_sc.get('audio_narration') or target_sc.get('narration') or draft.title
    narration = strip_production_directions(raw_narration) or draft.title
    dur = float(target_sc.get('duration_sec') or target_sc.get('estimated_duration_sec') or 6.0)
    if custom_query and custom_query.strip():
        target_sc['custom_visual_query'] = custom_query.strip()

    img_path = os.path.join(output_dir, f"preview_scene_{scene_number:02d}.png")
    vis_res = generate_scene_card(
        scene_number=scene_number,
        total_scenes=len(scenes_data),
        visual_cue=cue,
        audio_narration=narration,
        duration_sec=dur,
        output_path=img_path,
        format_type=format_type,
        topic_title=draft.title,
        used_urls=used_urls,
        used_hashes=used_hashes,
        force_offline=force_offline_visuals,
        custom_query=target_sc.get('custom_visual_query'),
        category=detected_category,
    )
    target_sc['selected_visual_asset'] = vis_res.get('asset_metadata', {})
    target_sc['visual_accepted'] = False
    scenes_data[target_idx] = target_sc
    script_ver.scene_breakdown = scenes_data
    script_ver.save(update_fields=['scene_breakdown', 'updated_at'])

    # Rebuild contact sheet & report if all scene preview images exist
    composed_paths = []
    labels = []
    rendered_for_report = []
    visual_assets_report = []
    for idx, sc in enumerate(scenes_data):
        sn = int(sc.get('scene_number', idx + 1))
        sp = os.path.join(output_dir, f"preview_scene_{sn:02d}.png")
        if not os.path.exists(sp):
            return preview_draft_visuals(draft_id, output_dir=output_dir, force_offline_visuals=force_offline_visuals)
        meta = sc.get('selected_visual_asset') or {}
        composed_paths.append(sp)
        labels.append(f"S{sn}: {meta.get('asset_mode', '')[:10]} ({int(round(meta.get('selection_score', 0)))}pt)")
        rendered_for_report.append({'scene_number': sn, 'image_path': sp, 'asset_metadata': meta})
        visual_assets_report.append({'scene_number': sn, 'composed_frame_path': sp, **meta})

    report = validate_scene_visuals(rendered_for_report, topic_title=draft.title)
    contact_sheet_path = os.path.join(output_dir, f"{draft.id}_contact_sheet.png")
    create_contact_sheet(composed_paths, contact_sheet_path, labels=labels, cols=4)

    return {
        'draft_id': str(draft.id),
        'status': draft.status,
        'updated_scene_number': scene_number,
        'category': detected_category,
        'contact_sheet_path': contact_sheet_path,
        'visual_quality_report': report,
        'visual_assets': visual_assets_report,
    }
