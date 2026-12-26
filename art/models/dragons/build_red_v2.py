"""
Compatibility entrypoint for Red Dragon v2 — delegates directly to the shared T-030 builder (`build_dragon_v2.py`).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_dragon_v2 import build_variant


if __name__ == "__main__":
    build_variant("red")
