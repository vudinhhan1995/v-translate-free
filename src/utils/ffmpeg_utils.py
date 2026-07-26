#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FFmpeg helper utilities for video and audio processing
"""

import os
import subprocess
import threading
import queue
import logging
import shutil
from pathlib import Path
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


def find_ffmpeg() -> str:
    """Search for ffmpeg executable in common locations."""
    if shutil.which("ffmpeg"):
        return shutil.which("ffmpeg")

    base_dir = Path(__file__)
    candidates = [
        base_dir.parent.parent.parent / "bin" / "ffmpeg.exe",
        base_dir.parent.parent.parent / "_internal" / "ffmpeg.exe",
        base_dir.parent.parent.parent / "_internal" / "ffmpeg" / "bin" / "ffmpeg.exe",
        base_dir.parent.parent.parent / "ffmpeg.exe",
        base_dir.parent.parent / "_internal" / "ffmpeg.exe",
        base_dir.parent.parent / "_internal" / "ffmpeg" / "bin" / "ffmpeg.exe",
        base_dir.parent.parent / "ffmpeg.exe",
        Path("C:\\ffmpeg\\bin\\ffmpeg.exe"),
        Path("C:\\Program Files\\ffmpeg\\bin\\ffmpeg.exe"),
    ]

    for p in candidates:
        if p.exists():
            return str(p)

    logger.warning("ffmpeg not found in common locations, falling back to 'ffmpeg'")
    return "ffmpeg"


def find_ffprobe() -> str:
    """Search for ffprobe executable."""
    if shutil.which("ffprobe"):
        return shutil.which("ffprobe")

    ffmpeg_dir = str(Path(find_ffmpeg()).parent)
    candidates = [
        Path(__file__).parent.parent.parent / "bin" / "ffprobe.exe",
        Path(ffmpeg_dir) / "ffprobe.exe",
        Path(ffmpeg_dir) / "ffprobe",
        Path(__file__).parent.parent.parent / "_internal" / "ffprobe.exe",
        Path(__file__).parent.parent.parent / "_internal" / "ffprobe" / "bin" / "ffprobe.exe",
    ]

    for p in candidates:
        if p.exists():
            return str(p)

    return "ffprobe"


def _hex_to_ass_color(hex_color: str) -> str:
    """Convert #RRGGBB to ASS &HAABBGGRR format."""
    c = hex_color.lstrip("#")
    if len(c) != 6:
        return "00FFFFFF"
    r, g, b = c[0:2], c[2:4], c[4:6]
    return f"00{b}{g}{r}"


def _escape_filter_path(path: str) -> str:
    """Escape path for ffmpeg filter strings."""
    return str(Path(path)).replace("\\", "/").replace(":", "\\:")


def _stream_reader(pipe, q: queue.Queue):
    try:
        for line in iter(pipe.readline, ""):
            q.put(line)
    except Exception:
        pass
    finally:
        q.put(None)


def run_ffmpeg(args: List[str], progress_callback=None) -> Dict[str, Any]:
    """
    Run ffmpeg command and parse progress.

    Args:
        args: FFmpeg arguments list (excluding 'ffmpeg' executable)
        progress_callback: Optional callable(dict) invoked with
            {'stage': str, 'progress': float, 'status': str}

    Returns:
        dict with keys: success, error, stderr
    """
    cmd = [find_ffmpeg()] + args
    if "-y" not in cmd:
        cmd.append("-y")
    if "-progress" not in cmd:
        cmd.extend(["-progress", "pipe:1", "-nostats"])

    logger.debug(f"FFmpeg: {' '.join(str(a) for a in cmd)}")

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    out_q = queue.Queue()
    err_q = queue.Queue()

    t_out = threading.Thread(
        target=_stream_reader, args=(proc.stdout, out_q), daemon=True
    )
    t_err = threading.Thread(
        target=_stream_reader, args=(proc.stderr, err_q), daemon=True
    )
    t_out.start()
    t_err.start()

    duration = None
    stderr_accum = ""
    out_time_ms = 0

    while t_out.is_alive() or t_err.is_alive():
        while True:
            try:
                line = err_q.get_nowait()
            except queue.Empty:
                break
            if line is None:
                continue
            stderr_accum += line
            if "Duration:" in line and duration is None:
                try:
                    dur_str = line.split("Duration:")[1].split(",")[0].strip()
                    h, m, s = dur_str.split(":")
                    duration = int(h) * 3600 + int(m) * 60 + float(s)
                    logger.debug(f"Detected duration: {duration:.2f}s")
                except Exception:
                    pass

        while True:
            try:
                line = out_q.get_nowait()
            except queue.Empty:
                break
            if line is None:
                continue
            line = line.strip()
            if line.startswith("out_time_ms="):
                try:
                    out_time_ms = int(line.split("=", 1)[1])
                    if progress_callback and duration and duration > 0:
                        try:
                            progress = min(out_time_ms / 1_000_000 / duration, 1.0)
                            progress_callback(
                                {
                                    "stage": "processing",
                                    "progress": progress,
                                    "status": "processing",
                                }
                            )
                        except Exception:
                            pass
                except Exception:
                    pass

    t_out.join(timeout=2)
    t_err.join(timeout=2)
    rc = proc.wait()

    if rc == 0:
        logger.info("FFmpeg completed successfully")
        return {"success": True, "error": None, "stderr": stderr_accum}
    else:
        msg = stderr_accum[-500:] if stderr_accum else f"ffmpeg exited with code {rc}"
        logger.error(f"FFmpeg failed: {msg}")
        return {"success": False, "error": msg, "stderr": stderr_accum}


def get_video_duration(video_path: str) -> float:
    """Get video duration in seconds using ffprobe."""
    try:
        cmd = [
            find_ffprobe(),
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            video_path,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            duration = float(result.stdout.strip())
            logger.debug(f"Duration of {video_path}: {duration:.2f}s")
            return duration
        else:
            logger.error(f"ffprobe failed: {result.stderr}")
            return 0.0
    except Exception as e:
        logger.error(f"Failed to get duration: {e}")
        return 0.0


def extract_frames(video_path: str, output_dir: str, interval: float = 1.0) -> List[str]:
    """Extract frames from video at specified interval (seconds)."""
    try:
        out_dir = Path(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        output_pattern = str(out_dir / "frame_%05d.png")
        fps = 1.0 / interval if interval > 0 else 1.0

        args = [
            "-i",
            video_path,
            "-vf",
            f"fps={fps}",
            "-qscale:v",
            "2",
            output_pattern,
        ]
        result = run_ffmpeg(args)
        if not result["success"]:
            logger.error(f"Frame extraction failed: {result.get('error')}")
            return []

        frames = sorted(out_dir.glob("frame_*.png"))
        frame_paths = [str(f) for f in frames]
        logger.info(f"Extracted {len(frame_paths)} frames to {output_dir}")
        return frame_paths
    except Exception as e:
        logger.error(f"Frame extraction error: {e}")
        return []


def merge_audio_video(video_path: str, audio_path: str, output_path: str) -> bool:
    """Merge video with external audio track."""
    try:
        args = [
            "-i",
            video_path,
            "-i",
            audio_path,
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-shortest",
            output_path,
        ]
        result = run_ffmpeg(args)
        success = result["success"]
        if success:
            logger.info(f"Merged audio into {output_path}")
        else:
            logger.error(f"Audio merge failed: {result.get('error')}")
        return success
    except Exception as e:
        logger.error(f"Audio merge error: {e}")
        return False


def burn_subtitles(video_path: str, subtitle_path: str, output_path: str,
                   subtitle_style: dict = None) -> bool:
    """Burn subtitles into video."""
    try:
        style = subtitle_style or {}
        escaped_path = _escape_filter_path(subtitle_path)

        force_style_parts = [
            f"FontName={style.get('font_name', 'Arial')}",
            f"FontSize={style.get('font_size', 20)}",
            f"PrimaryColour=&H{_hex_to_ass_color(style.get('color', '#FFFFFF'))}",
            f"OutlineColour=&H{_hex_to_ass_color(style.get('outline_color', '#000000'))}",
            f"Bold={'-1' if style.get('bold', False) else '0'}",
            f"ScaleX={style.get('scale_x', 100)}",
            f"ScaleY={style.get('scale_y', 100)}",
            f"Shadow={style.get('shadow_depth', 0)}",
            f"Outline={style.get('outline_width', 2)}",
        ]

        if style.get("font_path"):
            force_style_parts.append(
                f"FontsDir={_escape_filter_path(style['font_path'])}"
            )

        force_style = ",".join(force_style_parts)
        vf = f"subtitles='{escaped_path}':force_style='{force_style}'"

        args = ["-i", video_path, "-vf", vf, "-c:a", "copy", output_path]
        result = run_ffmpeg(args)
        success = result["success"]
        if success:
            logger.info(f"Burned subtitles to {output_path}")
        else:
            logger.error(f"Subtitle burn failed: {result.get('error')}")
        return success
    except Exception as e:
        logger.error(f"Subtitle burn error: {e}")
        return False


def add_blur_region(video_path: str, output_path: str,
                    x_pct: float, y_pct: float,
                    w_pct: float, h_pct: float,
                    strength: int) -> bool:
    """Apply blur to a rectangular region of the video."""
    try:
        ew = f"iw*{w_pct}/100"
        eh = f"ih*{h_pct}/100"
        ex = f"iw*{x_pct}/100"
        ey = f"ih*{y_pct}/100"
        vf = (
            f"[0:v]crop={ew}:{eh}:{ex}:{ey},boxblur={strength}[blur];"
            f"[0:v][blur]overlay={ex}:{ey}"
        )

        args = [
            "-i",
            video_path,
            "-filter_complex",
            vf,
            "-c:a",
            "copy",
            output_path,
        ]
        result = run_ffmpeg(args)
        success = result["success"]
        if success:
            logger.info(f"Applied blur region to {output_path}")
        else:
            logger.error(f"Blur failed: {result.get('error')}")
        return success
    except Exception as e:
        logger.error(f"Blur error: {e}")
        return False


def add_logo(video_path: str, logo_path: str, output_path: str,
             x_pct: float, y_pct: float,
             w_pct: float, h_pct: float,
             opacity: float) -> bool:
    """Overlay a logo onto the video."""
    try:
        ow = f"{w_pct}*iw"
        oh = f"{h_pct}*ih"
        ox = f"main_w*{x_pct}/100"
        oy = f"main_h*{y_pct}/100"
        alpha = max(0.0, min(1.0, 1 - (opacity / 100.0)))

        escaped_logo = _escape_filter_path(logo_path)
        vf = (
            f"[1:v]format=rgba,colorchannelmixer=aa={alpha}[logo];"
            f"[0:v][logo]overlay={ox}:{oy}"
        )

        args = [
            "-i",
            video_path,
            "-i",
            escaped_logo,
            "-filter_complex",
            vf,
            "-c:a",
            "copy",
            output_path,
        ]
        result = run_ffmpeg(args)
        success = result["success"]
        if success:
            logger.info(f"Added logo to {output_path}")
        else:
            logger.error(f"Logo failed: {result.get('error')}")
        return success
    except Exception as e:
        logger.error(f"Logo error: {e}")
        return False


def adjust_volume(video_path: str, output_path: str, volume: float) -> bool:
    """Adjust video audio volume."""
    try:
        args = [
            "-i",
            video_path,
            "-filter:a",
            f"volume={volume/100}",
            "-c:v",
            "copy",
            output_path,
        ]
        result = run_ffmpeg(args)
        success = result["success"]
        if success:
            logger.info(f"Adjusted volume for {output_path}")
        else:
            logger.error(f"Volume adjust failed: {result.get('error')}")
        return success
    except Exception as e:
        logger.error(f"Volume adjust error: {e}")
        return False


def cut_video(video_path: str, output_path: str, start: float, end: float) -> bool:
    """Extract a segment from the video."""
    try:
        args = [
            "-i",
            video_path,
            "-ss",
            str(start),
            "-to",
            str(end),
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            output_path,
        ]
        result = run_ffmpeg(args)
        success = result["success"]
        if success:
            logger.info(f"Cut video from {start}s to {end}s -> {output_path}")
        else:
            logger.error(f"Cut failed: {result.get('error')}")
        return success
    except Exception as e:
        logger.error(f"Cut error: {e}")
        return False
