"""
AI Virtual Character - Entry Point
Jalankan: python main.py
"""
import sys
import os

# Load .env jika ada
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ai_virtual_character.ui.cli import run_cli

if __name__ == "__main__":
    run_cli()
