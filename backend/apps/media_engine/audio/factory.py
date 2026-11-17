import os
import logging
from typing import Optional
from .base import BaseAudioEngine
from .edge_tts_engine import EdgeTTSEngine
from .fallback_engine import OfflineFallbackAudioEngine

logger = logging.getLogger('tubepilot.media.audio_factory')

def get_audio_engine(language: str = 'en', force_offline: bool = False) -> BaseAudioEngine:
    """
    Factory returning configured speech engine.
    Prefers EdgeTTSEngine (free neural English/Hindi voices).
    Gracefully falls back to OfflineFallbackAudioEngine when offline or in test mode.
    """
    if force_offline:
        return OfflineFallbackAudioEngine()

    try:
        import edge_tts
        default_voice = 'hi-IN-MadhurNeural' if language == 'hi' else 'en-US-ChristopherNeural'
        return EdgeTTSEngine(default_voice=default_voice)
    except Exception as e:
        logger.warning("EdgeTTS unavailable (%s), falling back to OfflineFallbackAudioEngine", e)
        return OfflineFallbackAudioEngine()

