#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TTS service base classes and factory
"""

import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

logger = logging.getLogger(__name__)


class TTSService(ABC):
    """Abstract base class for TTS services"""

    @abstractmethod
    def synthesize(
        self,
        text: str,
        voice: str,
        output_path: str,
        rate: str = "+0%",
        pitch: str = "+0Hz",
        volume: str = "+0%",
    ) -> Dict[str, Any]:
        """
        Synthesize text to audio

        Args:
            text: Text to synthesize
            voice: Voice identifier
            output_path: Path to save audio file
            rate: Speed adjustment (e.g., "+0%", "+10%")
            pitch: Pitch adjustment (e.g., "+0Hz", "+5Hz")
            volume: Volume adjustment (e.g., "+0%", "+5%")

        Returns:
            Dict with synthesis metadata (status, duration, path, etc.)
        """
        pass

    @abstractmethod
    def list_voices(self, language_filter: str = "vi") -> List[Dict[str, Any]]:
        """
        List available voices, optionally filtered by language

        Args:
            language_filter: Language code to filter (e.g., "vi", "en")

        Returns:
            List of voice dicts with keys like name, locale, gender, etc.
        """
        pass

    @abstractmethod
    def synthesize_batch(
        self,
        texts: List[str],
        voice: str,
        output_dir: str,
        concurrency: int = 1,
        rate: str = "+0%",
        pitch: str = "+0Hz",
        volume: str = "+0%",
    ) -> List[str]:
        """
        Synthesize multiple texts concurrently

        Args:
            texts: List of texts to synthesize
            voice: Voice identifier
            output_dir: Directory to save audio files
            concurrency: Max concurrent requests
            rate: Speed adjustment
            pitch: Pitch adjustment
            volume: Volume adjustment

        Returns:
            List of output file paths (same order as texts)
        """
        pass


def create_tts_service(
    provider: str,
    config: Union[Any, Dict[str, Any]],
) -> TTSService:
    """
    Factory function to create a TTS service instance

    Args:
        provider: Provider name ("Edge TTS", "VBee", "Zalo")
        config: Config object (has .dubbing attribute) or DubbingConfig/dict

    Returns:
        Appropriate TTSService instance

    Raises:
        ValueError: If provider is not supported
    """
    from src.config import DubbingConfig

    if hasattr(config, "dubbing"):
        dubbing_config = config.dubbing
    elif isinstance(config, DubbingConfig):
        dubbing_config = config
    elif isinstance(config, dict):
        dubbing_config = DubbingConfig(**config)
    else:
        raise ValueError(f"Unsupported config type: {type(config)}")

    provider_lower = provider.lower().strip()

    if provider_lower == "edge tts" or provider_lower == "edge":
        from .edge_tts_service import EdgeTTSService
        return EdgeTTSService(dubbing_config)
    elif provider_lower == "vbee":
        from .vbee_service import VBeeTTSService
        return VBeeTTSService(dubbing_config)
    elif provider_lower == "zalo":
        from .zalo_service import ZaloTTSService
        return ZaloTTSService(dubbing_config)
    else:
        raise ValueError(
            f"Unsupported TTS provider: {provider}. "
            f"Supported providers: Edge TTS, VBee, Zalo"
        )
