import os
import subprocess
import json
import hashlib
import imageio_ffmpeg

ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

videos = [
    ("English Long-form (16:9)", r"media\sample_validation\english_longform_sample\english_longform_sample.mp4"),
    ("Hindi Long-form (16:9)", r"media\sample_validation\hindi_longform_sample\hindi_longform_sample.mp4"),
    ("English Shorts (9:16)", r"media\sample_validation\english_shorts_sample\english_shorts_sample.mp4"),
    ("Hindi Shorts (9:16)", r"media\sample_validation\hindi_shorts_sample\hindi_shorts_sample.mp4"),
]

results = []
for label, rel_path in videos:
    v_path = os.path.abspath(rel_path)
    if not os.path.exists(v_path):
        results.append({"label": label, "path": rel_path, "exists": False})
        continue

    file_size = os.path.getsize(v_path)
    with open(v_path, "rb") as f:
        file_sha = hashlib.sha256(f.read()).hexdigest()

    res = subprocess.run([ffmpeg_exe, "-i", v_path], capture_output=True, text=True, errors="ignore")
    stderr = res.stderr

    duration = "unknown"
    video_stream = "unknown"
    audio_stream = "unknown"
    for line in stderr.splitlines():
        line_s = line.strip()
        if "Duration:" in line_s and duration == "unknown":
            duration = line_s.split("Duration:")[1].split(",")[0].strip()
        if "Stream #" in line_s and "Video:" in line_s and video_stream == "unknown":
            video_stream = line_s
        if "Stream #" in line_s and "Audio:" in line_s and audio_stream == "unknown":
            audio_stream = line_s

    results.append({
        "label": label,
        "path": rel_path,
        "exists": True,
        "size_bytes": file_size,
        "sha256": file_sha,
        "duration": duration,
        "video_stream": video_stream,
        "audio_stream": audio_stream,
    })

print(json.dumps(results, indent=2))
