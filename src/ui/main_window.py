#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Main Window UI
"""

import customtkinter as ctk
from tkinter import filedialog, messagebox
from typing import Optional, List
import threading
import logging
import os
import queue

logger = logging.getLogger(__name__)


class MainWindow:
    """Main application window with tabs"""
    
    def __init__(self, root, config, subtitle_editor, translation_service, 
                 video_downloader, message_queue, asr_service=None, video_pipeline=None,
                 tts_service=None, ocr_service=None):
        self.root = root
        self.config = config
        self.subtitle_editor = subtitle_editor
        self.translation_service = translation_service
        self.video_downloader = video_downloader
        self.message_queue = message_queue
        self.asr_service = asr_service
        self.video_pipeline = video_pipeline
        self.tts_service = tts_service
        self.ocr_service = ocr_service
        
        self.current_subtitles: List = []
        self.is_processing = False
        
        self._setup_ui()
    
    def _setup_ui(self):
        """Setup UI components"""
        # Main container
        self.grid = ctk.CTkFrame(self.root)
        self.grid.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Grid layout
        self.grid.grid_columnconfigure(1, weight=1)
        self.grid.grid_rowconfigure(0, weight=1)
        
        # Sidebar
        self._setup_sidebar()
        
        # Main content area with tabs
        self._setup_tabs()
        
        # Status bar
        self._setup_statusbar()
    
    def _setup_sidebar(self):
        """Setup sidebar"""
        self.sidebar = ctk.CTkFrame(self.grid, width=250, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        
        # Logo/Title
        self.logo_label = ctk.CTkLabel(
            self.sidebar,
            text="V-Translate",
            font=ctk.CTkFont(size=24, weight="bold")
        )
        self.logo_label.pack(pady=(20, 10))
        
        self.subtitle = ctk.CTkLabel(
            self.sidebar,
            text="Phiên bản reimplementation",
            font=ctk.CTkFont(size=10)
        )
        self.subtitle.pack(pady=(0, 20))
        
        # Navigation buttons
        self.nav_buttons = []
        
        nav_items = [
            ("Editor", "Editor"),
            ("ASR", "ASR"),
            ("Dubbing", "Dubbing"),
            ("Video", "Video Pipeline"),
            ("Download", "Download"),
            ("Analysis", "Analysis"),
            ("API Settings", "API Settings"),
            ("Liên hệ", "Contact"),
        ]
        
        for name, tab_name in nav_items:
            btn = ctk.CTkButton(
                self.sidebar,
                text=name,
                font=ctk.CTkFont(size=14),
                anchor="w",
                command=lambda n=tab_name: self._select_tab(n)
            )
            btn.pack(pady=5, padx=10, fill="x")
            self.nav_buttons.append(btn)
        
        # Spacer
        self.sidebar.grid_rowconfigure(10, weight=1)
        
        # Settings button at bottom
        self.settings_btn = ctk.CTkButton(
            self.sidebar,
            text="Settings",
            command=self._open_settings
        )
        self.settings_btn.pack(pady=10, padx=10, fill="x")
    
    def _setup_tabs(self):
        """Setup tab view"""
        self.tab_view = ctk.CTkTabview(self.grid)
        self.tab_view.grid(row=0, column=1, sticky="nsew")
        
        # Create tabs
        self.tab_editor = self.tab_view.add("Editor")
        self.tab_asr = self.tab_view.add("ASR")
        self.tab_dubbing = self.tab_view.add("Dubbing")
        self.tab_video = self.tab_view.add("Video Pipeline")
        self.tab_download = self.tab_view.add("Download")
        self.tab_analysis = self.tab_view.add("Analysis")
        self.tab_ocr = self.tab_view.add("OCR")
        self.tab_api = self.tab_view.add("API Settings")
        self.tab_contact = self.tab_view.add("Contact")
        
        # Setup each tab
        self._setup_editor_tab()
        self._setup_asr_tab()
        self._setup_dubbing_tab()
        self._setup_video_tab()
        self._setup_download_tab()
        self._setup_analysis_tab()
        self._setup_ocr_tab()
        self._setup_api_tab()
        self._setup_contact_tab()
    
    def _setup_editor_tab(self):
        """Setup Editor tab"""
        # File selection frame
        file_frame = ctk.CTkFrame(self.tab_editor)
        file_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(file_frame, text="File phụ đề:").pack(side="left", padx=5)
        self.file_entry = ctk.CTkEntry(file_frame, placeholder_text="Chọn file SRT/ASS...")
        self.file_entry.pack(side="left", fill="x", expand=True, padx=5)
        
        ctk.CTkButton(
            file_frame,
            text="Chọn file",
            command=self._select_file
        ).pack(side="right", padx=5)
        
        ctk.CTkButton(
            file_frame,
            text="Lưu SRT",
            command=self._save_srt
        ).pack(side="right", padx=5)
        
        # Subtitle list
        list_frame = ctk.CTkFrame(self.tab_editor)
        list_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        ctk.CTkLabel(list_frame, text="Danh sách phụ đề:").pack(anchor="w", padx=5, pady=5)
        
        self.subtitle_listbox = ctk.CTkTextbox(list_frame, wrap="word")
        self.subtitle_listbox.pack(fill="both", expand=True, padx=5, pady=5)
        
        # Edit frame
        edit_frame = ctk.CTkFrame(self.tab_editor)
        edit_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(edit_frame, text="Chỉnh sửa:").pack(anchor="w", padx=5, pady=5)
        
        self.edit_text = ctk.CTkTextbox(edit_frame, height=100)
        self.edit_text.pack(fill="x", padx=5, pady=5)
        
        btn_frame = ctk.CTkFrame(edit_frame)
        btn_frame.pack(fill="x", padx=5, pady=5)
        
        ctk.CTkButton(
            btn_frame,
            text="Cập nhật",
            command=self._update_subtitle
        ).pack(side="left", padx=5)
        
        ctk.CTkButton(
            btn_frame,
            text="Xóa",
            command=self._delete_subtitle
        ).pack(side="right", padx=5)
    
    def _setup_asr_tab(self):
        """Setup ASR tab"""
        # File selection
        file_frame = ctk.CTkFrame(self.tab_asr)
        file_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(file_frame, text="File video/audio:").pack(side="left", padx=5)
        self.asr_file_entry = ctk.CTkEntry(file_frame, placeholder_text="Chọn file video/audio...")
        self.asr_file_entry.pack(side="left", fill="x", expand=True, padx=5)
        
        ctk.CTkButton(
            file_frame,
            text="Chọn file",
            command=self._select_asr_file
        ).pack(side="right", padx=5)
        
        # Language selection
        lang_frame = ctk.CTkFrame(self.tab_asr)
        lang_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(lang_frame, text="Ngôn ngữ:").pack(side="left", padx=5)
        self.asr_lang = ctk.CTkOptionMenu(
            lang_frame,
            values=["vi", "en", "zh", "ja", "ko", "auto"]
        )
        self.asr_lang.set("vi")
        self.asr_lang.pack(side="left", padx=5)
        
        # Progress
        self.asr_progress = ctk.CTkProgressBar(self.tab_asr)
        self.asr_progress.set(0)
        self.asr_progress.pack(fill="x", padx=10, pady=10)
        
        self.asr_status = ctk.CTkLabel(self.tab_asr, text="Sẵn sàng")
        self.asr_status.pack(pady=5)
        
        # Buttons
        btn_frame = ctk.CTkFrame(self.tab_asr)
        btn_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkButton(
            btn_frame,
            text="Nhận dạng giọng nói",
            command=self._run_asr,
            height=40
        ).pack(side="left", padx=5, fill="x", expand=True)
        
        ctk.CTkButton(
            btn_frame,
            text="Lưu kết quả SRT",
            command=self._save_asr_srt,
            height=40
        ).pack(side="right", padx=5, fill="x", expand=True)
        
        # Result
        ctk.CTkLabel(self.tab_asr, text="Kết quả ASR:").pack(
            anchor="w", padx=10, pady=(10, 5)
        )
        
        self.asr_output = ctk.CTkTextbox(self.tab_asr, height=300)
        self.asr_output.pack(fill="both", expand=True, padx=10, pady=5)
    
    def _setup_dubbing_tab(self):
        """Setup Dubbing tab"""
        # Input file
        input_frame = ctk.CTkFrame(self.tab_dubbing)
        input_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(input_frame, text="File phụ đề:").pack(side="left", padx=5)
        self.dub_srt_entry = ctk.CTkEntry(input_frame, placeholder_text="Chọn file SRT...")
        self.dub_srt_entry.pack(side="left", fill="x", expand=True, padx=5)
        
        ctk.CTkButton(
            input_frame,
            text="Chọn SRT",
            command=self._select_dub_srt
        ).pack(side="right", padx=5)
        
        # Provider selection
        provider_frame = ctk.CTkFrame(self.tab_dubbing)
        provider_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(provider_frame, text="TTS Provider:").pack(side="left", padx=5)
        self.dub_provider = ctk.CTkOptionMenu(
            provider_frame,
            values=["Edge TTS", "VBee", "Zalo"],
            command=self._on_dub_provider_changed
        )
        self.dub_provider.set("Edge TTS")
        self.dub_provider.pack(side="left", padx=5)
        
        ctk.CTkButton(
            provider_frame,
            text="Tải danh sách giọng",
            command=self._load_dub_voices
        ).pack(side="right", padx=5)
        
        # Voice selection
        voice_frame = ctk.CTkFrame(self.tab_dubbing)
        voice_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(voice_frame, text="Giọng:").pack(side="left", padx=5)
        self.dub_voice = ctk.CTkOptionMenu(voice_frame, values=["vi-VN-HoaiMyNeural"])
        self.dub_voice.set("vi-VN-HoaiMyNeural")
        self.dub_voice.pack(side="left", fill="x", expand=True, padx=5)
        
        # Rate/Pitch/Volume
        param_frame = ctk.CTkFrame(self.tab_dubbing)
        param_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(param_frame, text="Tốc độ:").pack(side="left", padx=5)
        self.dub_rate = ctk.CTkEntry(param_frame, width=80)
        self.dub_rate.insert(0, "+0%")
        self.dub_rate.pack(side="left", padx=5)
        
        ctk.CTkLabel(param_frame, text="Cao độ:").pack(side="left", padx=5)
        self.dub_pitch = ctk.CTkEntry(param_frame, width=80)
        self.dub_pitch.insert(0, "+0Hz")
        self.dub_pitch.pack(side="left", padx=5)
        
        ctk.CTkLabel(param_frame, text="Âm lượng:").pack(side="left", padx=5)
        self.dub_volume = ctk.CTkEntry(param_frame, width=80)
        self.dub_volume.insert(0, "+0%")
        self.dub_volume.pack(side="left", padx=5)
        
        # Progress
        self.dub_progress = ctk.CTkProgressBar(self.tab_dubbing)
        self.dub_progress.set(0)
        self.dub_progress.pack(fill="x", padx=10, pady=10)
        
        self.dub_status = ctk.CTkLabel(self.tab_dubbing, text="Sẵn sàng")
        self.dub_status.pack(pady=5)
        
        # Buttons
        btn_frame = ctk.CTkFrame(self.tab_dubbing)
        btn_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkButton(
            btn_frame,
            text="Tạo âm thanh TTS",
            command=self._run_dubbing,
            height=40
        ).pack(side="left", padx=5, fill="x", expand=True)
    
    def _setup_video_tab(self):
        """Setup Video Pipeline tab"""
        # Video file
        video_frame = ctk.CTkFrame(self.tab_video)
        video_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(video_frame, text="Video gốc:").pack(side="left", padx=5)
        self.pipeline_video_entry = ctk.CTkEntry(video_frame, placeholder_text="Chọn video...")
        self.pipeline_video_entry.pack(side="left", fill="x", expand=True, padx=5)
        
        ctk.CTkButton(
            video_frame,
            text="Chọn video",
            command=self._select_pipeline_video
        ).pack(side="right", padx=5)
        
        # Subtitle file
        sub_frame = ctk.CTkFrame(self.tab_video)
        sub_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(sub_frame, text="Phụ đề:").pack(side="left", padx=5)
        self.pipeline_subtitle_entry = ctk.CTkEntry(sub_frame, placeholder_text="Chọn file SRT/ASS...")
        self.pipeline_subtitle_entry.pack(side="left", fill="x", expand=True, padx=5)
        
        ctk.CTkButton(
            sub_frame,
            text="Chọn phụ đề",
            command=self._select_pipeline_subtitle
        ).pack(side="right", padx=5)
        
        # Dub audio file
        dub_frame = ctk.CTkFrame(self.tab_video)
        dub_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(dub_frame, text="Âm thanh lồng tiếng:").pack(side="left", padx=5)
        self.pipeline_dub_entry = ctk.CTkEntry(dub_frame, placeholder_text="Chọn file âm thanh...")
        self.pipeline_dub_entry.pack(side="left", fill="x", expand=True, padx=5)
        
        ctk.CTkButton(
            dub_frame,
            text="Chọn âm thanh",
            command=self._select_pipeline_dub
        ).pack(side="right", padx=5)
        
        # Options
        opt_frame = ctk.CTkFrame(self.tab_video)
        opt_frame.pack(fill="x", padx=10, pady=10)
        
        self.pipeline_blur_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(opt_frame, text="Blur", variable=self.pipeline_blur_var).pack(side="left", padx=5)
        
        self.pipeline_logo_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(opt_frame, text="Logo", variable=self.pipeline_logo_var).pack(side="left", padx=5)
        
        # Progress
        self.pipeline_progress = ctk.CTkProgressBar(self.tab_video)
        self.pipeline_progress.set(0)
        self.pipeline_progress.pack(fill="x", padx=10, pady=10)
        
        self.pipeline_status = ctk.CTkLabel(self.tab_video, text="Sẵn sàng")
        self.pipeline_status.pack(pady=5)
        
        # Buttons
        btn_frame = ctk.CTkFrame(self.tab_video)
        btn_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkButton(
            btn_frame,
            text="Xử lý video",
            command=self._run_pipeline,
            height=40
        ).pack(side="left", padx=5, fill="x", expand=True)
    
    def _setup_download_tab(self):
        """Setup Download tab"""
        # URL input
        url_frame = ctk.CTkFrame(self.tab_download)
        url_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(url_frame, text="URL:").pack(side="left", padx=5)
        self.download_url = ctk.CTkEntry(url_frame, placeholder_text="Nhập URL video...")
        self.download_url.pack(side="left", fill="x", expand=True, padx=5)
        
        ctk.CTkButton(
            url_frame,
            text="Tải xuống",
            command=self._download_video
        ).pack(side="right", padx=5)
        
        # Batch URLs
        batch_frame = ctk.CTkFrame(self.tab_download)
        batch_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        ctk.CTkLabel(batch_frame, text="Danh sách URL (mỗi dòng 1 URL):").pack(anchor="w", padx=5, pady=5)
        
        self.batch_urls = ctk.CTkTextbox(batch_frame, wrap="word")
        self.batch_urls.pack(fill="both", expand=True, padx=5, pady=5)
        
        btn_frame = ctk.CTkFrame(batch_frame)
        btn_frame.pack(fill="x", padx=5, pady=5)
        
        ctk.CTkButton(
            btn_frame,
            text="Tải hàng loạt",
            command=self._download_batch
        ).pack(side="left", padx=5)
        
        ctk.CTkButton(
            btn_frame,
            text="Trích xuất phụ đề",
            command=self._extract_subtitles
        ).pack(side="right", padx=5)
    
    def _setup_analysis_tab(self):
        """Setup Analysis tab"""
        # File selection
        file_frame = ctk.CTkFrame(self.tab_analysis)
        file_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(file_frame, text="File phụ đề:").pack(side="left", padx=5)
        self.analysis_file_entry = ctk.CTkEntry(file_frame, placeholder_text="Chọn file SRT/ASS...")
        self.analysis_file_entry.pack(side="left", fill="x", expand=True, padx=5)
        
        ctk.CTkButton(
            file_frame,
            text="Phân tích",
            command=self._run_analysis
        ).pack(side="right", padx=5)
        
        # Results
        self.analysis_output = ctk.CTkTextbox(self.tab_analysis, wrap="word")
        self.analysis_output.pack(fill="both", expand=True, padx=10, pady=10)
    
    def _setup_ocr_tab(self):
        """Setup OCR tab"""
        # Image file selection
        file_frame = ctk.CTkFrame(self.tab_ocr)
        file_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(file_frame, text="File hình ảnh/video:").pack(side="left", padx=5)
        self.ocr_file_entry = ctk.CTkEntry(file_frame, placeholder_text="Chọn file...")
        self.ocr_file_entry.pack(side="left", fill="x", expand=True, padx=5)
        
        ctk.CTkButton(
            file_frame,
            text="Chọn file",
            command=self._select_ocr_file
        ).pack(side="right", padx=5)
        
        # Options
        opt_frame = ctk.CTkFrame(self.tab_ocr)
        opt_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(opt_frame, text="Ngôn ngữ:").pack(side="left", padx=5)
        self.ocr_lang = ctk.CTkEntry(opt_frame, width=100)
        self.ocr_lang.insert(0, "en,vi")
        self.ocr_lang.pack(side="left", padx=5)
        
        # Progress
        self.ocr_progress = ctk.CTkProgressBar(self.tab_ocr)
        self.ocr_progress.set(0)
        self.ocr_progress.pack(fill="x", padx=10, pady=10)
        
        self.ocr_status = ctk.CTkLabel(self.tab_ocr, text="Sẵn sàng")
        self.ocr_status.pack(pady=5)
        
        # Buttons
        btn_frame = ctk.CTkFrame(self.tab_ocr)
        btn_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkButton(
            btn_frame,
            text="OCR từ hình ảnh",
            command=self._run_ocr_image,
            height=40
        ).pack(side="left", padx=5, fill="x", expand=True)
        
        ctk.CTkButton(
            btn_frame,
            text="OCR từ video frames",
            command=self._run_ocr_video,
            height=40
        ).pack(side="right", padx=5, fill="x", expand=True)
        
        # Result
        self.ocr_output = ctk.CTkTextbox(self.tab_ocr, wrap="word")
        self.ocr_output.pack(fill="both", expand=True, padx=10, pady=5)
    
    def _setup_api_tab(self):
        """Setup API Settings tab"""
        # API Key
        key_frame = ctk.CTkFrame(self.tab_api)
        key_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(key_frame, text="Gemini API Key:").pack(anchor="w", padx=5, pady=5)
        
        key_input_frame = ctk.CTkFrame(key_frame)
        key_input_frame.pack(fill="x", padx=5, pady=5)
        
        self.api_key_entry = ctk.CTkEntry(
            key_input_frame,
            placeholder_text="Nhập API key...",
            show="*"
        )
        self.api_key_entry.pack(side="left", fill="x", expand=True, padx=(0, 5))
        
        ctk.CTkButton(
            key_input_frame,
            text="Lưu",
            command=self._save_api_key,
            width=60
        ).pack(side="right")
        
        # Model selection
        model_frame = ctk.CTkFrame(self.tab_api)
        model_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(model_frame, text="Model:").pack(anchor="w", padx=5, pady=5)
        
        self.model_menu = ctk.CTkOptionMenu(
            model_frame,
            values=["models/gemini-2.5-flash", "models/gemini-2.5-pro"]
        )
        self.model_menu.set(self.config.api.gemini_model)
        self.model_menu.pack(fill="x", padx=5, pady=5)
        
        # Test button
        ctk.CTkButton(
            self.tab_api,
            text="Kiểm tra kết nối",
            command=self._test_api_connection
        ).pack(pady=10)
        
        # Status
        self.api_status = ctk.CTkLabel(self.tab_api, text="Chưa cấu hình")
        self.api_status.pack(pady=10)
    
    def _setup_contact_tab(self):
        """Setup Contact tab"""
        ctk.CTkLabel(
            self.tab_contact,
            text="Liên hệ hỗ trợ",
            font=ctk.CTkFont(size=18, weight="bold")
        ).pack(pady=20)
        
        info_text = """
Nhóm Zalo: Tool Dịch và Trích xuất Phụ đề
Link: https://zalo.me/g/qrmebovuc2lbmxxskemh

Email: admin@example.com

Phần mềm được viết lại bởi cộng đồng
Không cần license key, hoàn toàn miễn phí.
        """
        
        ctk.CTkLabel(
            self.tab_contact,
            text=info_text.strip(),
            justify="left"
        ).pack(pady=20, padx=20)
    
    def _setup_statusbar(self):
        """Setup status bar"""
        self.statusbar = ctk.CTkFrame(self.root, height=30)
        self.statusbar.pack(side="bottom", fill="x", padx=10, pady=(0, 10))
        
        self.status_label = ctk.CTkLabel(
            self.statusbar,
            text="Sẵn sàng",
            anchor="w"
        )
        self.status_label.pack(side="left", padx=10, pady=5)
    
    def _select_tab(self, name: str):
        """Select tab by name"""
        tab_map = {
            "Editor": "Editor",
            "ASR": "ASR",
            "Dubbing": "Dubbing",
            "Video Pipeline": "Video Pipeline",
            "Download": "Download",
            "Analysis": "Analysis",
            "OCR": "OCR",
            "API Settings": "API Settings",
            "Contact": "Contact",
        }
        
        tab_name = tab_map.get(name)
        if tab_name:
            self.tab_view.set(tab_name)
    
    # ==================== Editor Tab Methods ====================
    
    def _select_file(self):
        """Select subtitle file"""
        filetypes = [
            ("Subtitle files", "*.srt *.ass"),
            ("SRT files", "*.srt"),
            ("ASS files", "*.ass"),
            ("All files", "*.*")
        ]
        
        filepath = filedialog.askopenfilename(
            title="Chọn file phụ đề",
            filetypes=filetypes
        )
        
        if filepath:
            self.file_entry.delete(0, "end")
            self.file_entry.insert(0, filepath)
            self._load_subtitle(filepath)
    
    def _load_subtitle(self, filepath: str):
        """Load subtitle file"""
        try:
            if filepath.endswith('.ass'):
                self.current_subtitles = self.subtitle_editor.load_ass(filepath)
            else:
                self.current_subtitles = self.subtitle_editor.load_srt(filepath)
            
            self._refresh_subtitle_list()
            self.status_label.configure(text=f"Đã tải {len(self.current_subtitles)} phụ đề")
            
        except Exception as e:
            messagebox.showerror("Lỗi", f"Không thể đọc file: {e}")
    
    def _refresh_subtitle_list(self):
        """Refresh subtitle list display"""
        self.subtitle_listbox.delete("1.0", "end")
        
        for sub in self.current_subtitles[:100]:  # Show first 100
            self.subtitle_listbox.insert(
                "end",
                f"[{sub.index}] {sub.start_text} --> {sub.end_text}\n"
                f"    {sub.text[:100]}...\n\n"
            )
    
    def _save_srt(self):
        """Save current subtitles as SRT"""
        if not self.current_subtitles:
            messagebox.showwarning("Cảnh báo", "Không có phụ đề để lưu")
            return
        
        filepath = filedialog.asksaveasfilename(
            defaultextension=".srt",
            filetypes=[("SRT files", "*.srt")]
        )
        
        if filepath:
            self.subtitle_editor.save_srt(filepath)
            messagebox.showinfo("Thành công", f"Đã lưu: {filepath}")
    
    def _update_subtitle(self):
        """Update selected subtitle"""
        if not self.current_subtitles:
            return
        
        new_text = self.edit_text.get("1.0", "end").strip()
        if new_text:
            self.subtitle_editor.edit_subtitle(0, text=new_text)
            self._refresh_subtitle_list()
    
    def _delete_subtitle(self):
        """Delete selected subtitle"""
        if self.current_subtitles:
            self.subtitle_editor.delete_subtitle(0)
            self._refresh_subtitle_list()
    
    # ==================== ASR Tab Methods ====================
    
    def _select_asr_file(self):
        """Select video/audio file for ASR"""
        filetypes = [
            ("Media files", "*.mp4 *.mp3 *.wav *.avi *.mkv *.mov"),
            ("Video files", "*.mp4 *.avi *.mkv *.mov"),
            ("Audio files", "*.mp3 *.wav *.aac"),
            ("All files", "*.*")
        ]
        
        filepath = filedialog.askopenfilename(
            title="Chọn file video/audio",
            filetypes=filetypes
        )
        
        if filepath:
            self.asr_file_entry.delete(0, "end")
            self.asr_file_entry.insert(0, filepath)
    
    def _run_asr(self):
        """Run ASR on selected file"""
        file_path = self.asr_file_entry.get().strip()
        if not file_path:
            messagebox.showwarning("Cảnh báo", "Chọn file video/audio")
            return
        
        lang = self.asr_lang.get()
        
        def do_asr():
            self.asr_status.configure(text="Đang xử lý...")
            self.asr_progress.set(0)
            
            result = self.asr_service.recognize_file(
                file_path,
                language=lang,
                progress_callback=lambda p, s: self.root.after(0, lambda: self.asr_progress.set(p) or self.asr_status.configure(text=s))
            )
            
            if result.get("success") and result.get("subtitles"):
                self.current_subtitles = result["subtitles"]
                self._refresh_subtitle_list()
                self.asr_output.delete("1.0", "end")
                for sub in result["subtitles"][:50]:
                    self.asr_output.insert("end", f"[{sub.index}] {sub.text}\n")
                self.asr_status.configure(text=f"Hoàn tất: {len(result['subtitles'])} phụ đề")
                messagebox.showinfo("Thành công", f"Đã tạo {len(result['subtitles'])} phụ đề")
            else:
                error = result.get("error", "Lỗi không xác định")
                self.asr_status.configure(text=f"Lỗi: {error}")
                messagebox.showerror("Lỗi", error)
        
        thread = threading.Thread(target=do_asr, daemon=True)
        thread.start()
    
    def _save_asr_srt(self):
        """Save ASR result as SRT"""
        if not self.current_subtitles:
            messagebox.showwarning("Cảnh báo", "Không có kết quả ASR")
            return
        
        filepath = filedialog.asksaveasfilename(
            defaultextension=".srt",
            filetypes=[("SRT files", "*.srt")]
        )
        
        if filepath:
            self.subtitle_editor.save_srt(filepath)
            messagebox.showinfo("Thành công", f"Đã lưu: {filepath}")
    
    # ==================== Dubbing Tab Methods ====================
    
    def _select_dub_srt(self):
        """Select SRT file for dubbing"""
        filepath = filedialog.askopenfilename(
            title="Chọn file SRT",
            filetypes=[("SRT files", "*.srt")]
        )
        if filepath:
            self.dub_srt_entry.delete(0, "end")
            self.dub_srt_entry.insert(0, filepath)
    
    def _on_dub_provider_changed(self, provider: str):
        """Recreate TTS service when provider changes"""
        if not provider:
            return
        try:
            from src.dubbing.tts_service import create_tts_service
            self.tts_service = create_tts_service(provider, self.config)
            self.config.dubbing.dubbing_tts_provider = provider
        except Exception as e:
            logger.error(f"Failed to switch TTS provider: {e}")
    
    def _load_dub_voices(self):
        """Load voices for selected provider"""
        if not self.tts_service:
            messagebox.showwarning("Cảnh báo", "TTS service chưa được khởi tạo")
            return
        
        try:
            voices = self.tts_service.list_voices("vi")
            if voices:
                voice_names = [v.get("name", v.get("friendly_name", "")) for v in voices]
                self.dub_voice.configure(values=voice_names)
                if voice_names:
                    self.dub_voice.set(voice_names[0])
                messagebox.showinfo("Thành công", f"Đã tải {len(voices)} giọng")
            else:
                messagebox.showwarning("Cảnh báo", "Không tìm thấy giọng")
        except Exception as e:
            messagebox.showerror("Lỗi", f"Không thể tải giọng: {e}")
    
    def _run_dubbing(self):
        """Run dubbing on selected SRT"""
        srt_path = self.dub_srt_entry.get().strip()
        if not srt_path:
            messagebox.showwarning("Cảnh báo", "Chọn file SRT")
            return
        
        voice = self.dub_voice.get()
        rate = self.dub_rate.get()
        pitch = self.dub_pitch.get()
        volume = self.dub_volume.get()
        
        def do_dub():
            self.dub_status.configure(text="Đang tạo âm thanh...")
            self.dub_progress.set(0)
            
            try:
                tts = self.tts_service
                if not tts:
                    raise Exception("TTS service chưa được khởi tạo")
                
                subtitles = self.subtitle_editor.load_srt(srt_path)
                texts = [s.text for s in subtitles if s.text.strip()]
                
                output_dir = os.path.join("output", "dubbing")
                os.makedirs(output_dir, exist_ok=True)
                
                results = tts.synthesize_batch(
                    texts,
                    voice=voice,
                    output_dir=output_dir,
                    concurrency=3,
                    rate=rate,
                    pitch=pitch,
                    volume=volume,
                )
                
                success_count = sum(1 for p in results if p)
                self.dub_status.configure(text=f"Hoàn tất: {success_count}/{len(texts)}")
                self.dub_progress.set(1.0)
                messagebox.showinfo("Thành công", f"Đã tạo {success_count} file âm thanh")
                
            except Exception as e:
                self.dub_status.configure(text=f"Lỗi: {e}")
                messagebox.showerror("Lỗi", str(e))
        
        thread = threading.Thread(target=do_dub, daemon=True)
        thread.start()
    
    # ==================== Video Pipeline Tab Methods ====================
    
    def _select_pipeline_video(self):
        """Select video for pipeline"""
        filepath = filedialog.askopenfilename(
            title="Chọn video",
            filetypes=[
                ("Video files", "*.mp4 *.avi *.mkv *.mov"),
                ("All files", "*.*")
            ]
        )
        if filepath:
            self.pipeline_video_entry.delete(0, "end")
            self.pipeline_video_entry.insert(0, filepath)
    
    def _select_pipeline_subtitle(self):
        """Select subtitle for pipeline"""
        filepath = filedialog.askopenfilename(
            title="Chọn phụ đề",
            filetypes=[("Subtitle files", "*.srt *.ass"), ("All files", "*.*")]
        )
        if filepath:
            self.pipeline_subtitle_entry.delete(0, "end")
            self.pipeline_subtitle_entry.insert(0, filepath)
    
    def _select_pipeline_dub(self):
        """Select dub audio for pipeline"""
        filepath = filedialog.askopenfilename(
            title="Chọn âm thanh lồng tiếng",
            filetypes=[
                ("Audio files", "*.mp3 *.wav *.aac"),
                ("All files", "*.*")
            ]
        )
        if filepath:
            self.pipeline_dub_entry.delete(0, "end")
            self.pipeline_dub_entry.insert(0, filepath)
    
    def _run_pipeline(self):
        """Run video processing pipeline"""
        video_path = self.pipeline_video_entry.get().strip()
        if not video_path:
            messagebox.showwarning("Cảnh báo", "Chọn video")
            return
        
        subtitle_path = self.pipeline_subtitle_entry.get().strip() or None
        dub_audio_path = self.pipeline_dub_entry.get().strip() or None
        
        def do_pipeline():
            self.pipeline_status.configure(text="Đang xử lý...")
            self.pipeline_progress.set(0)
            
            result = self.video_pipeline.process(
                video_path,
                subtitle_path=subtitle_path,
                dub_audio_path=dub_audio_path,
                progress_callback=lambda d: self.root.after(0, lambda: (
                    self.pipeline_progress.set(d.get("progress", 0)) or
                    self.pipeline_status.configure(text=d.get("status", "Processing..."))
                ))
            )
            
            if result.get("success"):
                output = result.get("output_path", "")
                self.pipeline_status.configure(text=f"Hoàn tất: {output}")
                messagebox.showinfo("Thành công", f"Video đã được xử lý: {output}")
            else:
                error = result.get("error", "Lỗi không xác định")
                self.pipeline_status.configure(text=f"Lỗi: {error}")
                messagebox.showerror("Lỗi", error)
        
        thread = threading.Thread(target=do_pipeline, daemon=True)
        thread.start()
    
    # ==================== Download Tab Methods ====================
    
    def _download_video(self):
        """Download single video"""
        url = self.download_url.get().strip()
        if not url:
            messagebox.showwarning("Cảnh báo", "Nhập URL")
            return
        
        def do_download():
            self.status_label.configure(text="Đang tải...")
            result = self.video_downloader.download(
                url,
                progress_callback=lambda p, s: self.root.after(0, lambda: self.status_label.configure(text=f"{s} - {p:.1f}%"))
            )
            
            if result.get("success"):
                self.status_label.configure(text=f"Đã tải: {result.get('file_path', '')}")
                messagebox.showinfo("Thành công", f"Đã tải: {result.get('title', 'video')}")
            else:
                error = result.get("error", "Lỗi không xác định")
                self.status_label.configure(text=f"Lỗi: {error}")
                messagebox.showerror("Lỗi", error)
        
        thread = threading.Thread(target=do_download, daemon=True)
        thread.start()
    
    def _download_batch(self):
        """Download batch of videos"""
        urls_text = self.batch_urls.get("1.0", "end").strip()
        if not urls_text:
            messagebox.showwarning("Cảnh báo", "Nhập danh sách URL")
            return
        
        urls = [u.strip() for u in urls_text.split("\n") if u.strip()]
        
        def do_batch():
            self.status_label.configure(text=f"Đang tải 0/{len(urls)}...")
            success_count = 0
            
            for i, url in enumerate(urls, 1):
                self.status_label.configure(text=f"Đang tải {i}/{len(urls)}...")
                result = self.video_downloader.download(url)
                if result.get("success"):
                    success_count += 1
            
            self.status_label.configure(text=f"Hoàn tất: {success_count}/{len(urls)}")
            messagebox.showinfo("Thành công", f"Đã tải {success_count}/{len(urls)} video")
        
        thread = threading.Thread(target=do_batch, daemon=True)
        thread.start()
    
    def _extract_subtitles(self):
        """Extract subtitles from batch URLs"""
        urls_text = self.batch_urls.get("1.0", "end").strip()
        if not urls_text:
            messagebox.showwarning("Cảnh báo", "Nhập danh sách URL")
            return
        
        urls = [u.strip() for u in urls_text.split("\n") if u.strip()]
        
        def do_extract():
            self.status_label.configure(text="Đang trích xuất phụ đề...")
            success_count = 0
            
            for i, url in enumerate(urls, 1):
                self.status_label.configure(text=f"Đang trích xuất {i}/{len(urls)}...")
                result = self.video_downloader.download_subtitles(url)
                if result.get("success"):
                    success_count += 1
            
            self.status_label.configure(text=f"Hoàn tất: {success_count}/{len(urls)}")
            messagebox.showinfo("Thành công", f"Đã trích xuất {success_count}/{len(urls)} phụ đề")
        
        thread = threading.Thread(target=do_extract, daemon=True)
        thread.start()
    
    # ==================== Analysis Tab Methods ====================
    
    def _run_analysis(self):
        """Run subtitle analysis"""
        filepath = self.analysis_file_entry.get().strip()
        if not filepath:
            messagebox.showwarning("Cảnh báo", "Chọn file phụ đề")
            return
        
        try:
            if filepath.endswith('.ass'):
                subs = self.subtitle_editor.load_ass(filepath)
            else:
                subs = self.subtitle_editor.load_srt(filepath)
            
            if not subs:
                messagebox.showwarning("Cảnh báo", "Không có phụ đề")
                return
            
            stats = self.subtitle_editor.calculate_duration_stats()
            similar = self.subtitle_editor.find_similar_groups(0.7)
            
            result_text = f"""Thống kê phụ đề:
- Số lượng: {stats.get('count', 0)}
- Tổng thời lượng: {stats.get('total_duration', 0):.2f}s
- Thời lượng TB: {stats.get('avg_duration', 0):.2f}s
- Min: {stats.get('min_duration', 0):.2f}s
- Max: {stats.get('max_duration', 0):.2f}s
- Khoảng trống: {stats.get('total_gaps', 0):.2f}s

Nhóm tương tự ({len(similar)} nhóm):
"""
            for i, group in enumerate(similar[:10], 1):
                texts = [s.text[:50] for s in group]
                result_text += f"{i}. {', '.join(texts)}\n"
            
            self.analysis_output.delete("1.0", "end")
            self.analysis_output.insert("1.0", result_text)
            
        except Exception as e:
            messagebox.showerror("Lỗi", f"Không thể phân tích: {e}")
    
    # ==================== OCR Tab Methods ====================
    
    def _select_ocr_file(self):
        """Select image/video file for OCR"""
        filetypes = [
            ("Media files", "*.png *.jpg *.jpeg *.bmp *.mp4 *.avi *.mkv"),
            ("Image files", "*.png *.jpg *.jpeg *.bmp"),
            ("Video files", "*.mp4 *.avi *.mkv"),
            ("All files", "*.*")
        ]
        filepath = filedialog.askopenfilename(
            title="Chọn file hình ảnh/video",
            filetypes=filetypes
        )
        if filepath:
            self.ocr_file_entry.delete(0, "end")
            self.ocr_file_entry.insert(0, filepath)
    
    def _run_ocr_image(self):
        """Run OCR on selected image"""
        filepath = self.ocr_file_entry.get().strip()
        if not filepath or not os.path.exists(filepath):
            messagebox.showwarning("Cảnh báo", "Chọn file hợp lệ")
            return
        
        langs = [l.strip() for l in self.ocr_lang.get().split(",") if l.strip()]
        
        def do_ocr():
            self.ocr_status.configure(text="Đang OCR...")
            self.ocr_progress.set(0)
            
            try:
                result = self.ocr_service.extract_text_from_image(filepath)
                
                self.ocr_output.delete("1.0", "end")
                if result.get("success"):
                    text = result.get("text", "")
                    conf = result.get("confidence", 0)
                    self.ocr_output.insert("1.0", f"Độ tin cậy: {conf:.2f}\n\n{text}")
                    self.ocr_status.configure(text="Hoàn tất")
                else:
                    self.ocr_output.insert("1.0", f"Lỗi: {result.get('error')}")
                    self.ocr_status.configure(text="Lỗi")
                
                self.ocr_progress.set(1.0)
                
            except Exception as e:
                self.ocr_status.configure(text=f"Lỗi: {e}")
                messagebox.showerror("Lỗi", str(e))
        
        thread = threading.Thread(target=do_ocr, daemon=True)
        thread.start()
    
    def _run_ocr_video(self):
        """Run OCR on video frames"""
        filepath = self.ocr_file_entry.get().strip()
        if not filepath or not os.path.exists(filepath):
            messagebox.showwarning("Cảnh báo", "Chọn file video hợp lệ")
            return
        
        langs = [l.strip() for l in self.ocr_lang.get().split(",") if l.strip()]
        
        def do_ocr():
            self.ocr_status.configure(text="Đang trích xuất frames...")
            self.ocr_progress.set(0)
            
            try:
                results = self.ocr_service.extract_text_from_video_frames(filepath, max_frames=30)
                
                self.ocr_output.delete("1.0", "end")
                texts = []
                for r in results:
                    if r.get("text"):
                        texts.append(r["text"])
                        self.ocr_output.insert("end", f"[Frame {r.get('frame_index', 0)}] {r['text'][:200]}\n\n")
                
                self.ocr_status.configure(text=f"Hoàn tất: {len(texts)} frames có text")
                self.ocr_progress.set(1.0)
                
            except Exception as e:
                self.ocr_status.configure(text=f"Lỗi: {e}")
                messagebox.showerror("Lỗi", str(e))
        
        thread = threading.Thread(target=do_ocr, daemon=True)
        thread.start()
    
    # ==================== API Tab Methods ====================
    
    def _save_api_key(self):
        """Save API key"""
        api_key = self.api_key_entry.get().strip()
        if api_key:
            self.config.api.google_ai_api_key = api_key
            self.translation_service.set_api_key(api_key)
            self.api_status.configure(text="Đã cấu hình", text_color="green")
            messagebox.showinfo("Thành công", "API key đã được lưu")
    
    def _test_api_connection(self):
        """Test API connection"""
        def test():
            success, message = self.translation_service.test_connection()
            if success:
                self.api_status.configure(text="Kết nối thành công", text_color="green")
                messagebox.showinfo("Kết nối", "Kết nối thành công!")
            else:
                self.api_status.configure(text=f"Lỗi: {message}", text_color="red")
                messagebox.showerror("Lỗi", f"Kết nối thất bại: {message}")
        
        thread = threading.Thread(target=test, daemon=True)
        thread.start()
    
    def _open_settings(self):
        """Open settings dialog"""
        messagebox.showinfo("Cài đặt", "Cài đặt sẽ được thêm sau")
    
    def update_progress(self, data: dict):
        """Update progress from worker thread"""
        progress = data.get('progress', 0)
        status = data.get('status', 'Processing...')
        self.status_label.configure(text=f"{status} - {progress:.1f}%")
    
    def on_task_complete(self, data: dict):
        """Handle task completion"""
        self.is_processing = False
        status = data.get('status', 'Hoàn thành')
        self.status_label.configure(text=status)
    
    def display_subtitles(self, subtitles: List):
        """Display subtitles in UI"""
        self.current_subtitles = subtitles
        self._refresh_subtitle_list()
