"""Snappy Play: a light, keyboard-only audio previewer for screen reader users.

Copyright (C) 2026 Brian Clark. Free software under the GNU General Public
License, version 3 or later; see the file LICENSE.
"""
import os

__version__ = "1.0.2"

APP_NAME = "Snappy Play"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(ROOT, "bin")
