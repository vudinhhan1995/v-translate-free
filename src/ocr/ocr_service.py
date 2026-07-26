#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import logging
import os
import tempfile
import subprocess
import threading
from typing import List, Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class OCRService:
    def __init__(self, languages: List[str] = None):
        self._reader = None
        self._reader_lock = threading.Lock()
        self.languages = languages or ['en', 'vi']
        self._easyocr_available = self._check_easyocr()

    def _check_easyocr(self) -> bool:
        try:
            import easyocr
            return True
        except ImportError:
            logger.warning("EasyOCR is not installed. Install it with: pip install easyocr")
            return False

    def _get_easyocr_reader(self, languages: List[str] = None):
        if not self._easyocr_available:
            raise ImportError("EasyOCR is not installed. Install it with: pip install easyocr")

        langs = languages or self.languages

        with self._reader_lock:
            if self._reader is None:
                try:
                    import torch
                    gpu_available = torch.cuda.is_available()
                    logger.info(f"Initializing EasyOCR with languages={langs}, gpu={gpu_available}")
                    import easyocr
                    self._reader = easyocr.Reader(langs, gpu=gpu_available)
                    logger.info("EasyOCR reader initialized successfully")
                except Exception as e:
                    logger.error(f"Failed to initialize EasyOCR: {e}")
                    raise
            return self._reader

    def _detect_gpu(self) -> bool:
        try:
            import torch
            return torch.cuda.is_available()
        except ImportError:
            return False

    def _find_ffmpeg(self) -> str:
        possible_paths = [
            "ffmpeg",
            str(Path(__file__).parent.parent.parent / "bin" / "ffmpeg.exe"),
            str(Path(__file__).parent.parent.parent / "_internal" / "ffmpeg.exe"),
            str(Path(__file__).parent.parent.parent / "_internal" / "ffmpeg"),
        ]

        for path in possible_paths:
            if os.path.exists(path):
                return path

        import shutil
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            return ffmpeg

        return "ffmpeg"

    def _find_ffprobe(self) -> str:
        possible_paths = [
            "ffprobe",
            str(Path(__file__).parent.parent.parent / "bin" / "ffprobe.exe"),
            str(Path(__file__).parent.parent.parent / "_internal" / "ffprobe.exe"),
            str(Path(__file__).parent.parent.parent / "_internal" / "ffprobe"),
        ]

        for path in possible_paths:
            if os.path.exists(path):
                return path

        import shutil
        ffprobe = shutil.which("ffprobe")
        if ffprobe:
            return ffprobe

        return "ffprobe"

    def _get_video_duration(self, video_path: str) -> float:
        try:
            ffprobe = self._find_ffprobe()
            cmd = [
                ffprobe,
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                video_path
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode == 0:
                return float(result.stdout.strip())
            return 0.0
        except Exception as e:
            logger.error(f"Failed to get video duration: {e}")
            return 0.0

    def _extract_frames(self, video_path: str, sample_interval: float, max_frames: int) -> List[str]:
        duration = self._get_video_duration(video_path)
        if duration <= 0:
            logger.error("Could not determine video duration")
            return []

        num_frames = min(int(duration / sample_interval), max_frames)
        if num_frames <= 0:
            return []

        temp_dir = tempfile.mkdtemp(prefix="ocr_frames_")
        ffmpeg = self._find_ffmpeg()
        output_pattern = os.path.join(temp_dir, "frame_%04d.png")

        cmd = [
            ffmpeg,
            "-i", video_path,
            "-vf", f"fps=1/{sample_interval}",
            "-vframes", str(num_frames),
            "-y",
            output_pattern
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                logger.error(f"FFmpeg frame extraction failed: {result.stderr}")
                return []

            frames = sorted([os.path.join(temp_dir, f) for f in os.listdir(temp_dir) if f.endswith('.png')])
            logger.info(f"Extracted {len(frames)} frames from video")
            return frames

        except Exception as e:
            logger.error(f"Frame extraction error: {e}")
            return []

    def extract_text_from_image(self, image_path: str) -> dict:
        if not os.path.exists(image_path):
            return {
                'success': False,
                'text': '',
                'confidence': 0.0,
                'error': f"Image not found: {image_path}"
            }

        if not self._easyocr_available:
            return {
                'success': False,
                'text': '',
                'confidence': 0.0,
                'error': 'EasyOCR is not installed. Please install it with: pip install easyocr'
            }

        try:
            reader = self._get_easyocr_reader()
            logger.info(f"Running OCR on image: {image_path}")

            result = reader.readtext(image_path, paragraph=True)

            if not result:
                return {
                    'success': True,
                    'text': '',
                    'confidence': 0.0,
                    'error': None
                }

            full_text = ' '.join([item[1] for item in result])
            confidences = [item[2] for item in result if len(item) > 2]
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

            logger.info(f"OCR completed. Text length: {len(full_text)}, Confidence: {avg_confidence:.2f}")

            return {
                'success': True,
                'text': full_text.strip(),
                'confidence': avg_confidence,
                'error': None
            }

        except ImportError as e:
            logger.error(f"EasyOCR import error: {e}")
            return {
                'success': False,
                'text': '',
                'confidence': 0.0,
                'error': 'EasyOCR is not installed. Please install it with: pip install easyocr'
            }
        except Exception as e:
            logger.error(f"OCR failed: {e}")
            return {
                'success': False,
                'text': '',
                'confidence': 0.0,
                'error': str(e)
            }

    def extract_text_from_video_frames(self, video_path: str, sample_interval: float = 2.0, max_frames: int = 100) -> List[dict]:
        if not os.path.exists(video_path):
            logger.error(f"Video not found: {video_path}")
            return [{
                'success': False,
                'text': '',
                'confidence': 0.0,
                'error': f"Video not found: {video_path}"
            }]

        if not self._easyocr_available:
            return [{
                'success': False,
                'text': '',
                'confidence': 0.0,
                'error': 'EasyOCR is not installed. Please install it with: pip install easyocr'
            }]

        frames = self._extract_frames(video_path, sample_interval, max_frames)
        if not frames:
            return [{
                'success': False,
                'text': '',
                'confidence': 0.0,
                'error': 'Failed to extract frames from video'
            }]

        results = []
        for i, frame_path in enumerate(frames):
            logger.info(f"Processing frame {i + 1}/{len(frames)}: {frame_path}")
            result = self.extract_text_from_image(frame_path)
            result['frame_path'] = frame_path
            result['frame_index'] = i
            results.append(result)

        try:
            temp_dir = os.path.dirname(frames[0]) if frames else None
            if temp_dir and os.path.exists(temp_dir):
                for f in frames:
                    try:
                        os.remove(f)
                    except OSError:
                        pass
                os.rmdir(temp_dir)
        except Exception as e:
            logger.warning(f"Failed to cleanup temp frames: {e}")

        return results

    def extract_subtitle_regions(self, image_path: str, regions: List[dict] = None) -> dict:
        if not os.path.exists(image_path):
            return {
                'success': False,
                'text': '',
                'confidence': 0.0,
                'error': f"Image not found: {image_path}"
            }

        if not regions:
            return self.extract_text_from_image(image_path)

        if not self._easyocr_available:
            return {
                'success': False,
                'text': '',
                'confidence': 0.0,
                'error': 'EasyOCR is not installed. Please install it with: pip install easyocr'
            }

        try:
            from PIL import Image

            img = Image.open(image_path)
            img_width, img_height = img.size

            reader = self._get_easyocr_reader()

            region_results = []
            all_texts = []
            all_confidences = []

            for i, region in enumerate(regions):
                x_pct = region.get('x', 0.0)
                y_pct = region.get('y', 0.0)
                w_pct = region.get('w', 100.0)
                h_pct = region.get('h', 100.0)

                left = int(x_pct * img_width / 100.0)
                top = int(y_pct * img_height / 100.0)
                right = int((x_pct + w_pct) * img_width / 100.0)
                bottom = int((y_pct + h_pct) * img_height / 100.0)

                left = max(0, min(left, img_width))
                top = max(0, min(top, img_height))
                right = max(0, min(right, img_width))
                bottom = max(0, min(bottom, img_height))

                if right <= left or bottom <= top:
                    continue

                cropped = img.crop((left, top, right, bottom))

                temp_file = tempfile.NamedTemporaryFile(suffix='.png', delete=False)
                cropped.save(temp_file.name)
                temp_file.close()

                try:
                    result = reader.readtext(temp_file.name, paragraph=True)
                    text = ' '.join([item[1] for item in result]) if result else ''
                    confidences = [item[2] for item in result if len(item) > 2]
                    confidence = sum(confidences) / len(confidences) if confidences else 0.0

                    region_results.append({
                        'region_index': i,
                        'text': text.strip(),
                        'confidence': confidence
                    })

                    if text.strip():
                        all_texts.append(text.strip())
                        all_confidences.append(confidence)

                finally:
                    try:
                        os.remove(temp_file.name)
                    except OSError:
                        pass

            avg_confidence = sum(all_confidences) / len(all_confidences) if all_confidences else 0.0

            return {
                'success': True,
                'text': '\n'.join(all_texts),
                'confidence': avg_confidence,
                'error': None,
                'regions': region_results
            }

        except ImportError:
            return {
                'success': False,
                'text': '',
                'confidence': 0.0,
                'error': 'EasyOCR or Pillow is not installed. Please install them with: pip install easyocr Pillow'
            }
        except Exception as e:
            logger.error(f"Region OCR failed: {e}")
            return {
                'success': False,
                'text': '',
                'confidence': 0.0,
                'error': str(e)
            }
