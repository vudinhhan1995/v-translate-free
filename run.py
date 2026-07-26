#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
V-Translate Reimplementation - Launcher
Bản viết lại lại phần mềm V-Translate
Không cần license key, không cần kích hoạt
"""

import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.main import main

if __name__ == "__main__":
    main()
