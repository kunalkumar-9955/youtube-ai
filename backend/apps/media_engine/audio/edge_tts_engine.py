import os
import asyncio
import logging
import subprocess
from typing import Dict, Any, Optional
import edge_tts
from .base import BaseAudioEngine

logger = logging.getLogger('tubepilot.media.edge_tts')

VOICE_MAP = {
    'en': [
        {'id': 'en-US-ChristopherNeural', 'name': 'Christopher (Male / High Authority)', 'gender': 'Male'},
        {'id': 'en-US-JennyNeural', 'name': 'Jenny (Female / Engaging)', 'gender': 'Female'},
        {'id': 'en-US-GuyNeural', 'name': 'Guy (Male / Conversational)', 'gender': 'Male'},
    ],
    'hi': [
        {'id': 'hi-IN-MadhurNeural', 'name': 'Madhur (Male / Clear Hindi)', 'gender': 'Male'},
        {'id': 'hi-IN-SwaraNeural', 'name': 'Swara (Female / Natural Hindi)', 'gender': 'Female'},
    ]
}

def get_audio_duration_sec(file_path: str) -> float:
    """Uses imageio_ffmpeg to probe exact audio duration in seconds."""
    try:
        import imageio_ffmpeg
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        res = subprocess.run(
            [ffmpeg_exe, '-i', file_path],
            capture_output=True,
            text=True,
            errors='ignore'
        )
        # Parse Duration: 00:00:03.45 from stderr
        for line in res.stderr.splitlines():
            if 'Duration:' in line:
                part = line.split('Duration:')[1].split(',')[0].strip()
                h, m, s = part.split(':')
                return float(h) * 3600 + float(m) * 60 + float(s)
    except Exception as e:
        logger.warning("Could not probe audio duration with FFmpeg: %s", e)
    # Estimate based on file size if probe fails (~16KB/sec for 128kbps MP3)
    size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
    return max(round(size / 16000.0, 2), 1.0)


class EdgeTTSEngine(BaseAudioEngine):
    """
    Zero-cost high-fidelity neural speech generation engine supporting Hindi and English.
    Requires no API keys, accounts, or paid subscriptions.
    """
    def __init__(self, default_voice: Optional[str] = 'en-US-ChristopherNeural'):
        super().__init__(default_voice=default_voice)

    def get_supported_voices(self) -> Dict[str, list]:
        return VOICE_MAP

    def synthesize(self, text: str, output_path: str, voice: Optional[str] = None) -> Dict[str, Any]:
        chosen_voice = voice or self.default_voice or 'en-US-ChristopherNeural'
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

        async def _run_synthesis():
            communicate = edge_tts.Communicate(text, chosen_voice)
            await communicate.save(output_path)

        try:
            # Handle event loop in sync or async contexts
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # If inside an existing event loop, create a new loop in thread
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor() as pool:
                        pool.submit(asyncio.run, _run_synthesis()).result(timeout=30)
                else:
                    loop.run_until_complete(_run_synthesis())
            except RuntimeError:
                asyncio.run(_run_synthesis())

            file_size = os.path.getsize(output_path) if os.path.exists(output_path) else 0
            duration = get_audio_duration_sec(output_path)

            return {
                'success': True,
                'engine': 'EdgeTTS Neural (Zero-Cost)',
                'voice': chosen_voice,
                'duration_sec': duration,
                'file_size_bytes': file_size,
                'file_path': output_path,
                'format': 'mp3',
                'is_simulated': False,
            }
        except Exception as e:
            logger.error("EdgeTTS synthesis error: %s", e)
            raise RuntimeError(f"EdgeTTS failed: {e}") from e

