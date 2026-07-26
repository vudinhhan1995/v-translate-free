#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video processing pipeline
"""

import os
import time
import threading
import logging
import subprocess
from typing import List, Dict, Any, Optional
from pathlib import Path

from src.config import PipelineConfig
from src.utils.ffmpeg_utils import (
    find_ffprobe,
    burn_subtitles,
    add_blur_region,
    add_logo,
    adjust_volume,
    run_ffmpeg,
)

logger = logging.getLogger(__name__)


class VideoPipeline:
    """Main video processing pipeline."""

    def __init__(self, config: PipelineConfig):
        self.config = config

    def process(self, video_path: str, subtitle_path: str = None,
                dub_audio_path: str = None, progress_callback=None) -> dict:
        """
        Execute the full video processing pipeline.

        Args:
            video_path: Source video file path
            subtitle_path: Optional subtitle file path (SRT/ASS)
            dub_audio_path: Optional dub audio file path (mp3/wav/etc)
            progress_callback: Optional callable(dict) invoked with
                {'stage': str, 'progress': float, 'status': str}

        Returns:
            dict with keys: success, output_path, error, stages_completed
        """
        result = {
            "success": False,
            "output_path": None,
            "error": None,
            "stages_completed": [],
        }

        if not os.path.exists(video_path):
            logger.error(f"Video file not found: {video_path}")
            result["error"] = f"Video file not found: {video_path}"
            return result

        if subtitle_path and not os.path.exists(subtitle_path):
            logger.warning(f"Subtitle file not found: {subtitle_path}, skipping subtitle stage")
            subtitle_path = None

        if dub_audio_path and not os.path.exists(dub_audio_path):
            logger.warning(f"Dub audio file not found: {dub_audio_path}, skipping dub stage")
            dub_audio_path = None

        def _run():
            try:
                success, out_path, error, stages = self._run_pipeline(
                    video_path, subtitle_path, dub_audio_path, progress_callback
                )
                result["success"] = success
                result["output_path"] = out_path
                result["error"] = error
                result["stages_completed"] = stages
            except Exception as e:
                logger.error(f"Pipeline error: {e}")
                result["error"] = str(e)

        thread = threading.Thread(target=_run, daemon=True)
        thread.start()
        thread.join()
        return result

    def _run_pipeline(self, video_path: str, subtitle_path: str,
                      dub_audio_path: str, progress_callback) -> tuple:
        stages_completed = []
        current = Path(video_path)
        error = None
        dub_applied = False

        try:
            mtime = current.stat().st_mtime
        except Exception:
            mtime = time.time()

        temp_root = Path("temp") / f"pipeline_{int(mtime)}"
        temp_root.mkdir(parents=True, exist_ok=True)

        stop_after = getattr(self.config, "pipeline_stop_after_stage", -1)
        if stop_after < 0:
            stop_after = 999
        stage_index = 0

        def _cb(stage: str, progress: float):
            if progress_callback:
                try:
                    progress_callback({
                        "stage": stage,
                        "progress": progress,
                        "status": stage,
                    })
                except Exception:
                    pass

        # Stage: cut
        if not error and self.config.pipeline_cut_ranges and stage_index < stop_after:
            _cb("cut", 0.05)
            out_path = temp_root / f"stage{stage_index}_cut.mp4"
            ok = self._apply_cuts(str(current), str(out_path))
            if ok and out_path.exists():
                current = out_path
                stages_completed.append("cut")
            else:
                error = "cut stage failed"
            _cb("cut", 1.0)
        stage_index += 1

        # Stage: blur
        if not error and getattr(self.config, "pipeline_blur_enabled", False) and stage_index < stop_after:
            _cb("blur", 0.15)
            out_path = temp_root / f"stage{stage_index}_blur.mp4"
            ok = self._apply_blur(str(current), str(out_path))
            if ok and out_path.exists():
                current = out_path
                stages_completed.append("blur")
            else:
                error = "blur stage failed"
            _cb("blur", 1.0)
        stage_index += 1

        # Stage: logo
        if not error and getattr(self.config, "pipeline_logo_enabled", False) and stage_index < stop_after:
            _cb("logo", 0.25)
            out_path = temp_root / f"stage{stage_index}_logo.mp4"
            ok = self._apply_logo(str(current), str(out_path))
            if ok and out_path.exists():
                current = out_path
                stages_completed.append("logo")
            else:
                error = "logo stage failed"
            _cb("logo", 1.0)
        stage_index += 1

        # Stage: dub
        if not error and dub_audio_path and stage_index < stop_after:
            _cb("dub", 0.35)
            out_path = temp_root / f"stage{stage_index}_dub.mp4"
            ok = self._apply_dubbing(str(current), dub_audio_path, str(out_path))
            if ok and out_path.exists():
                current = out_path
                dub_applied = True
                stages_completed.append("dub")
            else:
                error = "dub stage failed"
            _cb("dub", 1.0)
        stage_index += 1

        # Stage: subtitle
        if not error and subtitle_path and stage_index < stop_after:
            _cb("subtitle", 0.55)
            out_path = temp_root / f"stage{stage_index}_subtitle.mp4"
            ok = self._apply_subtitles(str(current), subtitle_path, str(out_path))
            if ok and out_path.exists():
                current = out_path
                stages_completed.append("subtitle")
            else:
                error = "subtitle stage failed"
            _cb("subtitle", 1.0)
        stage_index += 1

        # Stage: final
        if not error and stage_index < stop_after:
            _cb("final", 0.8)
            final_path = self._finalize(str(current), temp_root, stage_index, dub_applied)
            if final_path and Path(final_path).exists():
                current = Path(final_path)
            stages_completed.append("final")
            _cb("final", 1.0)

        success = not bool(error)
        logger.info(f"Pipeline finished stages={stages_completed} output={current}")
        return success, str(current), error, stages_completed

    def _apply_cuts(self, video_path: str, output_path: str) -> bool:
        """Apply cut ranges by filtering segments to keep."""
        ranges = self.config.pipeline_cut_ranges
        if not ranges:
            return False

        v_parts = []
        a_parts = []
        for start, end in ranges:
            s = float(start)
            e = float(end)
            v_parts.append(f"between(t,{s:.3f},{e:.3f})")
            a_parts.append(f"between(t,{s:.3f},{e:.3f})")

        v_expr = "+".join(v_parts)
        a_expr = "+".join(a_parts)

        has_audio = self._has_audio_stream(video_path)
        parts = [f"[0:v]select='{v_expr}',setpts=N/FRAME_RATE/TB[outv]"]
        if has_audio:
            parts.append(f"[0:a]aselect='{a_expr}',asetpts=N/SR/TB[outa]")
            map_args = ["-map", "[outv]", "-map", "[outa]"]
        else:
            map_args = ["-map", "[outv]"]

        filter_complex = ";".join(parts)
        args = [
            "-i", video_path,
            "-filter_complex", filter_complex,
        ] + map_args + [
            "-c:v", "libx264",
            "-c:a", "aac",
            output_path,
        ]
        result = run_ffmpeg(args)
        if result["success"]:
            logger.info(f"Applied cut ranges -> {output_path}")
            return True
        logger.error(f"Cut stage failed: {result.get('error')}")
        return False

    def _apply_blur(self, video_path: str, output_path: str) -> bool:
        """Apply blur region."""
        if not getattr(self.config, "pipeline_blur_enabled", False):
            return False

        success = add_blur_region(
            video_path,
            output_path,
            self.config.pipeline_blur_x_pct,
            self.config.pipeline_blur_y_pct,
            self.config.pipeline_blur_w_pct,
            self.config.pipeline_blur_h_pct,
            int(self.config.pipeline_blur_strength),
        )
        return success

    def _apply_logo(self, video_path: str, output_path: str) -> bool:
        """Apply logo overlay(s)."""
        logos = getattr(self.config, "pipeline_logos", [])
        logo_path = getattr(self.config, "pipeline_logo_path", "")

        if not logos and not logo_path:
            return False
        if not logos and logo_path:
            logos = [{"path": logo_path}]

        out_dir = Path(output_path).parent
        out_dir.mkdir(parents=True, exist_ok=True)

        current = Path(video_path)
        for idx, logo in enumerate(logos):
            path = logo.get("path", logo_path)
            if not path or not Path(path).exists():
                return False
            is_last = (idx == len(logos) - 1)
            target = str(Path(output_path)) if is_last else str(out_dir / f"logo_{idx}_{Path(output_path).name}")
            success = add_logo(
                str(current),
                path,
                target,
                logo.get("x_pct", self.config.pipeline_logo_x_pct),
                logo.get("y_pct", self.config.pipeline_logo_y_pct),
                logo.get("w_pct", self.config.pipeline_logo_w_pct),
                logo.get("h_pct", self.config.pipeline_logo_h_pct),
                logo.get("opacity", self.config.pipeline_logo_opacity),
            )
            if not success:
                logger.warning(f"Logo stage {idx} failed")
                return False
            current = Path(target)

        return True

    def _apply_subtitles(self, video_path: str, subtitle_path: str, output_path: str) -> bool:
        """Burn subtitles with pipeline style settings."""
        style = {
            "font_name": self.config.pipeline_subtitle_font_name,
            "font_size": self.config.pipeline_subtitle_font_size,
            "color": self.config.pipeline_subtitle_color,
            "outline_color": self.config.pipeline_subtitle_outline_color,
            "bold": self.config.pipeline_subtitle_bold,
            "scale_x": self.config.pipeline_subtitle_scale_x,
            "scale_y": self.config.pipeline_subtitle_scale_y,
            "shadow_depth": self.config.pipeline_subtitle_shadow_depth,
            "outline_width": self.config.pipeline_subtitle_outline_width,
        }
        if self.config.pipeline_subtitle_font_path:
            style["font_path"] = self.config.pipeline_subtitle_font_path

        return burn_subtitles(video_path, subtitle_path, output_path, style)

    def _apply_dubbing(self, video_path: str, audio_path: str, output_path: str) -> bool:
        """Merge dub audio into video, mixing original and dub tracks."""
        orig_vol = self.config.pipeline_original_volume / 100.0
        dub_vol = self.config.pipeline_dub_volume / 100.0

        has_audio = self._has_audio_stream(video_path)

        if has_audio:
            filter_complex = (
                f"[0:a]volume={orig_vol}[a0];"
                f"[1:a]volume={dub_vol}[a1];"
                f"[a0][a1]amix=inputs=2:duration=first:dropout_transition=2[aout]"
            )
            map_args = ["-map", "0:v:0", "-map", "[aout]"]
        else:
            filter_complex = f"[1:a]volume={dub_vol}[aout]"
            map_args = ["-map", "0:v:0", "-map", "[aout]"]

        args = [
            "-i", video_path,
            "-i", audio_path,
            "-filter_complex", filter_complex,
        ] + map_args + [
            "-c:v", "libx264",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            output_path,
        ]
        result = run_ffmpeg(args)
        if result["success"]:
            logger.info(f"Applied dubbing -> {output_path}")
            return True
        logger.error(f"Dub stage failed: {result.get('error')}")
        return False

    def _finalize(self, video_path: str, temp_root: Path, stage_idx: int,
                  dub_applied: bool) -> str:
        """Apply final adjustments (volume, resolution)."""
        output_path = video_path

        if not dub_applied:
            orig_vol = getattr(self.config, "pipeline_original_volume", 100)
            if orig_vol != 100:
                adjusted = temp_root / f"stage{stage_idx}_volume.mp4"
                if adjust_volume(video_path, str(adjusted), orig_vol):
                    output_path = str(adjusted)

        res = getattr(self.config, "pipeline_output_resolution", "Gốc")
        if res and res != "Gốc":
            scaled = temp_root / f"stage{stage_idx}_scaled.mp4"
            scale_map = {
                "1080p": "1920:-2",
                "720p": "1280:-2",
                "480p": "854:-2",
                "360p": "640:-2",
            }
            scale_expr = scale_map.get(res)
            if scale_expr:
                args = [
                    "-i", output_path,
                    "-vf", f"scale={scale_expr}",
                    "-c:a", "copy",
                    str(scaled),
                ]
                result = run_ffmpeg(args)
                if result["success"]:
                    output_path = str(scaled)

        return output_path

    def _has_audio_stream(self, video_path: str) -> bool:
        """Check if video has an audio stream."""
        try:
            cmd = [
                find_ffprobe(),
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type",
                "-of",
                "default=noprint_wrappers=1",
                video_path,
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return "audio" in result.stdout.lower()
        except Exception:
            return True

    def _build_ffmpeg_filter(self, config: PipelineConfig = None) -> str:
        """
        Build a complex filter string from pipeline config.

        Intended for use with -filter_complex when a single-pass
        combined filter is desired.

        Note: Logo overlay requires a second input and is not included here.
        """
        cfg = config or self.config
        v_parts = []
        a_parts = []

        ranges = getattr(cfg, "pipeline_cut_ranges", [])
        if ranges:
            v_expr = "+".join([f"between(t,{s:.3f},{e:.3f})" for s, e in ranges])
            a_expr = v_expr
            v_parts.append(f"select='{v_expr}',setpts=N/FRAME_RATE/TB")
            a_parts.append(f"aselect='{a_expr}',asetpts=N/SR/TB")

        if getattr(cfg, "pipeline_blur_enabled", False):
            x = cfg.pipeline_blur_x_pct
            y = cfg.pipeline_blur_y_pct
            w = cfg.pipeline_blur_w_pct
            h = cfg.pipeline_blur_h_pct
            s = int(cfg.pipeline_blur_strength)
            v_parts.append(
                f"crop=iw*{w}/100:ih*{h}/100:iw*{x}/100:ih*{y}/100,boxblur={s}"
            )

        orig_vol = getattr(cfg, "pipeline_original_volume", 100)
        if orig_vol != 100:
            a_parts.append(f"volume={orig_vol/100}")

        v_filter = "[0:v]" + ",".join(v_parts) + "[outv]" if v_parts else ""
        a_filter = "[0:a]" + ",".join(a_parts) + "[outa]" if a_parts else ""

        combined = ";".join(filter(None, [v_filter, a_filter]))
        logger.debug(f"Built ffmpeg filter: {combined}")
        return combined
