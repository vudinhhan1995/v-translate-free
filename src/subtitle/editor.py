#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Subtitle editor - edit, merge, filter subtitles
"""

import re
import logging
from typing import List, Optional
from src.subtitle.parser import SubtitleEntry

logger = logging.getLogger(__name__)


class SubtitleEditor:
    """Edit and manipulate subtitles"""
    
    def __init__(self):
        self.subtitles: List[SubtitleEntry] = []
    
    def load_srt(self, file_path: str) -> List[SubtitleEntry]:
        """Load SRT file"""
        from src.subtitle.parser import SubtitleParser
        parser = SubtitleParser()
        self.subtitles = parser.parse_srt(file_path)
        return self.subtitles
    
    def load_ass(self, file_path: str) -> List[SubtitleEntry]:
        """Load ASS file"""
        from src.subtitle.parser import SubtitleParser
        parser = SubtitleParser()
        self.subtitles = parser.parse_ass(file_path)
        return self.subtitles
    
    def save_srt(self, file_path: str):
        """Save current subtitles as SRT"""
        from src.subtitle.parser import SubtitleParser
        parser = SubtitleParser()
        parser.write_srt(self.subtitles, file_path)
    
    def save_ass(self, file_path: str, config: dict = None):
        """Save current subtitles as ASS"""
        from src.subtitle.parser import SubtitleParser
        parser = SubtitleParser()
        parser.write_ass(self.subtitles, file_path, config)
    
    def add_subtitle(self, subtitle: SubtitleEntry):
        """Add a new subtitle"""
        self.subtitles.append(subtitle)
        self._reindex()
    
    def delete_subtitle(self, index: int):
        """Delete subtitle at index"""
        if 0 <= index < len(self.subtitles):
            del self.subtitles[index]
            self._reindex()
    
    def edit_subtitle(self, index: int, text: str = None, start_time: float = None, end_time: float = None):
        """Edit subtitle at index"""
        if 0 <= index < len(self.subtitles):
            sub = self.subtitles[index]
            if text is not None:
                sub.text = text
            if start_time is not None:
                sub.start_time = start_time
            if end_time is not None:
                sub.end_time = end_time
    
    def merge_close_subtitles(self, threshold_ms: int = 50):
        """Merge subtitles that are close together"""
        if not self.subtitles:
            return
        
        threshold_s = threshold_ms / 1000.0
        merged = []
        
        for sub in self.subtitles:
            if merged and (sub.start_time - merged[-1].end_time) < threshold_s:
                # Merge with previous
                prev = merged[-1]
                prev.end_time = max(prev.end_time, sub.end_time)
                prev.text += " " + sub.text
            else:
                merged.append(sub)
        
        self.subtitles = merged
        self._reindex()
        logger.info(f"Merged to {len(self.subtitles)} subtitles")
    
    def apply_shift(self, shift_seconds: float):
        """Shift all subtitles by offset"""
        for sub in self.subtitles:
            sub.start_time += shift_seconds
            sub.end_time += shift_seconds
        logger.info(f"Applied shift of {shift_seconds}s")
    
    def apply_max_duration(self, max_duration: float):
        """Limit subtitle duration"""
        for sub in self.subtitles:
            if sub.duration() > max_duration:
                sub.end_time = sub.start_time + max_duration
        logger.info(f"Applied max duration of {max_duration}s")
    
    def filter_by_text(self, filter_func) -> List[SubtitleEntry]:
        """Filter subtitles by text content"""
        return [sub for sub in self.subtitles if filter_func(sub.text)]
    
    def filter_chinese_only(self) -> List[SubtitleEntry]:
        """Keep only subtitles with Chinese characters"""
        return self.filter_by_text(lambda t: any('\u4e00' <= c <= '\u9fff' for c in t))
    
    def filter_no_chinese(self) -> List[SubtitleEntry]:
        """Keep only subtitles without Chinese characters"""
        return self.filter_by_text(lambda t: not any('\u4e00' <= c <= '\u9fff' for c in t))
    
    def filter_short_latin(self, max_chars: int = 6) -> List[SubtitleEntry]:
        """Keep only short Latin subtitles"""
        return self.filter_by_text(lambda t: len(t) <= max_chars and all(c.isascii() for c in t if c.isalnum()))
    
    def preview_filter(self, filter_type: str, **kwargs) -> List[SubtitleEntry]:
        """Preview filter effect without modifying"""
        if filter_type == "chinese_only":
            return self.filter_chinese_only()
        elif filter_type == "no_chinese":
            return self.filter_no_chinese()
        elif filter_type == "short_latin":
            max_chars = kwargs.get('max_chars', 6)
            return self.filter_short_latin(max_chars)
        elif filter_type == "numbers":
            return self.filter_by_text(lambda t: any(c.isdigit() for c in t))
        return []
    
    def apply_filter(self, filter_type: str, **kwargs):
        """Apply filter and modify subtitles"""
        filtered = self.preview_filter(filter_type, **kwargs)
        if filter_type in ["chinese_only", "no_chinese", "numbers"]:
            self.subtitles = filtered
            self._reindex()
    
    def sort_and_reindex(self):
        """Sort subtitles by time and reindex"""
        self.subtitles.sort(key=lambda s: s.start_time)
        self._reindex()
    
    def reorder_subtitles(self, new_order: List[int]):
        """Reorder subtitles by new index list"""
        if len(new_order) != len(self.subtitles):
            return
        
        reordered = [self.subtitles[i] for i in new_order]
        self.subtitles = reordered
        self._reindex()
    
    def insert_subtitle(self, index: int, subtitle: SubtitleEntry):
        """Insert subtitle at position"""
        self.subtitles.insert(index, subtitle)
        self._reindex()
    
    def get_subtitles(self) -> List[SubtitleEntry]:
        """Get current subtitles"""
        return self.subtitles
    
    def set_subtitles(self, subtitles: List[SubtitleEntry]):
        """Set subtitles"""
        self.subtitles = subtitles
    
    def clear(self):
        """Clear all subtitles"""
        self.subtitles = []
    
    def _reindex(self):
        """Reindex subtitles"""
        for i, sub in enumerate(self.subtitles, 1):
            sub.index = i
    
    def calculate_duration_stats(self) -> dict:
        """Calculate subtitle statistics"""
        if not self.subtitles:
            return {}
        
        durations = [s.duration() for s in self.subtitles]
        return {
            'count': len(self.subtitles),
            'total_duration': sum(durations),
            'avg_duration': sum(durations) / len(durations),
            'min_duration': min(durations),
            'max_duration': max(durations),
            'total_gaps': sum(
                self.subtitles[i+1].start_time - self.subtitles[i].end_time
                for i in range(len(self.subtitles)-1)
                if self.subtitles[i+1].start_time > self.subtitles[i].end_time
            )
        }
    
    def find_similar_groups(self, similarity_threshold: float = 0.8) -> List[List[SubtitleEntry]]:
        """Find groups of similar subtitles"""
        groups = []
        used = set()
        
        for i, sub1 in enumerate(self.subtitles):
            if i in used:
                continue
            
            group = [sub1]
            used.add(i)
            
            for j, sub2 in enumerate(self.subtitles):
                if j in used:
                    continue
                
                similarity = self._calculate_similarity(sub1.text, sub2.text)
                if similarity >= similarity_threshold:
                    group.append(sub2)
                    used.add(j)
            
            if len(group) > 1:
                groups.append(group)
        
        return groups
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """Calculate text similarity (simple implementation)"""
        if not text1 or not text2:
            return 0.0
        
        # Simple word overlap
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = len(words1 & words2)
        union = len(words1 | words2)
        
        return intersection / union if union > 0 else 0.0
    
    def repair_malformed_srt(self):
        """Try to fix common SRT issues"""
        repaired = []
        
        for i, sub in enumerate(self.subtitles):
            # Fix overlapping
            if repaired and sub.start_time < repaired[-1].start_time:
                sub.start_time = repaired[-1].start_time + 0.1
            
            # Fix negative duration
            if sub.end_time <= sub.start_time:
                sub.end_time = sub.start_time + 2.0
            
            # Fix empty text
            if not sub.text.strip():
                continue
            
            repaired.append(sub)
        
        self.subtitles = repaired
        self._reindex()
        logger.info(f"Repaired SRT, {len(self.subtitles)} valid entries")
