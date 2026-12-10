"""Testler için ortak ayar: src klasörünü içe aktarma yoluna ekler."""
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_DIR / "src"
INPUT_DIR = PROJECT_DIR / "data" / "input"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
