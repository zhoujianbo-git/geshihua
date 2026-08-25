"""pytest 配置：保证 backend 目录在 sys.path（app 包可导入）。"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
