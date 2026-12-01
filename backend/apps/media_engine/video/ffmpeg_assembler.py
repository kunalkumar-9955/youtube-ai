import os
import hashlib
import logging
import subprocess
from typing import List, Dict, Any, Optional
import imageio_ffmpeg

logger = logging.getLogger('tubepilot.media.assembler')

def calculate_file_sha256(file_path: str) -> str:
    """Calculates cryptographic SHA-256 hash of a local binary file in 64KB blocks."""
    hasher = hashlib.sha256()
    with open(file_path, 'rb') as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()

def assemble_single_scene_clip(
    image_path: str,
    audio_path: str,
    output_clip_path: str,
    duration_sec: float
) -> str:
    """
    Renders an individual scene video clip combining a static visual card with voiceover narration.
    """
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    os.makedirs(os.path.dirname(os.path.abspath(output_clip_path)), exist_ok=True)

    cmd = [
        ffmpeg_exe,
        '-y',                      # Overwrite output if exists
        '-loop', '1',              # Loop the static image
        '-i', image_path,          # Input image
        '-i', audio_path,          # Input audio
        '-c:v', 'libx264',
        '-tune', 'stillimage',
        '-c:a', 'aac',
        '-b:a', '192k',
        '-pix_fmt', 'yuv420p',
        '-t', str(max(duration_sec, 1.0)),
        '-shortest',
        output_clip_path
    ]

    res = subprocess.run(cmd, capture_output=True, text=True, errors='ignore')
    if res.returncode != 0:
        logger.error("FFmpeg clip assembly failed: %s", res.stderr)
        raise RuntimeError(f"FFmpeg clip rendering failed: {res.stderr[-300:]}")
    return output_clip_path

def assemble_video_from_scenes(
    scenes: List[Dict[str, Any]],
    output_video_path: str,
    temp_dir: Optional[str] = None
) -> Dict[str, Any]:
    """
    Assembles a full multi-scene video from visual images and audio narration files.
    Calculates exact duration, resolution, size, and cryptographic SHA-256 binary hash.
    """
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    os.makedirs(os.path.dirname(os.path.abspath(output_video_path)), exist_ok=True)
    temp_dir = temp_dir or os.path.join(os.path.dirname(output_video_path), 'temp_clips')
    os.makedirs(temp_dir, exist_ok=True)

    clip_paths = []
    total_duration = 0.0

    # 1. Render individual scene clips
    for idx, sc in enumerate(scenes):
        img_p = sc['image_path']
        aud_p = sc['audio_path']
        dur = sc.get('duration_sec', 5.0)
        total_duration += dur
        
        clip_path = os.path.join(temp_dir, f"clip_{idx:03d}.mp4")
        assemble_single_scene_clip(img_p, aud_p, clip_path, dur)
        clip_paths.append(clip_path)

    # 2. Concat all scene clips using FFmpeg concat demuxer
    concat_list_file = os.path.join(temp_dir, 'concat_list.txt')
    with open(concat_list_file, 'w', encoding='utf-8') as f:
        for cp in clip_paths:
            # Escape path for FFmpeg concat format
            norm_path = cp.replace('\\', '/')
            f.write(f"file '{norm_path}'\n")

    concat_cmd = [
        ffmpeg_exe,
        '-y',
        '-f', 'concat',
        '-safe', '0',
        '-i', concat_list_file,
        '-c', 'copy',              # Stream copy without re-encoding
        output_video_path
    ]

    res = subprocess.run(concat_cmd, capture_output=True, text=True, errors='ignore')
    if res.returncode != 0:
        # Fallback to re-encoding concat if stream copy fails
        concat_cmd_reencode = [
            ffmpeg_exe,
            '-y',
            '-f', 'concat',
            '-safe', '0',
            '-i', concat_list_file,
            '-c:v', 'libx264',
            '-c:a', 'aac',
            output_video_path
        ]
        res = subprocess.run(concat_cmd_reencode, capture_output=True, text=True, errors='ignore')
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg concat failed: {res.stderr[-300:]}")

    # 3. Cryptographic integrity hash & metrics
    file_size = os.path.getsize(output_video_path)
    video_sha256 = calculate_file_sha256(output_video_path)

    # Clean up intermediate clips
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
    force_offline_audio: bool = False
) -> Dict[str, Any]:
    """
    End-to-end synthesizer taking a VideoDraft and its ScriptVersion:
    1. Generates voiceover narration for each scene (English or Hindi).
    2. Generates storyboard visual card for each scene.
    3. Assembles multi-scene video via FFmpeg.
    4. Generates matching high-CTR thumbnail.
    5. Updates VideoDraft with video_file_path and video_file_hash.
    """
    from apps.channels.models import VideoDraft
    from apps.research.models import ScriptVersion
    from apps.media_engine.audio.factory import get_audio_engine
    from apps.media_engine.visuals.scene_visualizer import generate_scene_card
    from apps.media_engine.visuals.thumbnail_generator import generate_thumbnail
    from apps.ai_engine.services.quality_gate import strip_production_directions

    draft = VideoDraft.objects.filter(id=draft_id).first()
    if not draft:
        raise ValueError(f"Draft {draft_id} not found.")

    # Block rendering of failed or rejected scripts
    if draft.status in ('QUALITY_FAILED', 'NEEDS_REVISION', 'REJECTED', 'GENERATING'):
        raise ValueError(f"Video rendering blocked: Draft status is '{draft.status}'. Script must pass quality review first.")

    script_ver = draft.script_versions.order_by('-version_number').first()
    if script_ver and script_ver.quality_status in ('QUALITY_FAILED', 'NEEDS_REVISION'):
        raise ValueError(f"Video rendering blocked: ScriptVersion quality status is '{script_ver.quality_status}'.")

    output_dir = output_dir or os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'media', 'videos', str(draft.id)))
    os.makedirs(output_dir, exist_ok=True)

    scenes_data = script_ver.scene_breakdown if script_ver and script_ver.scene_breakdown else [
        {
            'scene_number': 1,
            'visual_cue': f"Title slate: {draft.title}",
            'audio_narration': draft.script or draft.title,
            'duration_sec': 8.0,
        }
    ]

    lang = script_ver.language if script_ver else 'en'
    format_type = script_ver.format if script_ver else 'LONG_FORM'
    audio_engine = get_audio_engine(language=lang, force_offline=force_offline_audio)

    rendered_scenes = []
    for idx, sc in enumerate(scenes_data):
        sc_num = sc.get('scene_number', idx + 1)
        cue = sc.get('visual_cue', f'Scene {sc_num}')
        raw_narration = sc.get('audio_narration') or sc.get('narration') or draft.title
        narration = strip_production_directions(raw_narration) or draft.title
        dur = float(sc.get('duration_sec') or sc.get('estimated_duration_sec') or 6.0)

        # 1. Synthesize Audio
        audio_path = os.path.join(output_dir, f"audio_scene_{sc_num:02d}.mp3")
        audio_res = audio_engine.synthesize(text=narration, output_path=audio_path)
        actual_duration = audio_res.get('duration_sec', dur)

        # 2. Render Visual Slide Card (honest static storyboard cards)
        img_path = os.path.join(output_dir, f"visual_scene_{sc_num:02d}.png")
        generate_scene_card(
            scene_number=sc_num,
            total_scenes=len(scenes_data),
            visual_cue=cue,
            audio_narration=narration,
            duration_sec=actual_duration,
            output_path=img_path,
            format_type=format_type
        )

        rendered_scenes.append({
            'image_path': img_path,
            'audio_path': audio_res['file_path'],
            'duration_sec': actual_duration,
        })

    # 3. Assemble Final Video Cut via FFmpeg
    final_video_path = os.path.join(output_dir, f"{draft.id}_final_cut.mp4")
    assembly_res = assemble_video_from_scenes(rendered_scenes, final_video_path)

    # 4. Generate Thumbnail
    thumb_path = os.path.join(output_dir, f"{draft.id}_thumbnail.png")
    generate_thumbnail(
        title=draft.title,
        output_path=thumb_path,
        format_type=format_type,
        channel_name=draft.channel.title if draft.channel else "TubePilot Studio"
    )

    script_est_sec = int(script_ver.estimated_duration_sec) if script_ver and script_ver.estimated_duration_sec else int(round(assembly_res['duration_sec']))
    dur_diff = abs(assembly_res['duration_sec'] - script_est_sec)
    aligned = dur_diff <= max(script_est_sec * 0.6, 15.0)

    # 5. Bind Video File & Hash to Draft Model (Preserve strict Human-in-the-Loop PENDING_APPROVAL)
    draft.video_file_path = final_video_path
    draft.video_file_hash = assembly_res['sha256_hash']
    if script_ver:
        draft.approved_script_version = script_ver.version_number
    if draft.status != 'APPROVED':
        draft.status = 'PENDING_APPROVAL' # Strict Human-in-the-Loop policy
    draft.save()

    return {
        'draft_id': str(draft.id),
        'status': draft.status,
        'video_file_path': final_video_path,
        'video_file_hash': assembly_res['sha256_hash'],
        'duration_sec': assembly_res['duration_sec'],
        'thumbnail_path': thumb_path,
        'scenes_count': len(rendered_scenes),
        'renderer_mode': 'STATIC_STORYBOARD_SLIDESHOW',
        'is_motion_video': False,
        'duration_alignment': {
            'script_estimated_sec': script_est_sec,
            'rendered_duration_sec': assembly_res['duration_sec'],
            'aligned': aligned,
        },
    }

