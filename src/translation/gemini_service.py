#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gemini Translation Service
"""

import google.generativeai as genai
import os
import logging
import time
from typing import List, Optional, Dict, Any
from dataclasses import dataclass
import threading
import queue

logger = logging.getLogger(__name__)


@dataclass
class TranslationResult:
    original_text: str
    translated_text: str
    success: bool
    error: Optional[str] = None
    model_used: str = ""


class GeminiTranslationService:
    """Service for translating text using Google Gemini"""
    
    def __init__(self, config):
        self.config = config
        self.api_key = config.api.google_ai_api_key
        self.model_name = config.api.gemini_model
        self.thinking_level = config.api.gemini_thinking_level
        self.current_profile = config.api.current_api_profile
        
        self._model = None
        self._lock = threading.Lock()
        self._error_count = 0
        self._last_error_time = 0
        self._blocked_models: Dict[str, float] = {}  # model -> timestamp
        
        if self.api_key:
            self._initialize_client()
    
    def _initialize_client(self):
        """Initialize Gemini client"""
        try:
            genai.configure(api_key=self.api_key)
            self._model = genai.GenerativeModel(self.model_name)
            logger.info(f"Gemini initialized with model: {self.model_name}")
        except Exception as e:
            logger.error(f"Failed to initialize Gemini: {e}")
    
    def set_api_key(self, api_key: str):
        """Set API key and reinitialize"""
        self.api_key = api_key
        if api_key:
            self._initialize_client()
    
    def set_model(self, model_name: str):
        """Set model name"""
        self.model_name = model_name
        if self.api_key:
            self._initialize_client()
    
    def translate(self, text: str, source_lang: str = "auto", target_lang: str = "vi", 
                  context: str = "", prompt_profile: str = "") -> TranslationResult:
        """
        Translate text using Gemini
        
        Args:
            text: Text to translate
            source_lang: Source language (auto, en, zh, ja, etc.)
            target_lang: Target language (vi, en, etc.)
            context: Additional context for translation
            prompt_profile: Custom prompt profile name
        
        Returns:
            TranslationResult
        """
        if not self.api_key or not self._model:
            return TranslationResult(
                original_text=text,
                translated_text="",
                success=False,
                error="API key not configured"
            )
        
        try:
            # Build prompt
            prompt = self._build_prompt(text, source_lang, target_lang, context, prompt_profile)
            
            # Call Gemini
            response = self._model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.3,
                    max_output_tokens=2048,
                )
            )
            
            translated = response.text.strip()
            
            return TranslationResult(
                original_text=text,
                translated_text=translated,
                success=True,
                model_used=self.model_name
            )
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"Translation failed: {error_msg}")
            
            # Check for rate limit (429)
            if "429" in error_msg or "quota" in error_msg.lower():
                self._error_count += 1
                self._last_error_time = time.time()
            
            return TranslationResult(
                original_text=text,
                translated_text="",
                success=False,
                error=error_msg
            )
    
    def translate_batch(self, texts: List[str], source_lang: str = "auto", 
                       target_lang: str = "vi", context: str = "") -> List[TranslationResult]:
        """Translate multiple texts"""
        results = []
        for text in texts:
            result = self.translate(text, source_lang, target_lang, context)
            results.append(result)
            time.sleep(0.1)  # Rate limiting
        return results
    
    def translate_chunked(self, text: str, chunk_size: int = 2000, 
                         source_lang: str = "auto", target_lang: str = "vi") -> TranslationResult:
        """Translate long text by splitting into chunks"""
        if len(text) <= chunk_size:
            return self.translate(text, source_lang, target_lang)
        
        # Split into chunks
        chunks = []
        current = ""
        for sentence in text.split('. '):
            if len(current) + len(sentence) < chunk_size:
                current += sentence + ". "
            else:
                if current:
                    chunks.append(current.strip())
                current = sentence + ". "
        if current:
            chunks.append(current.strip())
        
        # Translate each chunk
        translated_chunks = []
        for chunk in chunks:
            result = self.translate(chunk, source_lang, target_lang)
            if result.success:
                translated_chunks.append(result.translated_text)
            else:
                translated_chunks.append(chunk)  # Fallback to original
        
        return TranslationResult(
            original_text=text,
            translated_text=" ".join(translated_chunks),
            success=True,
            model_used=self.model_name
        )
    
    def _build_prompt(self, text: str, source_lang: str, target_lang: str, 
                      context: str, prompt_profile: str) -> str:
        """Build translation prompt"""
        # Language names
        lang_names = {
            "auto": "auto-detect",
            "en": "English",
            "zh": "Chinese",
            "ja": "Japanese",
            "ko": "Korean",
            "vi": "Vietnamese",
            "fr": "French",
            "de": "German",
            "es": "Spanish"
        }
        
        source_name = lang_names.get(source_lang, source_lang)
        target_name = lang_names.get(target_lang, target_lang)
        
        # Base prompt
        prompt = f"""You are a professional translator. Translate the following text from {source_name} to {target_name}.

Rules:
- Keep the same meaning and tone
- Preserve formatting, punctuation, and special characters
- Keep numbers, URLs, and code snippets unchanged
- If the text contains mixed languages, translate only the parts that need translation
- Return ONLY the translated text, without explanations or notes

"""
        
        # Add context if provided
        if context:
            prompt += f"Context: {context}\n\n"
        
        # Add custom prompt profile if specified
        if prompt_profile:
            prompt += f"Additional instructions: {prompt_profile}\n\n"
        
        prompt += f"Text to translate:\n{text}"
        
        return prompt
    
    def test_connection(self) -> tuple[bool, str]:
        """Test API connection"""
        if not self.api_key:
            return False, "API key not configured"
        
        try:
            result = self.translate("Hello", "en", "vi")
            if result.success:
                return True, "Connection successful"
            else:
                return False, result.error or "Translation failed"
        except Exception as e:
            return False, str(e)
    
    def get_available_models(self) -> List[str]:
        """Get list of available models"""
        try:
            models = genai.list_models()
            return [m.name for m in models if 'gemini' in m.name.lower()]
        except Exception as e:
            logger.error(f"Failed to list models: {e}")
            return []
    
    def is_rate_limited(self) -> bool:
        """Check if currently rate limited"""
        if self._error_count >= 5:
            time_since_error = time.time() - self._last_error_time
            return time_since_error < 60  # Rate limited for 1 minute
        return False
    
    def reset_error_count(self):
        """Reset error count after successful request"""
        self._error_count = 0
