# ecom_agent/business/sync_data/loader.py
"""mock 数据 loader：从本地 JSON 读 30 天数据"""
from __future__ import annotations
import json
from datetime import date
from pathlib import Path
from typing import Optional
from config.settings import get_settings


class MockDataLoader:
    def __init__(self, mock_dir: Optional[str] = None):
        s = get_settings()
        self._dir = Path(mock_dir or s.SYNC_MOCK_DIR)

    def load_orders(self, day: date, platform: str = "amazon") -> list[dict]:
        path = self._dir / platform / f"orders_{day.isoformat()}.json"
        if not path.exists():
            return []
        return json.loads(path.read_text(encoding="utf-8"))

    def load_payments(self, day: date, platform: str = "erp") -> list[dict]:
        path = self._dir / platform / f"payments_{day.isoformat()}.json"
        if not path.exists():
            return []
        return json.loads(path.read_text(encoding="utf-8"))

    def load_ad_spends(self, day: date, platform: str = "google_ads") -> list[dict]:
        path = self._dir / platform / f"spends_{day.isoformat()}.json"
        if not path.exists():
            return []
        return json.loads(path.read_text(encoding="utf-8"))
