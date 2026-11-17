import abc
from typing import Dict, Any, Optional

class BaseAudioEngine(abc.ABC):
    """
    Abstract interface for zero-cost, local/neural speech generation engines.
    """
    def __init__(self, default_voice: Optional[str] = None):
        self.default_voice = default_voice

    @abc.abstractmethod
    def synthesize(self, text: str, output_path: str, voice: Optional[str] = None) -> Dict[str, Any]:
        """
        Synthesizes text into an audio file (MP3 or WAV).
        Returns metadata: duration_sec, file_size_bytes, voice, language, format.
        """
        pass

    @abc.abstractmethod
    def get_supported_voices(self) -> Dict[str, list]:
        """Returns map of language codes to available voice identifiers."""
        pass

