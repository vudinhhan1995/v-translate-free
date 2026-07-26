#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
V-Translate Reimplementation
Bản viết lại lại phần mềm V-Translate bằng Python thuần
Không cần license key, không cần kích hoạt
"""

import customtkinter as ctk
from tkinter import filedialog, messagebox
import json
import os
import sys
import threading
import queue
from pathlib import Path
from typing import Optional, List, Dict, Any
import logging

# Import our modules
from src.config import Config
from src.subtitle.parser import SubtitleParser
from src.subtitle.editor import SubtitleEditor
from src.translation.gemini_service import GeminiTranslationService
from src.video.downloader import VideoDownloader
from src.video.pipeline import VideoPipeline
from src.asr.capcut_service import CapCutASRService
from src.dubbing.tts_service import create_tts_service
from src.ocr.ocr_service import OCRService
from src.ui.main_window import MainWindow

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('v_translate.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class VTranslateApp:
    """Main application class"""
    
    def __init__(self):
        self.config = Config()
        self.subtitle_parser = SubtitleParser()
        self.subtitle_editor = SubtitleEditor()
        self.translation_service = GeminiTranslationService(self.config)
        self.video_downloader = VideoDownloader(self.config)
        self.video_pipeline = VideoPipeline(self.config.pipeline)
        self.asr_service = CapCutASRService(self.config)
        self.tts_service = create_tts_service(self.config.dubbing.dubbing_tts_provider, self.config)
        self.ocr_service = OCRService()
        
        self.current_subtitles = []
        self.message_queue = queue.Queue()
        
        self._setup_ui()
        self._start_message_processor()
    
    def _setup_ui(self):
        """Setup the main UI"""
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        
        self.root = ctk.CTk()
        self.root.title("V-Translate Reimplementation")
        self.root.geometry("1400x900")
        
        # Main window with tabs
        self.main_window = MainWindow(
            self.root,
            self.config,
            self.subtitle_editor,
            self.translation_service,
            self.video_downloader,
            self.message_queue,
            asr_service=self.asr_service,
            video_pipeline=self.video_pipeline,
            tts_service=self.tts_service,
            ocr_service=self.ocr_service
        )
        
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)
    
    def _start_message_processor(self):
        """Process messages from worker threads"""
        def process():
            while True:
                try:
                    msg_type, data = self.message_queue.get(timeout=0.1)
                    if msg_type == "log":
                        logger.info(data)
                    elif msg_type == "error":
                        logger.error(data)
                    elif msg_type == "progress":
                        self.main_window.update_progress(data)
                    elif msg_type == "complete":
                        self.main_window.on_task_complete(data)
                    elif msg_type == "subtitle_loaded":
                        self.current_subtitles = data
                        self.main_window.display_subtitles(data)
                except queue.Empty:
                    continue
                except Exception as e:
                    logger.error(f"Message processor error: {e}")
        
        thread = threading.Thread(target=process, daemon=True)
        thread.start()
    
    def _on_closing(self):
        """Handle window close"""
        if messagebox.askokcancel("Thoát", "Bạn có chắc muốn thoát?"):
            self.config.save()
            self.root.destroy()
    
    def run(self):
        """Run the application"""
        logger.info("Starting V-Translate Reimplementation...")
        self.root.mainloop()


def main():
    """Entry point"""
    # Check for required directories
    os.makedirs("output", exist_ok=True)
    os.makedirs("temp", exist_ok=True)
    os.makedirs("cache", exist_ok=True)
    
    app = VTranslateApp()
    app.run()


if __name__ == "__main__":
    main()
