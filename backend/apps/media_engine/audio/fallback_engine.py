import os
import math
import wave
import struct
import logging
from typing import Dict, Any, Optional
from .base import BaseAudioEngine

logger = logging.getLogger('tubepilot.media.fallback_tts')

class OfflineFallbackAudioEngine(BaseAudioEngine):
    """
    100% offline, pure Python deterministic audio synthesizer.
    Produces valid PCM WAV audio files without external network, binaries, or API keys.
    Ideal for isolated unit testing and offline development.
    """
    def __init__(self, default_voice: Optional[str] = 'offline-synthetic-wav'):
        super().__init__(default_voice=default_voice)

    def get_supported_voices(self) -> Dict[str, list]:
        return {
            'en': [{'id': 'offline-synthetic-en', 'name': 'Offline Speech Tone (English)', 'gender': 'Neutral'}],
            'hi': [{'id': 'offline-synthetic-hi', 'name': 'Offline Speech Tone (Hindi)', 'gender': 'Neutral'}],
        }

    def synthesize(self, text: str, output_path: str, voice: Optional[str] = None) -> Dict[str, Any]:
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        # Ensure path ends with .wav for PCM
        if not output_path.lower().endswith('.wav'):
            output_path = os.path.splitext(output_path)[0] + '.wav'

        # Estimate duration: average speech is ~2.5 words per second (150 wpm)
        words = text.split()
        duration_sec = max(round(len(words) / 2.5, 2), 1.5)

        # Generate smooth multi-harmonic voice-like audio tone (220Hz / 440Hz)
        sample_rate = 22050
        num_samples = int(sample_rate * duration_sec)
        
        with wave.open(output_path, 'w') as wav_file:
            wav_file.setnchannels(1) # Mono
            wav_file.setsampwidth(2) # 16-bit
            wav_file.setframerate(sample_rate)

            # Generate cadence pulses to mimic human speech pauses between phrases
            data = bytearray()
            for i in range(num_samples):
                t = i / sample_rate
                # Envelope modulation: speech pulses every 0.25s
                envelope = 0.5 * (1.0 + math.sin(2 * math.pi * 4.0 * t))
                # Base voice frequency ~ 220Hz + harmonic ~ 440Hz
                sample_val = int(envelope * 8000.0 * (0.7 * math.sin(2 * math.pi * 220 * t) + 0.3 * math.sin(2 * math.pi * 440 * t)))
                # Clamp to 16-bit signed integer
                sample_val = max(-32767, min(32767, sample_val))
                data.extend(struct.pack('<h', sample_val))

            wav_file.writeframes(data)

        file_size = os.path.getsize(output_path)
        return {
            'success': True,
            'engine': 'Offline Deterministic WAV (Simulated)',
            'voice': voice or self.default_voice,
            'duration_sec': duration_sec,
            'file_size_bytes': file_size,
            'file_path': output_path,
            'format': 'wav',
            'is_simulated': True,
        }

