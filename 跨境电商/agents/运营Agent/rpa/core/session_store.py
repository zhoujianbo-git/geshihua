"""
Cookie 会话持久化管理
──────────────────────────────────────────
解决的核心问题：
  Amazon Seller Central 登录有 CAPTCHA 验证码，
  无法通过代码自动登录。解决方案：手动登录一次 → 保存 Cookie → 后续复用。

工作流程：
  1. 首次使用：启动有头浏览器 → 用户手动登录 Amazon → 保存 Cookie
  2. 后续使用：加载已保存的 Cookie → 直接访问 Amazon（无需再登录）
  3. Cookie 过期：检测到 302 跳转登录页 → 标记失效 → 提醒重新登录

关键知识点：
  - Playwright 的 storage_state = Cookie + localStorage 的 JSON 快照
  - Amazon Cookie 有效期一般 30 天，过期后需重新手动登录
  - storage_state 文件格式是 Playwright 标准 JSON，包含 cookies[] 和 origins[]
"""

import json
import time
import logging
from pathlib import Path
from typing import Optional, Dict, Any
from rpa.core.rpa_config import session_config

logger = logging.getLogger("session_store")


class SessionStore:
    """
    Amazon 会话持久化存储

    职责：
    - 保存/加载 Playwright storage_state（Cookie + localStorage）
    - 检测 Cookie 是否过期
    - 管理会话元数据（最后保存时间、是否有效）
    """

    def __init__(self):
        self._config = session_config
        self._session_file = self._config.SESSION_FILE
        self._last_save_time: Optional[float] = None
        self._is_valid: bool = False

    @property
    def session_file(self) -> Path:
        return self._session_file

    @property
    def is_valid(self) -> bool:
        """当前会话是否有效（文件存在 + 未过期）"""
        return self._is_valid

    def check_session(self) -> Dict[str, Any]:
        """
        检查已保存的会话状态

        Returns:
            {
                "exists": bool,       # 文件是否存在
                "valid": bool,        # Cookie 是否有效（未过期）
                "cookie_count": int,  # Cookie 数量
                "saved_at": str,      # 最后保存时间
                "age_hours": float,   # 已保存多久（小时）
                "expired": bool,      # 是否已过期
            }
        """
        if not self._session_file.exists():
            return {
                "exists": False,
                "valid": False,
                "cookie_count": 0,
                "saved_at": None,
                "age_hours": None,
                "expired": False,
            }

        try:
            data = json.loads(self._session_file.read_text(encoding="utf-8"))
            cookies = data.get("cookies", [])
            # 读取元数据（我们自己写入的 _meta 字段）
            meta = data.get("_meta", {})
            saved_ts = meta.get("saved_timestamp", 0)

            age_seconds = time.time() - saved_ts if saved_ts else 0
            age_hours = round(age_seconds / 3600, 1)
            expired = age_seconds > self._config.MAX_AGE_SECONDS

            self._is_valid = not expired and len(cookies) > 0
            self._last_save_time = saved_ts

            return {
                "exists": True,
                "valid": self._is_valid,
                "cookie_count": len(cookies),
                "saved_at": meta.get("saved_at", "unknown"),
                "age_hours": age_hours,
                "expired": expired,
            }
        except Exception as e:
            logger.warning(f"读取会话文件失败: {e}")
            return {
                "exists": True,
                "valid": False,
                "cookie_count": 0,
                "saved_at": None,
                "age_hours": None,
                "expired": True,
            }

    async def save_session(self, context):
        """
        保存 BrowserContext 的会话状态到文件

        在用户手动登录 Amazon 成功后调用。
        除了 Playwright 原生 storage_state，还附加 _meta 元数据。

        :param context: Playwright BrowserContext 对象
        """
        self._session_file.parent.mkdir(parents=True, exist_ok=True)

        # 获取原生 storage_state
        state = await context.storage_state()

        # 附加元数据
        now = time.time()
        import datetime
        state["_meta"] = {
            "saved_timestamp": now,
            "saved_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source": "rpa_session_store",
        }

        # 写入文件
        self._session_file.write_text(
            json.dumps(state, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

        self._last_save_time = now
        self._is_valid = True
        cookie_count = len(state.get("cookies", []))
        logger.info(f"会话已保存: {self._session_file}（{cookie_count} 个 Cookie）")

    def invalidate(self):
        """标记当前会话为无效（Cookie 过期或被踢出登录）"""
        self._is_valid = False
        logger.warning("会话已标记为无效，需要重新登录")

    def get_storage_state_path(self) -> Optional[str]:
        """
        获取 storage_state 文件路径（供 BrowserManager.launch() 使用）

        Returns:
            文件路径字符串，或 None（文件不存在/无效）
        """
        if self._session_file.exists():
            info = self.check_session()
            if info["valid"]:
                return str(self._session_file)
        return None


# 全局单例
session_store = SessionStore()
