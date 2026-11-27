import os
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, os.path.abspath("backend"))

from apps.media_engine.audio.edge_tts_engine import EdgeTTSEngine
from apps.media_engine.audio.fallback_engine import OfflineFallbackAudioEngine

out_dir = os.path.abspath("media/audit_test_audio")
os.makedirs(out_dir, exist_ok=True)

# 1. EdgeTTS English
en_out = os.path.join(out_dir, "test_edgetts_en.mp3")
edge = EdgeTTSEngine(default_voice="en-US-ChristopherNeural")
try:
    res_en = edge.synthesize("Welcome to TubePilot AI production audit verification.", en_out)
    print("EdgeTTS English:", res_en['success'], "Duration:", res_en['duration_sec'], "Size:", res_en['file_size_bytes'])
except Exception as e:
    print("EdgeTTS English FAILED (network error?):", e)

# 2. EdgeTTS Hindi
hi_out = os.path.join(out_dir, "test_edgetts_hi.mp3")
edge_hi = EdgeTTSEngine(default_voice="hi-IN-MadhurNeural")
try:
    res_hi = edge_hi.synthesize("TubePilot AI mein aapka swagat hai.", hi_out)
    print("EdgeTTS Hindi:", res_hi['success'], "Duration:", res_hi['duration_sec'], "Size:", res_hi['file_size_bytes'])
except Exception as e:
    print("EdgeTTS Hindi FAILED (network error?):", e)

# 3. Offline Fallback Synthesizer
fb = OfflineFallbackAudioEngine()
fb_out = os.path.join(out_dir, "test_fallback_audio.wav")
res_fb = fb.synthesize("Pure offline audio tone test.", fb_out)
print("Offline Fallback Audio:", os.path.exists(res_fb['file_path']), "Duration:", res_fb['duration_sec'], "Size:", res_fb['file_size_bytes'])
