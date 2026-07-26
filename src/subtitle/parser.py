#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Subtitle parser - handles SRT and ASS formats
"""

import re
import os
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any
from dataclasses import dataclass
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)


@dataclass
class SubtitleEntry:
    index: int
    start_time: float  # seconds
    end_time: float    # seconds
    start_text: str
    end_text: str
    text: str
    style: str = "Default"
    color: str = "#FFFFFF"
    outline_color: str = "#000000"
    bold: bool = False
    font_name: str = "Arial"
    font_size: int = 20
    x_pos: float = 0.0  # percentage
    y_pos: float = 0.0  # percentage
    
    def duration(self) -> float:
        return self.end_time - self.start_time
    
    def __repr__(self):
        return f"SubtitleEntry({self.index}, {self.start_time:.2f}s-{self.end_time:.2f}s, {self.text[:30]}...)"


class SubtitleParser:
    """Parse and write subtitle files (SRT, ASS)"""
    
    def __init__(self):
        self.subtitles: List[SubtitleEntry] = []
    
    def parse_srt(self, file_path: str) -> List[SubtitleEntry]:
        """Parse SRT file"""
        self.subtitles = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # SRT format: index, timestamp, text
            pattern = r'(\d+)\s*\n(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*\n(.*?)(?=\n\n|\Z)'
            matches = re.findall(pattern, content, re.DOTALL)
            
            for match in matches:
                index = int(match[0])
                start_h, start_m, start_s, start_ms = int(match[1]), int(match[2]), int(match[3]), int(match[4])
                end_h, end_m, end_s, end_ms = int(match[5]), int(match[6]), int(match[7]), int(match[8])
                text = match[9].strip().replace('\n', ' ')
                
                start_time = start_h * 3600 + start_m * 60 + start_s + start_ms / 1000.0
                end_time = end_h * 3600 + end_m * 60 + end_s + end_ms / 1000.0
                
                self.subtitles.append(SubtitleEntry(
                    index=index,
                    start_time=start_time,
                    end_time=end_time,
                    start_text=self._format_timestamp(start_h, start_m, start_s, start_ms),
                    end_text=self._format_timestamp(end_h, end_m, end_s, end_ms),
                    text=text
                ))
            
            logger.info(f"Parsed {len(self.subtitles)} SRT entries")
            return self.subtitles
            
        except Exception as e:
            logger.error(f"Failed to parse SRT: {e}")
            return []
    
    def parse_ass(self, file_path: str) -> List[SubtitleEntry]:
        """Parse ASS file"""
        self.subtitles = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Parse styles
            styles = {}
            style_section = re.search(r'\[Styles\](.*?)\[', content, re.DOTALL)
            if style_section:
                for line in style_section.group(1).strip().split('\n'):
                    if line.startswith('Style:'):
                        parts = line[6:].strip().split(',')
                        if len(parts) >= 21:
                            style_name = parts[0].strip()
                            styles[style_name] = {
                                'font_name': parts[1].strip(),
                                'font_size': int(parts[2].strip()) if parts[2].strip().isdigit() else 20,
                                'bold': parts[7].strip() == '-1',
                                'color': self._ass_color_to_hex(parts[3].strip()),
                                'outline_color': self._ass_color_to_hex(parts[4].strip()),
                            }
            
            # Parse events
            events_section = re.search(r'\[Events\](.*?)(?:\[|\Z)', content, re.DOTALL)
            if events_section:
                for i, line in enumerate(events_section.group(1).strip().split('\n')):
                    if line.startswith('Dialogue:'):
                        parts = line[9:].strip().split(',', 9)
                        if len(parts) >= 10:
                            # Timing
                            start = self._parse_ass_timestamp(parts[1].strip())
                            end = self._parse_ass_timestamp(parts[2].strip())
                            
                            # Style
                            style = parts[3].strip()
                            style_data = styles.get(style, {})
                            
                            # Text (remove override tags for now)
                            text = parts[9].strip()
                            text = re.sub(r'\{[^}]*\}', '', text)
                            
                            self.subtitles.append(SubtitleEntry(
                                index=i + 1,
                                start_time=start,
                                end_time=end,
                                start_text=parts[1].strip(),
                                end_text=parts[2].strip(),
                                text=text,
                                style=style,
                                color=style_data.get('color', '#FFFFFF'),
                                outline_color=style_data.get('outline_color', '#000000'),
                                bold=style_data.get('bold', False),
                                font_name=style_data.get('font_name', 'Arial'),
                                font_size=style_data.get('font_size', 20)
                            ))
            
            logger.info(f"Parsed {len(self.subtitles)} ASS entries")
            return self.subtitles
            
        except Exception as e:
            logger.error(f"Failed to parse ASS: {e}")
            return []
    
    def write_srt(self, subtitles: List[SubtitleEntry], output_path: str):
        """Write SRT file"""
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                for i, sub in enumerate(subtitles, 1):
                    f.write(f"{i}\n")
                    f.write(f"{self._format_timestamp_from_seconds(sub.start_time)} --> {self._format_timestamp_from_seconds(sub.end_time)}\n")
                    f.write(f"{sub.text}\n\n")
            
            logger.info(f"Wrote {len(subtitles)} entries to {output_path}")
        except Exception as e:
            logger.error(f"Failed to write SRT: {e}")
    
    def write_ass(self, subtitles: List[SubtitleEntry], output_path: str, config: Dict = None):
        """Write ASS file with styling"""
        try:
            config = config or {}
            
            ass_header = """\
[Script Info]
Title: V-Translate Generated
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,20,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,2,0,2,10,10,10,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
            
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(ass_header)
                
                for sub in subtitles:
                    start = self._format_timestamp_from_seconds(sub.start_time)
                    end = self._format_timestamp_from_seconds(sub.end_time)
                    
                    # Build ASS text with overrides
                    text = sub.text
                    if sub.bold:
                        text = f"{{\\b1}}{text}{{\\b0}}"
                    
                    f.write(f"Dialogue: 0,{start},{end},{sub.style},,0,0,0,,{text}\n")
            
            logger.info(f"Wrote {len(subtitles)} entries to {output_path}")
        except Exception as e:
            logger.error(f"Failed to write ASS: {e}")
    
    def _format_timestamp(self, h: int, m: int, s: int, ms: int) -> str:
        """Format timestamp for SRT"""
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    
    def _format_timestamp_from_seconds(self, seconds: float) -> str:
        """Convert seconds to SRT timestamp"""
        td = timedelta(seconds=seconds)
        h = td.seconds // 3600
        m = (td.seconds % 3600) // 60
        s = td.seconds % 60
        ms = int(td.microseconds / 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    
    def _parse_ass_timestamp(self, ts: str) -> float:
        """Parse ASS timestamp to seconds"""
        parts = ts.split(':')
        if len(parts) == 3:
            h = int(parts[0])
            m = int(parts[1])
            s = float(parts[2])
            return h * 3600 + m * 60 + s
        return 0.0
    
    def _ass_color_to_hex(self, ass_color: str) -> str:
        """Convert ASS color to hex"""
        # ASS format: &HBBGGRR or &HAABBGGRR
        if not ass_color:
            return "#FFFFFF"
        
        # Remove &H prefix
        color = ass_color.replace('&H', '').replace('&', '')
        
        # Pad to 8 chars
        color = color.zfill(8)
        
        # Extract RGB (ASS is BGR)
        if len(color) >= 6:
            r = color[-2:]
            g = color[-4:-2]
            b = color[-6:-4]
            return f"#{r}{g}{b}"
        return "#FFFFFF"
    
    def get_subtitles(self) -> List[SubtitleEntry]:
        """Get current subtitles"""
        return self.subtitles
    
    def set_subtitles(self, subtitles: List[SubtitleEntry]):
        """Set current subtitles"""
        self.subtitles = subtitles
