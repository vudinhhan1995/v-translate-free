#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CapCut/Bcut ASR service wrapper

Provides automatic speech recognition via CapCut/Bcut API.
Supports chunk-based processing for long audio/video files.
"""

import asyncio
import logging
import os
import time
from pathlib import Path
from typing import List, Optional, Dict, Any, Callable
from dataclasses import dataclass

from src.subtitle.parser import SubtitleEntry

logger = logging.getLogger(__name__)


@dataclass
class CapCutASRConfig:
    """CapCut ASR configuration"""
    api_endpoint: str = "https://api.bcut.com/api/v1/asr"
    upload_endpoint: str = "https://api.bcut.com/api/v1/upload"
    timeout: int = 300
    max_retries: int = 3
    chunk_duration_default: float = 300.0
    chunk_overlap: float = 2.0
    max_concurrent_chunks: int = 3


class CapCutASRError(Exception):
    """CapCut ASR service error"""
    pass


class CapCutASRService:
    """CapCut/Bcut ASR service wrapper"""
    
    def __init__(self, config):
        """
        Initialize CapCut ASR service
        
        Args:
            config: Config object from src.config.Config
        """
        self.config = config
        self.asr_config = CapCutASRConfig()
        self._upload_token: Optional[str] = None
        
    def recognize_file(
        self, 
        file_path: str, 
        language: str = "vi",
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> Dict[str, Any]:
        """
        Recognize speech in an audio/video file
        
        Args:
            file_path: Path to audio/video file
            language: Language code (default: "vi" for Vietnamese)
            progress_callback: Optional callback(progress: float, message: str)
        
        Returns:
            Dict with keys:
                - success: bool
                - subtitles: List[SubtitleEntry]
                - error: str (empty if success)
        """
        if not os.path.exists(file_path):
            return {
                "success": False,
                "subtitles": [],
                "error": f"File not found: {file_path}"
            }
        
        file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
        logger.info(f"Starting ASR for: {file_path} ({file_size_mb:.1f} MB)")
        
        try:
            if progress_callback:
                progress_callback(0.0, "Đang phân tích file...")
            
            audio_duration = self._get_audio_duration(file_path)
            logger.info(f"Audio duration: {audio_duration:.2f}s")
            
            if audio_duration > self.asr_config.chunk_duration_default:
                logger.info(f"Long file detected, using chunk processing")
                return self.recognize_chunks(
                    file_path, 
                    chunk_duration=self.asr_config.chunk_duration_default,
                    language=language,
                    progress_callback=progress_callback
                )
            
            if progress_callback:
                progress_callback(0.2, "Đang tải lên...")
            
            result = self._run_async(
                self._upload_and_process(file_path, language)
            )
            
            if progress_callback:
                progress_callback(0.8, "Đang tạo phụ đề...")
            
            subtitles = self._generate_subtitles_from_result(
                result_text=result.get("text", ""),
                audio_duration=audio_duration
            )
            
            if progress_callback:
                progress_callback(1.0, "Hoàn tất")
            
            logger.info(f"ASR completed: {len(subtitles)} subtitles generated")
            
            return {
                "success": True,
                "subtitles": subtitles,
                "error": ""
            }
            
        except CapCutASRError as e:
            logger.error(f"ASR error: {e}")
            return {
                "success": False,
                "subtitles": [],
                "error": str(e)
            }
        except Exception as e:
            logger.error(f"Unexpected ASR error: {e}", exc_info=True)
            return {
                "success": False,
                "subtitles": [],
                "error": f"Lỗi không mong đợi: {str(e)}"
            }
    
    def recognize_chunks(
        self, 
        file_path: str, 
        chunk_duration: float = 300.0,
        language: str = "vi",
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> Dict[str, Any]:
        """
        Recognize speech in long files by processing in chunks
        
        Args:
            file_path: Path to audio/video file
            chunk_duration: Duration of each chunk in seconds
            language: Language code
            progress_callback: Optional callback(progress: float, message: str)
        
        Returns:
            Dict with keys:
                - success: bool
                - subtitles: List[SubtitleEntry]
                - error: str
        """
        try:
            audio_duration = self._get_audio_duration(file_path)
            chunks = self._calculate_chunks(audio_duration, chunk_duration)
            total_chunks = len(chunks)
            
            if total_chunks <= 1:
                return self.recognize_file(file_path, language, progress_callback)
            
            logger.info(f"Processing {total_chunks} chunks")
            all_subtitles: List[SubtitleEntry] = []
            
            for i, (chunk_start, chunk_end) in enumerate(chunks):
                chunk_progress = i / total_chunks
                message = f"Đang xử lý đoạn {i + 1}/{total_chunks}"
                
                if progress_callback:
                    progress_callback(chunk_progress * 0.8, message)
                
                logger.info(f"Processing chunk {i+1}/{total_chunks}: {chunk_start:.1f}s - {chunk_end:.1f}s")
                
                try:
                    chunk_result = self._run_async(
                        self._upload_and_process(
                            file_path, 
                            language,
                            chunk_start=chunk_start,
                            chunk_end=chunk_end
                        )
                    )
                    
                    chunk_subtitles = self._generate_subtitles_from_result(
                        result_text=chunk_result.get("text", ""),
                        audio_duration=chunk_end - chunk_start,
                        global_start=chunk_start
                    )
                    
                    all_subtitles.extend(chunk_subtitles)
                    
                except Exception as e:
                    logger.error(f"Failed to process chunk {i+1}: {e}")
                    continue
            
            all_subtitles = self._merge_and_clean_subtitles(all_subtitles)
            
            if progress_callback:
                progress_callback(1.0, "Hoàn tất")
            
            return {
                "success": True,
                "subtitles": all_subtitles,
                "error": ""
            }
            
        except Exception as e:
            logger.error(f"Chunk processing error: {e}")
            return {
                "success": False,
                "subtitles": [],
                "error": str(e)
            }
    
    def _upload_and_process(
        self, 
        file_path: str, 
        language: str = "vi",
        chunk_start: Optional[float] = None,
        chunk_end: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Upload file and process with CapCut ASR API
        
        PLACEHOLDER: Replace with actual API implementation
        Based on reverse engineering of CapCut/Bcut ASR API
        
        Args:
            file_path: Path to audio/video file
            language: Language code
            chunk_start: Optional chunk start time (seconds)
            chunk_end: Optional chunk end time (seconds)
        
        Returns:
            Dict with "text" key containing recognized text
        """
        logger.info(
            f"Upload and process: {file_path} "
            f"(lang={language}, chunk={chunk_start}s-{chunk_end}s)"
        )
        
        # Simulate API call latency
        time.sleep(0.1)
        
        # TODO: Replace with actual CapCut ASR API implementation
        # Expected flow:
        # 1. Upload file to upload_endpoint
        # 2. Get file_id / upload_token
        # 3. Submit ASR task to api_endpoint
        # 4. Poll for result
        # 5. Return transcribed text
        
        file_name = Path(file_path).name
        logger.debug(f"Simulated API call for {file_name}")
        
        return {
            "text": "",
            "language": language,
            "duration": chunk_end - chunk_start if chunk_start is not None else None,
            "segments": []
        }
    
    def _generate_subtitles_from_result(
        self,
        result_text: str,
        audio_duration: float,
        global_start: float = 0.0,
        max_chars_per_subtitle: int = 140,
        min_duration: float = 1.5,
        max_duration: float = 7.0,
        padding: float = 0.1
    ) -> List[SubtitleEntry]:
        """
        Generate SubtitleEntry list from ASR result text
        
        Segments text into timed subtitle chunks based on audio duration.
        
        Args:
            result_text: Transcribed text from ASR
            audio_duration: Total audio duration in seconds
            global_start: Global start time offset for chunk
            max_chars_per_subtitle: Maximum characters per subtitle
            min_duration: Minimum subtitle duration in seconds
            max_duration: Maximum subtitle duration in seconds
            padding: Time padding between subtitles
        
        Returns:
            List of SubtitleEntry objects
        """
        if not result_text or not result_text.strip():
            logger.warning("Empty ASR result text")
            return []
        
        if audio_duration <= 0:
            logger.warning("Invalid audio duration")
            return []
        
        text = result_text.strip()
        sentences = self._split_text_to_sentences(text)
        
        subtitles: List[SubtitleEntry] = []
        current_time = global_start
        
        for sentence in sentences:
            if not sentence.strip():
                continue
            
            sentence_duration = self._estimate_duration(
                sentence, audio_duration, len(text)
            )
            
            sentence_duration = max(sentence_duration, min_duration)
            sentence_duration = min(sentence_duration, max_duration)
            
            if len(sentence) > max_chars_per_subtitle:
                parts = self._split_sentence_by_chars(sentence, max_chars_per_subtitle)
                for part in parts:
                    part_duration = self._estimate_duration(
                        part, sentence_duration / len(parts) if parts else sentence_duration
                    )
                    part_duration = max(part_duration, min_duration)
                    part_duration = min(part_duration, max_duration)
                    
                    start = current_time + padding
                    end = current_time + part_duration
                    
                    subtitles.append(SubtitleEntry(
                        index=len(subtitles) + 1,
                        start_time=start,
                        end_time=end,
                        start_text=self._format_srt_timestamp(start),
                        end_text=self._format_srt_timestamp(end),
                        text=part.strip()
                    ))
                    
                    current_time = end
            else:
                start = current_time + padding
                end = current_time + sentence_duration
                
                subtitles.append(SubtitleEntry(
                    index=len(subtitles) + 1,
                    start_time=start,
                    end_time=end,
                    start_text=self._format_srt_timestamp(start),
                    end_text=self._format_srt_timestamp(end),
                    text=sentence.strip()
                ))
                
                current_time = end
        
        remaining = audio_duration - (current_time - global_start)
        if remaining > 0.1 and subtitles:
            subtitles[-1].end_time = min(
                subtitles[-1].end_time + remaining,
                global_start + audio_duration
            )
            subtitles[-1].end_text = self._format_srt_timestamp(subtitles[-1].end_time)
        
        logger.info(f"Generated {len(subtitles)} subtitle entries")
        return subtitles
    
    def _calculate_chunks(
        self, 
        duration: float, 
        chunk_duration: float
    ) -> List[tuple]:
        """
        Calculate chunk boundaries
        
        Args:
            duration: Total audio duration in seconds
            chunk_duration: Desired chunk duration in seconds
        
        Returns:
            List of (start, end) tuples
        """
        overlap = self.asr_config.chunk_overlap
        chunks = []
        pos = 0.0
        
        while pos < duration:
            end = min(pos + chunk_duration, duration)
            chunks.append((pos, end))
            
            if end >= duration:
                break
            
            pos = end - overlap
        
        return chunks
    
    def _merge_and_clean_subtitles(
        self, 
        subtitles: List[SubtitleEntry],
        merge_threshold: float = 0.3
    ) -> List[SubtitleEntry]:
        """
        Merge overlapping subtitles and clean up
        
        Args:
            subtitles: List of subtitle entries
            merge_threshold: Gap threshold for merging
        
        Returns:
            Cleaned and merged subtitle list
        """
        if not subtitles:
            return []
        
        cleaned = []
        
        for sub in subtitles:
            if sub.start_time >= sub.end_time:
                continue
            
            if not sub.text.strip():
                continue
            
            if cleaned:
                prev = cleaned[-1]
                if sub.start_time - prev.end_time < merge_threshold:
                    prev.end_time = max(prev.end_time, sub.end_time)
                    prev.text += " " + sub.text.strip()
                    continue
            
            cleaned.append(sub)
        
        for i, sub in enumerate(cleaned, 1):
            sub.index = i
        
        return cleaned
    
    def _split_text_to_sentences(self, text: str) -> List[str]:
        """
        Split text into sentences
        
        Args:
            text: Input text
        
        Returns:
            List of sentence strings
        """
        import re
        
        text = text.strip()
        if not text:
            return []
        
        sentences = re.split(r'(?<=[.!?])\s+', text)
        
        if len(sentences) <= 1:
            sentences = [s.strip() for s in text.split('\n') if s.strip()]
        
        if not sentences:
            sentences = [text]
        
        return [s.strip() for s in sentences if s.strip()]
    
    def _split_sentence_by_chars(self, sentence: str, max_chars: int) -> List[str]:
        """
        Split long sentence by character limit
        
        Args:
            sentence: Input sentence
            max_chars: Maximum characters per part
        
        Returns:
            List of string parts
        """
        if len(sentence) <= max_chars:
            return [sentence]
        
        import re
        
        parts = []
        words = sentence.split()
        current = []
        current_length = 0
        
        for word in words:
            word_len = len(word)
            if current_length + word_len + (1 if current else 0) > max_chars and current:
                parts.append(" ".join(current))
                current = []
                current_length = 0
            
            if current_length + word_len + (1 if current else 0) > max_chars:
                parts.append(word)
                continue
            
            current.append(word)
            current_length += word_len + (1 if len(current) > 1 else 0)
        
        if current:
            parts.append(" ".join(current))
        
        return parts
    
    def _estimate_duration(
        self, 
        text: str, 
        total_duration: float, 
        total_chars: int
    ) -> float:
        """
        Estimate subtitle duration based on text length
        
        Args:
            text: Subtitle text
            total_duration: Total available duration
            total_chars: Total characters in all text
        
        Returns:
            Estimated duration in seconds
        """
        if total_chars <= 0:
            return min(total_duration, 5.0)
        
        ratio = len(text) / total_chars
        estimated = total_duration * ratio
        
        return estimated
    
    def _get_audio_duration(self, file_path: str) -> float:
        """
        Get audio duration from media file
        
        Args:
            file_path: Path to audio/video file
        
        Returns:
            Duration in seconds
        """
        try:
            import subprocess
            import json
            
            cmd = [
                "ffprobe",
                "-v", "quiet",
                "-print_format", "json",
                "-show_format",
                file_path
            ]
            
            result = subprocess.run(
                cmd, 
                capture_output=True, 
                text=True, 
                timeout=30
            )
            
            if result.returncode == 0:
                data = json.loads(result.stdout)
                duration = float(data.get("format", {}).get("duration", 0))
                if duration > 0:
                    return duration
            
            file_size = os.path.getsize(file_path)
            estimated = file_size / (1024 * 1024) * 2.0
            logger.warning(f"Could not detect duration, using estimate: {estimated:.1f}s")
            return estimated
            
        except Exception as e:
            logger.error(f"Error getting audio duration: {e}")
            file_size = os.path.getsize(file_path) / (1024 * 1024)
            return max(file_size * 2.0, 1.0)
    
    def _format_srt_timestamp(self, seconds: float) -> str:
        """
        Format timestamp for SRT
        
        Args:
            seconds: Time in seconds
        
        Returns:
            SRT format timestamp string (HH:MM:SS,mmm)
        """
        td = seconds
        h = int(td // 3600)
        m = int((td % 3600) // 60)
        s = int(td % 60)
        ms = int((td % 1) * 1000)
        
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    
    def _run_async(self, coroutine) -> Any:
        """
        Run asyncio coroutine from sync context
        
        Args:
            coroutine: Asyncio coroutine
        
        Returns:
            Coroutine result
        """
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(coroutine)
        else:
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(asyncio.run, coroutine)
                return future.result(timeout=self.asr_config.timeout)
