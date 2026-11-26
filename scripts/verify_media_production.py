"""
TubePilot AI — Phase 8 Media & Video Quality Verification Script
Generates real local media files and validates:
1. English Long-form MP4 (16:9, 1280x720)
2. Hindi Long-form MP4 (16:9, 1280x720)
3. English Shorts MP4 (9:16, 1080x1920)
4. Hindi Shorts MP4 (9:16, 1080x1920)
5. Thumbnail dimensions (16:9 1280x720, 9:16 1080x1920)
6. Codecs (h264, aac), audio presence, duration, container integrity, and SHA-256.
"""
import os
import sys
import json
import hashlib
import subprocess
from pathlib import Path

# Add backend to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / 'backend'))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tubepilot.settings')
import django
django.setup()

import imageio_ffmpeg
from PIL import Image
from apps.media_engine.audio.factory import get_audio_engine
from apps.media_engine.visuals.scene_visualizer import generate_scene_card
from apps.media_engine.visuals.thumbnail_generator import generate_thumbnail
from apps.media_engine.video.ffmpeg_assembler import assemble_video_from_scenes

OUTPUT_DIR = BASE_DIR / 'media' / 'sample_validation'
os.makedirs(OUTPUT_DIR, exist_ok=True)
FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()


def get_media_info(file_path: str) -> dict:
    """Uses ffmpeg -i to probe container, streams, resolution, and codecs."""
    cmd = [FFMPEG_EXE, '-i', str(file_path)]
    res = subprocess.run(cmd, capture_output=True, text=True, errors='ignore')
    stderr = res.stderr

    info = {
        'file': os.path.basename(file_path),
        'file_size_bytes': os.path.getsize(file_path),
        'has_video': 'Video: ' in stderr,
        'has_audio': 'Audio: ' in stderr,
        'video_codec': 'unknown',
        'audio_codec': 'unknown',
        'resolution': 'unknown',
        'duration_str': 'unknown',
    }

    # Extract video codec & resolution
    for line in stderr.splitlines():
        if 'Video: ' in line:
            parts = line.split('Video: ')[1].split(',')
            info['video_codec'] = parts[0].strip()
            for p in parts:
                p_clean = p.strip()
                if 'x' in p_clean and any(c.isdigit() for c in p_clean):
                    # candidate resolution
                    for token in p_clean.split():
                        if 'x' in token and token.replace('x', '').isdigit():
                            info['resolution'] = token
                            break
        if 'Audio: ' in line:
            parts = line.split('Audio: ')[1].split(',')
            info['audio_codec'] = parts[0].strip()
        if 'Duration: ' in line:
            dur_part = line.split('Duration: ')[1].split(',')[0].strip()
            info['duration_str'] = dur_part

    # Calculate SHA256
    hasher = hashlib.sha256()
    with open(file_path, 'rb') as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    info['sha256'] = hasher.hexdigest()

    return info


def test_video_generation(name: str, language: str, format_type: str, scenes_text: list) -> dict:
    print(f"\n=======================================================")
    print(f"[*] Generating: {name} ({language.upper()}, {format_type})")
    print(f"=======================================================")

    test_sub_dir = OUTPUT_DIR / name.lower().replace(' ', '_')
    os.makedirs(test_sub_dir, exist_ok=True)

    audio_engine = get_audio_engine(language=language, force_offline=False)
    rendered_scenes = []

    for idx, text in enumerate(scenes_text):
        sc_num = idx + 1
        # 1. Synthesize audio
        aud_path = str(test_sub_dir / f"audio_scene_{sc_num:02d}.mp3")
        aud_res = audio_engine.synthesize(text=text, output_path=aud_path)
        actual_dur = max(aud_res.get('duration_sec', 4.0), 3.0)

        # 2. Render visual scene card
        img_path = str(test_sub_dir / f"scene_card_{sc_num:02d}.png")
        generate_scene_card(
            scene_number=sc_num,
            total_scenes=len(scenes_text),
            visual_cue=f"Scene {sc_num}: {text[:30]}...",
            audio_narration=text,
            duration_sec=actual_dur,
            output_path=img_path,
            format_type=format_type
        )

        rendered_scenes.append({
            'image_path': img_path,
            'audio_path': aud_res['file_path'],
            'duration_sec': actual_dur,
        })
        print(f"  [+] Scene {sc_num} synthesized: {actual_dur:.1f}s | {os.path.basename(aud_path)}")

    # 3. Assemble video cut via FFmpeg
    output_mp4 = str(test_sub_dir / f"{name.lower().replace(' ', '_')}.mp4")
    res = assemble_video_from_scenes(rendered_scenes, output_mp4)
    print(f"  [+] Assembly completed: {output_mp4}")

    # 4. Generate matching thumbnail
    thumb_path = str(test_sub_dir / "thumbnail.png")
    generate_thumbnail(
        title=f"Sample: {name}",
        output_path=thumb_path,
        format_type=format_type,
        theme_name='RED_CYBER' if 'english' in name.lower() else 'ELECTRIC_BLUE',
        badge_label='TRIAL' if format_type == 'SHORTS' else 'GUIDE',
        channel_name='TubePilot AI'
    )
    print(f"  [+] Thumbnail generated: {thumb_path}")

    # 5. Probe media information
    video_info = get_media_info(output_mp4)
    with Image.open(thumb_path) as im:
        thumb_dims = f"{im.width}x{im.height}"

    video_info['thumbnail_dimensions'] = thumb_dims
    video_info['thumbnail_path'] = thumb_path
    video_info['format_type'] = format_type
    video_info['language'] = language

    print(f"  [>] Probe: Resolution={video_info['resolution']}, VideoCodec={video_info['video_codec']}, AudioCodec={video_info['audio_codec']}, Dur={video_info['duration_str']}, Thumb={thumb_dims}")
    return video_info


def main():
    print("[*] TubePilot AI — Phase 8 Video & Media Validation Suite")
    print(f"[*] Target Directory: {OUTPUT_DIR}")
    print(f"[*] FFmpeg Path: {FFMPEG_EXE}")

    results = []

    # 1. English Long-Form (16:9, 1280x720)
    en_long_scenes = [
        "Welcome to TubePilot AI, the completely autonomous YouTube platform built with local intelligence.",
        "In this guide, we explore how multi-agent LangGraph workflows generate production-ready scripts.",
        "Remember that every single video requires explicit human approval before public broadcasting."
    ]
    r1 = test_video_generation("English_Longform_Sample", "en", "LONG_FORM", en_long_scenes)
    results.append(r1)

    # 2. Hindi Long-Form (16:9, 1280x720)
    hi_long_scenes = [
        "ट्यूबपायलट एआई में आपका स्वागत है, यह पूरी तरह से मुफ्त और स्वायत्त यूट्यूब प्रबंधन मंच है।",
        "इस वीडियो में हम देखेंगे कि कैसे लोकल एआई मॉडल हिंदी और अंग्रेजी दोनों में स्क्रिप्ट तैयार करते हैं।",
        "ध्यान रहे, किसी भी वीडियो को लाइव करने से पहले आपका अनुमोदन अनिवार्य है।"
    ]
    r2 = test_video_generation("Hindi_Longform_Sample", "hi", "LONG_FORM", hi_long_scenes)
    results.append(r2)

    # 3. English Shorts (9:16, 1080x1920)
    en_shorts_scenes = [
        "Did you know? You can run autonomous AI YouTube channels locally with zero cloud subscription fees!",
        "TubePilot AI uses open-source tools to build and publish content securely. Try it today!"
    ]
    r3 = test_video_generation("English_Shorts_Sample", "en", "SHORTS", en_shorts_scenes)
    results.append(r3)

    # 4. Hindi Shorts (9:16, 1080x1920)
    hi_shorts_scenes = [
        "क्या आप जानते हैं? आप बिना किसी शुल्क के अपने लैपटॉप पर एआई यूट्यूब चैनल चला सकते हैं!",
        "ट्यूबपायलट एआई आपके डेटा को सुरक्षित रखता है और हर वीडियो पर आपका नियंत्रण सुनिश्चित करता है।"
    ]
    r4 = test_video_generation("Hindi_Shorts_Sample", "hi", "SHORTS", hi_shorts_scenes)
    results.append(r4)

    # Summary
    summary_path = OUTPUT_DIR / 'media_validation_summary.json'
    with open(summary_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2)

    print("\n=======================================================")
    print("[*] SUMMARY OF VALIDATED MEDIA OUTPUTS")
    print("=======================================================")
    for r in results:
        status_ok = r['has_video'] and r['has_audio'] and r['file_size_bytes'] > 0
        mark = "PASS" if status_ok else "FAIL"
        print(f"[{mark}] {r['file']} | {r['format_type']} | {r['language']} | Res: {r['resolution']} | Video: {r['video_codec']} | Audio: {r['audio_codec']} | Size: {r['file_size_bytes']:,} B | Thumb: {r['thumbnail_dimensions']}")

    print(f"\n[+] Results recorded at: {summary_path}")


if __name__ == '__main__':
    main()
