#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Configuration management
"""

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional
from dataclasses import dataclass, field, asdict
import copy
import logging

logger = logging.getLogger(__name__)

@dataclass
class SubtitleConfig:
    srt_input_path: str = ""
    max_inserts: int = 5
    min_gap_duration: float = 2.0
    analysis_insert_regions: list = field(default_factory=list)
    analysis_use_insert_regions: bool = False
    analysis_auto_insert_enabled: bool = False
    analysis_auto_insert_text_index: int = 0
    analysis_region_minutes: float = 5.0
    filter_special_chars: bool = True
    merge_threshold_ms: int = 50

@dataclass
class APIConfig:
    google_ai_api_key: str = ""
    api_key_profiles: Dict[str, str] = field(default_factory=lambda: {"Mặc định": ""})
    current_api_profile: str = "Mặc định"
    auto_switch_api_profile_on_quota: bool = False
    auto_rotate_flash_models_subtitle_extraction: bool = True
    auto_rotate_flash_models_context_aware: bool = True
    auto_rotate_flash_models_list: list = field(default_factory=list)
    gemini_model: str = "models/gemini-2.5-flash"
    gemini_models_list: list = field(default_factory=list)
    gemini_thinking_level: str = "default"
    model_test_status: Dict[str, Any] = field(default_factory=dict)

@dataclass
class PipelineConfig:
    pipeline_process_start_seconds: float = 0.0
    pipeline_process_end_seconds: float = 0.0
    pipeline_cut_ranges: list = field(default_factory=list)
    pipeline_original_volume: float = 25.0
    pipeline_dub_volume: float = 100.0
    pipeline_output_resolution: str = "Gốc"
    pipeline_render_device: str = "Tự động"
    pipeline_stop_after_stage: int = 1
    pipeline_blur_enabled: bool = False
    pipeline_blur_mode: str = "selected"
    pipeline_blur_x_pct: float = 8.0
    pipeline_blur_y_pct: float = 76.0
    pipeline_blur_w_pct: float = 84.0
    pipeline_blur_h_pct: float = 16.0
    pipeline_blur_strength: float = 12.0
    pipeline_logo_enabled: bool = False
    pipeline_logos: list = field(default_factory=list)
    pipeline_logo_path: str = ""
    pipeline_logo_x_pct: float = 78.0
    pipeline_logo_y_pct: float = 5.0
    pipeline_logo_w_pct: float = 14.0
    pipeline_logo_h_pct: float = 8.0
    pipeline_logo_opacity: float = 100.0
    pipeline_subtitle_font_name: str = "Cambria"
    pipeline_subtitle_font_path: str = ""
    pipeline_subtitle_font_size: int = 76
    pipeline_subtitle_color: str = "#FFFFFF"
    pipeline_subtitle_outline_color: str = "#000000"
    pipeline_subtitle_outline_width: float = 5.8
    pipeline_subtitle_bold: bool = True
    pipeline_subtitle_scale_x: float = 94.0
    pipeline_subtitle_scale_y: float = 104.0
    pipeline_subtitle_shadow_depth: float = 2.6
    pipeline_subtitle_glow_enabled: bool = True
    pipeline_subtitle_glow_color: str = "#4A2133"
    pipeline_subtitle_glow_outline_width: float = 9.5
    pipeline_subtitle_glow_blur: float = 3.2
    pipeline_subtitle_glow_opacity: float = 60.0
    pipeline_subtitle_background_enabled: bool = False
    pipeline_subtitle_background_color: str = "#000000"
    pipeline_subtitle_background_opacity: float = 55.0
    pipeline_subtitle_placement_mode: str = "above"
    pipeline_subtitle_box_x_pct: float = 0.0
    pipeline_subtitle_box_y_pct: float = 73.94
    pipeline_subtitle_box_w_pct: float = 100.0
    pipeline_subtitle_box_h_pct: float = 16.0

@dataclass
class DubbingConfig:
    dubbing_input_mode: str = "srt"
    dubbing_srt_path: str = ""
    dubbing_txt_path: str = ""
    dubbing_output_folder: str = ""
    dubbing_tts_provider: str = "Edge TTS"
    dubbing_voice: str = "vi-VN-HoaiMyNeural"
    dubbing_voice_list: list = field(default_factory=list)
    dubbing_voice_language_filter: str = "vi"
    dubbing_voice_locale_filter: str = "vi-VN"
    dubbing_voice_list_updated_at: str = ""
    dubbing_rate: str = "+0%"
    dubbing_pitch: str = "+0Hz"
    dubbing_volume: str = "+0%"
    dubbing_zalo_quality: str = "0"
    dubbing_output_format: str = "WAV"
    dubbing_concurrency: int = 0
    dubbing_use_cache: bool = True
    dubbing_txt_chunk_chars: int = 1800
    dubbing_txt_gap_ms: int = 150
    dubbing_batch_enabled: bool = False
    dubbing_batch_srt_folder: str = ""
    dubbing_batch_settings_mode: str = "common"
    dubbing_batch_overrides: dict = field(default_factory=dict)
    context_auto_dub_enabled: bool = False
    dubbing_vbee_api_url: str = "https://vbee.vn/api/v1/tts"
    dubbing_vbee_voice_api_url: str = "https://api.vbee.vn/v1/voices"
    dubbing_vbee_app_id: str = ""
    dubbing_vbee_token: str = ""
    dubbing_vbee_bitrate: str = "128"
    dubbing_vbee_audio_type: str = "mp3"
    dubbing_vbee_voice_list: list = field(default_factory=list)


class Config:
    """Main configuration manager"""
    
    def __init__(self, config_path: str = "subtitle_config.json"):
        self.config_path = config_path
        self.subtitle = SubtitleConfig()
        self.api = APIConfig()
        self.pipeline = PipelineConfig()
        self.dubbing = DubbingConfig()
        self.vse_auto_profile: bool = True
        self.vse_profile: str = "directml"
        
        self._load()
    
    def _load(self):
        """Load config from file"""
        if not os.path.exists(self.config_path):
            logger.info(f"Config file not found, using defaults")
            return
        
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Update subtitle config
            for key, value in data.items():
                if hasattr(self.subtitle, key):
                    setattr(self.subtitle, key, value)
                elif hasattr(self.api, key):
                    setattr(self.api, key, value)
                elif hasattr(self.pipeline, key):
                    setattr(self.pipeline, key, value)
                elif hasattr(self.dubbing, key):
                    setattr(self.dubbing, key, value)
                elif hasattr(self, key):
                    setattr(self, key, value)
            
            logger.info(f"Config loaded from {self.config_path}")
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
    
    def save(self):
        """Save config to file"""
        try:
            data = {}
            
            # Merge all configs
            for key, value in asdict(self.subtitle).items():
                data[key] = value
            for key, value in asdict(self.api).items():
                data[key] = value
            for key, value in asdict(self.pipeline).items():
                data[key] = value
            for key, value in asdict(self.dubbing).items():
                data[key] = value
            data['vse_auto_profile'] = self.vse_auto_profile
            data['vse_profile'] = self.vse_profile
            
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Config saved to {self.config_path}")
        except Exception as e:
            logger.error(f"Failed to save config: {e}")
    
    def get(self, key: str, default=None):
        """Get config value by key"""
        if hasattr(self.subtitle, key):
            return getattr(self.subtitle, key)
        elif hasattr(self.api, key):
            return getattr(self.api, key)
        elif hasattr(self.pipeline, key):
            return getattr(self.pipeline, key)
        elif hasattr(self.dubbing, key):
            return getattr(self.dubbing, key)
        elif hasattr(self, key):
            return getattr(self, key)
        return default
    
    def set(self, key: str, value: Any):
        """Set config value by key"""
        if hasattr(self.subtitle, key):
            setattr(self.subtitle, key, value)
        elif hasattr(self.api, key):
            setattr(self.api, key, value)
        elif hasattr(self.pipeline, key):
            setattr(self.pipeline, key, value)
        elif hasattr(self.dubbing, key):
            setattr(self.dubbing, key, value)
        elif hasattr(self, key):
            setattr(self, key, value)
