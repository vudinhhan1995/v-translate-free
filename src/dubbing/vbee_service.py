#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VBee TTS service implementation
"""

import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

from src.config import DubbingConfig
from src.dubbing.tts_service import TTSService

logger = logging.getLogger(__name__)


class VBeeTTSService(TTSService):
    """VBee TTS service using VBee API"""

    def __init__(self, config: DubbingConfig):
        self.config = config
        self.session = requests.Session()
        self._setup_session()

    def _setup_session(self):
        """Configure requests session with default headers"""
        self.session.headers.update({
            "Content-Type": "application/json",
            "Accept": "application/json",
        })

    def _get_auth_headers(self) -> Dict[str, str]:
        """Get authentication headers for VBee API"""
        headers = {}
        if self.config.dubbing_vbee_app_id:
            headers["app_id"] = self.config.dubbing_vbee_app_id
        if self.config.dubbing_vbee_token:
            headers["token"] = self.config.dubbing_vbee_token
        return headers

    def _build_payload(self, text: str, voice: str) -> Dict[str, Any]:
        """Build request payload for synthesis"""
        payload = {
            "text": text,
            "voice": voice,
            "bitrate": self.config.dubbing_vbee_bitrate,
            "audio_type": self.config.dubbing_vbee_audio_type,
        }
        return payload

    def _download_audio(self, url: str, output_path: str) -> bool:
        """Download audio from URL to file"""
        try:
            response = self.session.get(url, timeout=120)
            response.raise_for_status()
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "wb") as f:
                f.write(response.content)
            return True
        except Exception as e:
            logger.error(f"Failed to download VBee audio: {e}")
            return False

    def synthesize(
        self,
        text: str,
        voice: str,
        output_path: str,
        rate: str = "+0%",
        pitch: str = "+0Hz",
        volume: str = "+0%",
    ) -> Dict[str, Any]:
        """Synthesize text to audio using VBee API"""
        if not text or not text.strip():
            return {"status": "error", "error": "Empty text"}

        output_path = str(Path(output_path))
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        api_url = self.config.dubbing_vbee_api_url
        if not api_url:
            return {"status": "error", "error": "VBee API URL not configured"}

        headers = self._get_auth_headers()
        payload = self._build_payload(text, voice)

        try:
            start_time = time.time()
            response = self.session.post(
                api_url,
                json=payload,
                headers=headers,
                timeout=120,
            )
            response.raise_for_status()
            result = response.json()

            elapsed = time.time() - start_time

            # VBee typically returns audio URL in response
            audio_url = result.get("audio_path") or result.get("url") or result.get("audio_url")
            if audio_url:
                success = self._download_audio(audio_url, output_path)
                if not success:
                    return {"status": "error", "error": "Failed to download audio"}
            else:
                # Response might contain audio binary directly
                if response.status_code == 200 and response.headers.get("content-type", "").startswith("audio"):
                    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
                    with open(output_path, "wb") as f:
                        f.write(response.content)
                else:
                    return {
                        "status": "error",
                        "error": f"No audio URL in response: {result}",
                        "response": result,
                    }

            logger.debug(f"VBee synthesized in {elapsed:.2f}s: {text[:50]}...")
            return {
                "status": "success",
                "output_path": output_path,
                "voice": voice,
                "text_length": len(text),
                "elapsed": elapsed,
                "response": result,
            }
        except requests.exceptions.RequestException as e:
            logger.error(f"VBee API request failed: {e}")
            return {"status": "error", "error": str(e)}
        except Exception as e:
            logger.error(f"VBee synthesis failed: {e}")
            return {"status": "error", "error": str(e)}

    def list_voices(self, language_filter: str = "vi") -> List[Dict[str, Any]]:
        """List available voices from VBee API"""
        api_url = self.config.dubbing_vbee_voice_api_url
        if not api_url:
            logger.error("VBee voice API URL not configured")
            return []

        headers = self._get_auth_headers()

        # Use cached list if available
        if self.config.dubbing_vbee_voice_list:
            return self.config.dubbing_vbee_voice_list

        try:
            response = self.session.get(api_url, headers=headers, timeout=30)
            response.raise_for_status()
            result = response.json()

            voices = []
            voice_list = result if isinstance(result, list) else result.get("voices", result.get("data", []))

            for v in voice_list:
                voices.append(
                    {
                        "name": v.get("name", v.get("voice_id", "")),
                        "locale": v.get("locale", v.get("language", "")),
                        "language": v.get("language", ""),
                        "gender": v.get("gender", ""),
                        "friendly_name": v.get("friendly_name", v.get("name", "")),
                    }
                )

            logger.info(f"Loaded {len(voices)} VBee voices")
            return voices
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch VBee voices: {e}")
            return []
        except Exception as e:
            logger.error(f"Failed to parse VBee voices: {e}")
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
        """Synthesize multiple texts (sequential for API-based services)"""
        if not texts:
            return []

        output_dir = str(Path(output_dir))
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        output_paths = []
        for i, text in enumerate(texts):
            ext = self.config.dubbing_output_format.lower()
            filename = f"batch_{i:04d}.{ext}"
            output_path = str(Path(output_dir) / filename)
            result = self.synthesize(text, voice, output_path, rate, pitch, volume)
            output_paths.append(result.get("output_path", ""))

        return output_paths
