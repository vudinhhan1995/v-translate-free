#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video downloader using yt-dlp
"""

import os
import subprocess
import logging
import json
from pathlib import Path
from typing import Optional, Dict, Any, List
import threading
import queue

logger = logging.getLogger(__name__)


class VideoDownloader:
    """Download videos from various platforms using yt-dlp"""
    
    def __init__(self, config, output_dir: str = "output"):
        self.config = config
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.ytdlp_path = self._find_ytdlp()
    
    def _find_ytdlp(self) -> str:
        """Find yt-dlp executable"""
        possible_paths = [
            "yt-dlp",
            str(Path(__file__).parent.parent.parent / "bin" / "yt-dlp.exe"),
            str(Path(__file__).parent.parent.parent / "v-translate-19-7" / "_internal" / "yt-dlp.exe"),
            str(Path(__file__).parent.parent / "yt-dlp.exe"),
            "C:\\yt-dlp\\yt-dlp.exe",
        ]
        
        for path in possible_paths:
            if os.path.exists(path) or os.system(f"where {path} >nul 2>&1") == 0:
                return path
        
        return "yt-dlp"  # Default to PATH
    
    def download(self, url: str, progress_callback=None) -> Dict[str, Any]:
        """
        Download video from URL
        
        Args:
            url: Video URL
            progress_callback: Function called with (progress, status) updates
        
        Returns:
            Dict with download info (file_path, title, etc.)
        """
        try:
            output_template = str(self.output_dir / "%(title)s.%(ext)s")
            
            cmd = [
                self.ytdlp_path,
                url,
                "-o", output_template,
                "--no-playlist",
                "--extract-audio", "false",
                "--write-subs", "false",
                "--write-auto-subs", "false",
                "--merge-output-format", "mp4",
                "--prefer-ffmpeg",
                "--ffmpeg-location", str(Path(__file__).parent.parent.parent / "v-translate-19-7" / "_internal"),
                "-j",  # JSON output
            ]
            
            logger.info(f"Downloading: {url}")
            
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                errors='replace'
            )
            
            result_info = {}
            
            for line in process.stdout:
                line = line.strip()
                if not line:
                    continue
                
                try:
                    data = json.loads(line)
                    if 'filename' in data:
                        result_info['file_path'] = data.get('filename', '')
                    if 'title' in data:
                        result_info['title'] = data.get('title', '')
                    if 'ext' in data:
                        result_info['ext'] = data.get('ext', '')
                    
                    # Progress
                    if progress_callback and '_percent_str' in data:
                        progress_str = data['_percent_str'].replace('%', '').strip()
                        try:
                            progress = float(progress_str)
                            status = data.get('status', 'downloading')
                            progress_callback(progress, status)
                        except:
                            pass
                    
                    if data.get('status') == 'finished':
                        result_info['file_path'] = data.get('filename', '')
                        
                except json.JSONDecodeError:
                    pass
            
            process.wait()
            
            if process.returncode == 0:
                logger.info(f"Download complete: {result_info.get('file_path', 'unknown')}")
                return {
                    'success': True,
                    'file_path': result_info.get('file_path', ''),
                    'title': result_info.get('title', ''),
                    'error': None
                }
            else:
                stderr = process.stderr.read()
                logger.error(f"Download failed: {stderr}")
                return {
                    'success': False,
                    'file_path': None,
                    'title': None,
                    'error': f"yt-dlp failed with code {process.returncode}: {stderr[:200]}"
                }
                
        except Exception as e:
            logger.error(f"Download error: {e}")
            return {
                'success': False,
                'file_path': None,
                'title': None,
                'error': str(e)
            }
    
    def download_audio(self, url: str, output_path: str = None) -> Dict[str, Any]:
        """Download and extract audio"""
        try:
            output_path = output_path or str(self.output_dir / "audio.mp3")
            
            cmd = [
                self.ytdlp_path,
                url,
                "-o", output_path,
                "--extract-audio",
                "--audio-format", "mp3",
                "--audio-quality", "0",
                "--no-playlist",
                "-j",
            ]
            
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                errors='replace'
            )
            
            process.wait()
            
            if process.returncode == 0 and os.path.exists(output_path):
                return {'success': True, 'file_path': output_path}
            else:
                return {'success': False, 'error': 'Failed to extract audio'}
                
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def get_video_info(self, url: str) -> Dict[str, Any]:
        """Get video info without downloading"""
        try:
            cmd = [
                self.ytdlp_path,
                url,
                "-j",
                "--no-download",
                "--no-playlist",
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace'
            )
            
            if result.returncode == 0:
                data = json.loads(result.stdout)
                return {
                    'title': data.get('title', ''),
                    'duration': data.get('duration', 0),
                    'uploader': data.get('uploader', ''),
                    'description': data.get('description', '')[:500],
                    'thumbnail': data.get('thumbnail', ''),
                    'formats': len(data.get('formats', [])),
                    'success': True
                }
            else:
                return {'success': False, 'error': result.stderr[:200]}
                
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def download_subtitles(self, url: str, output_path: str = None) -> Dict[str, Any]:
        """Download video subtitles if available"""
        try:
            output_path = output_path or str(self.output_dir / "subtitles")
            Path(output_path).mkdir(parents=True, exist_ok=True)
            
            cmd = [
                self.ytdlp_path,
                url,
                "--write-subs",
                "--write-auto-subs",
                "--sub-lang", "en,vi,zh-Hans",
                "--sub-format", "srt",
                "-o", str(Path(output_path) / "%(title)s.%(ext)s"),
                "--no-download",
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace'
            )
            
            # Check for downloaded subtitle files
            subtitle_files = list(Path(output_path).glob("*.srt"))
            
            return {
                'success': len(subtitle_files) > 0,
                'files': [str(f) for f in subtitle_files],
                'error': result.stderr[:200] if result.returncode != 0 else None
            }
            
        except Exception as e:
            return {'success': False, 'error': str(e)}
