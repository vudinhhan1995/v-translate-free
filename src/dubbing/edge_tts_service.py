#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Edge TTS service implementation using edge-tts package
"""

import asyncio
import concurrent.futures
import hashlib
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import edge_tts

from src.config import DubbingConfig
from src.dubbing.tts_service import TTSService

logger = logging.getLogger(__name__)


class EdgeTTSService(TTSService):
    """Edge TTS service using Microsoft Edge's online TTS"""

    def __init__(self, config: DubbingConfig):
        self.config = config
        self.voice_cache: Optional[List[Dict[str, Any]]] = None
        self.voice_cache_time: float = 0.0
        self.voice_cache_ttl: float = 3600.0  # 1 hour

    def _run_async(self, coro):
        """Run async coroutine from sync context, handling existing event loops"""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(asyncio.run, coro)
                return future.result()
        else:
            return asyncio.run(coro)

    def _get_cache_dir(self) -> Path:
        """Get cache directory for TTS audio"""
        if self.config.dubbing_use_cache:
            cache_dir = Path(self.config.dubbing_output_folder) / ".tts_cache"
            cache_dir.mkdir(parents=True, exist_ok=True)
            return cache_dir
        return None

    def _get_cache_key(self, text: str, voice: str, rate: str, pitch: str, volume: str) -> str:
        """Generate cache key for text/voice/params combination"""
        key_string = f"{text}|{voice}|{rate}|{pitch}|{volume}"
        return hashlib.md5(key_string.encode("utf-8")).hexdigest()

    def _get_cache_path(self, cache_key: str, output_format: str) -> Path:
        """Get cache file path"""
        cache_dir = self._get_cache_dir()
        if cache_dir is None:
            return None
        return cache_dir / f"{cache_key}.{output_format.lower()}"

    async def _async_synthesize(
        self,
        text: str,
        voice: str,
        output_path: str,
        rate: str = "+0%",
        pitch: str = "+0Hz",
        volume: str = "+0%",
    ) -> Dict[str, Any]:
        """Async synthesis implementation"""
        communicate = edge_tts.Communicate(
            text=text,
            voice=voice,
            rate=rate,
            pitch=pitch,
            volume=volume,
        )
        await communicate.save(output_path)
        return {
            "status": "success",
            "output_path": output_path,
            "voice": voice,
            "text_length": len(text),
        }

    async def _async_list_voices(self, language_filter: str = "vi") -> List[Dict[str, Any]]:
        """Async voice list implementation"""
        voices_manager = await edge_tts.VoicesManager.create_await()
        voices = voices_manager.find(Language=language_filter)
        result = []
        for v in voices:
            result.append(
                {
                    "name": v.get("ShortName", v.get("Name", "")),
                    "locale": v.get("Locale", ""),
                    "language": v.get("Language", ""),
                    "gender": v.get("Gender", ""),
                    "friendly_name": v.get("FriendlyName", ""),
                }
            )
        return result

    def synthesize(
        self,
        text: str,
        voice: str,
        output_path: str,
        rate: str = "+0%",
        pitch: str = "+0Hz",
        volume: str = "+0%",
    ) -> Dict[str, Any]:
        """Synthesize text to audio using Edge TTS"""
        if not text or not text.strip():
            return {"status": "error", "error": "Empty text"}

        output_path = str(Path(output_path))
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        # Check cache
        if self.config.dubbing_use_cache:
            cache_key = self._get_cache_key(text, voice, rate, pitch, volume)
            cache_path = self._get_cache_path(cache_key, self.config.dubbing_output_format)
            if cache_path and cache_path.exists():
                import shutil

                shutil.copy2(str(cache_path), output_path)
                logger.debug(f"Cache hit for text: {text[:50]}...")
                return {
                    "status": "success",
                    "output_path": output_path,
                    "voice": voice,
                    "text_length": len(text),
                    "cached": True,
                }

        # Synthesize
        try:
            start_time = time.time()
            result = self._run_async(
                self._async_synthesize(text, voice, output_path, rate, pitch, volume)
            )
            elapsed = time.time() - start_time

            # Save to cache
            if self.config.dubbing_use_cache:
                cache_key = self._get_cache_key(text, voice, rate, pitch, volume)
                cache_path = self._get_cache_path(cache_key, self.config.dubbing_output_format)
                if cache_path:
                    import shutil

                    shutil.copy2(output_path, str(cache_path))

            result["elapsed"] = elapsed
            logger.debug(f"Synthesized in {elapsed:.2f}s: {text[:50]}...")
            return result
        except Exception as e:
            logger.error(f"Edge TTS synthesis failed: {e}")
            return {"status": "error", "error": str(e), "output_path": output_path}

    def list_voices(self, language_filter: str = "vi") -> List[Dict[str, Any]]:
        """List available voices from Edge TTS"""
        try:
            voices = self._run_async(self._async_list_voices(language_filter))
            return voices
        except Exception as e:
            logger.error(f"Failed to list Edge TTS voices: {e}")
            return []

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
        """Synthesize multiple texts concurrently"""
        if not texts:
            return []

        output_dir = str(Path(output_dir))
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        concurrency = max(1, concurrency)
        semaphore = asyncio.Semaphore(concurrency)

        async def _synthesize_one(index: int, text: str) -> tuple:
            async with semaphore:
                ext = self.config.dubbing_output_format.lower()
                filename = f"batch_{index:04d}.{ext}"
                output_path = str(Path(output_dir) / filename)
                result = await self._async_synthesize(text, voice, output_path, rate, pitch, volume)
                return index, result.get("output_path", "")

        async def _batch_coroutine():
            tasks = [_synthesize_one(i, text) for i, text in enumerate(texts)]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            output_paths = [""] * len(texts)
            for res in results:
                if isinstance(res, Exception):
                    logger.error(f"Batch synthesis error: {res}")
                    continue
                idx, path = res
                output_paths[idx] = path
            return output_paths

        try:
            return self._run_async(_batch_coroutine())
        except Exception as e:
            logger.error(f"Edge TTS batch synthesis failed: {e}")
            return [""] * len(texts)
