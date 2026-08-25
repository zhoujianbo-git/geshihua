"""MinerU 文档解析客户端

调用 MinerU 精准解析 API 将 PDF/DOC/DOCX/PPT/PPTX/XLS/Xlsx 等复杂文档
解析为 Markdown 文本，用于 RAG doc_loader 扩展支持非纯文本格式。

流程（批量上传接口，支持本地文件）：
1. POST /api/v4/file-urls/batch → 申请上传链接 + batch_id
2. PUT 文件到上传链接（系统自动提交解析任务）
3. 轮询 GET /api/v4/extract/task/{batch_id} → state=done 时获取 full_zip_url
4. 下载 zip → 解压 → 提取 full.md

缓存：
    解析结果缓存到 storage/temp_cache/mineru/{filename}.md，
    源文件未修改时直接读缓存，避免每次启动都调 API。

依赖：httpx
"""
from __future__ import annotations

import io
import time
import zipfile
from pathlib import Path
from typing import Optional

import httpx

from config.log_config import get_logger
from config.path_config import STORAGE_TEMP_DIR
from config.settings import get_settings

logger = get_logger("rag.mineru")

# MinerU API 基础地址
_BASE_URL = "https://mineru.net"

# 轮询参数
_POLL_INTERVAL = 3.0  # 轮询间隔（秒）
_POLL_TIMEOUT = 180.0  # 最大轮询时间（秒）
_POLL_INITIAL_DELAY = 5.0  # 上传后等待系统处理的初始延迟（秒）

# 缓存目录
_CACHE_DIR = STORAGE_TEMP_DIR / "mineru"


class MinerUClient:
    """MinerU 文档解析客户端（同步）"""

    def __init__(self, token: Optional[str] = None) -> None:
        self._token = token or get_settings().MINERU_TOKEN
        self._client = httpx.Client(timeout=60.0)

    @property
    def available(self) -> bool:
        """是否配置了 MinerU Token"""
        return bool(self._token)

    def _headers(self, *, json: bool = True) -> dict[str, str]:
        h = {"Authorization": f"Bearer {self._token}"}
        if json:
            h["Content-Type"] = "application/json"
        return h

    def parse_file(self, file_path: Path) -> str:
        """解析本地文件，返回 Markdown 文本

        流程：申请上传链接 → PUT 上传 → 轮询 → 下载 zip → 提取 full.md

        Args:
            file_path: 本地文件路径（PDF/DOC/DOCX 等）

        Returns:
            Markdown 文本

        Raises:
            RuntimeError: API 调用失败 / 超时 / 解析失败
        """
        if not self.available:
            raise RuntimeError("MinerU Token 未配置，请在 .env.dev 中设置 MINERU_TOKEN")

        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        # 1. 检查缓存
        cached = self._read_cache(file_path)
        if cached is not None:
            logger.info(f"MinerU 缓存命中: {file_path.name}")
            return cached

        logger.info(f"MinerU 开始解析: {file_path.name} ({file_path.stat().st_size / 1024:.0f} KB)")

        # 2. 申请上传链接
        batch_id, upload_url = self._request_upload(file_path.name)

        # 3. PUT 上传文件
        self._upload_file(file_path, upload_url)

        # 4. 轮询解析结果
        zip_url = self._poll_result(batch_id)

        # 5. 下载 zip → 提取 full.md
        markdown = self._download_and_extract(zip_url)

        # 6. 写缓存
        self._write_cache(file_path, markdown)

        logger.info(f"MinerU 解析完成: {file_path.name} → {len(markdown)} 字符")
        return markdown

    def _request_upload(self, filename: str) -> tuple[str, str]:
        """申请文件上传链接

        Returns:
            (batch_id, upload_url)
        """
        url = f"{_BASE_URL}/api/v4/file-urls/batch"
        payload = {
            "files": [{"name": filename}],
            "model_version": "vlm",
        }
        resp = self._client.post(url, json=payload, headers=self._headers())
        data = resp.json()
        if data.get("code") != 0:
            raise RuntimeError(f"MinerU 申请上传失败: {data.get('msg', 'unknown')}")

        result = data["data"]
        batch_id = result["batch_id"]
        file_urls = result["file_urls"]
        if not file_urls:
            raise RuntimeError("MinerU 未返回上传链接")

        logger.info(f"MinerU 上传链接已获取: batch_id={batch_id}")
        return batch_id, file_urls[0]

    def _upload_file(self, file_path: Path, upload_url: str) -> None:
        """PUT 上传文件到指定链接"""
        with open(file_path, "rb") as f:
            resp = self._client.put(upload_url, content=f.read())
        if resp.status_code != 200:
            raise RuntimeError(
                f"MinerU 文件上传失败: HTTP {resp.status_code}"
            )
        logger.info(f"MinerU 文件已上传: {file_path.name}")

    def _poll_result(self, batch_id: str) -> str:
        """轮询批量解析结果，返回 full_zip_url

        批量上传查询接口：GET /extract-results/batch/{batch_id}
        响应格式：data.extract_result[0].state / full_zip_url

        Raises:
            RuntimeError: 超时或解析失败
        """
        url = f"{_BASE_URL}/api/v4/extract-results/batch/{batch_id}"
        # 上传后系统需要时间扫描并提交解析任务，等待初始延迟
        time.sleep(_POLL_INITIAL_DELAY)
        deadline = time.monotonic() + _POLL_TIMEOUT

        while time.monotonic() < deadline:
            resp = self._client.get(url, headers=self._headers(json=False))
            data = resp.json()
            if data.get("code") != 0:
                msg = data.get("msg", "unknown")
                # 系统尚未处理完上传文件，继续重试
                if "not found" in msg or "expire" in msg or "not exist" in msg:
                    logger.info(f"MinerU 等待系统处理中... ({msg})")
                    time.sleep(_POLL_INTERVAL)
                    continue
                raise RuntimeError(f"MinerU 查询失败: {msg}")

            # 批量查询响应：data.extract_result 是数组
            results = data.get("data", {}).get("extract_result", [])
            if not results:
                logger.info("MinerU 等待系统处理中... (extract_result 为空)")
                time.sleep(_POLL_INTERVAL)
                continue

            result = results[0]  # 单文件上传，取第一个
            state = result.get("state", "")

            if state == "done":
                zip_url = result.get("full_zip_url")
                if not zip_url:
                    raise RuntimeError("MinerU 解析完成但未返回 zip_url")
                logger.info(f"MinerU 解析完成: batch_id={batch_id}")
                return zip_url

            if state == "failed":
                err_msg = result.get("err_msg", "未知原因")
                raise RuntimeError(f"MinerU 解析失败: {err_msg}")

            # pending / running / converting → 继续等待
            logger.info(f"MinerU 解析中... state={state}")
            time.sleep(_POLL_INTERVAL)

        raise RuntimeError(f"MinerU 解析超时（{_POLL_TIMEOUT}s）")

    def _download_and_extract(self, zip_url: str) -> str:
        """下载 zip 包并提取 full.md 内容"""
        resp = self._client.get(zip_url)
        if resp.status_code != 200:
            raise RuntimeError(f"MinerU zip 下载失败: HTTP {resp.status_code}")

        # 从内存中解压，找 full.md
        with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
            for name in zf.namelist():
                if name.endswith("full.md"):
                    return zf.read(name).decode("utf-8")

        raise RuntimeError("MinerU zip 包中未找到 full.md")

    # ------------------------------------------------------------------
    # 缓存
    # ------------------------------------------------------------------

    def _cache_path(self, file_path: Path) -> Path:
        """缓存文件路径"""
        return _CACHE_DIR / f"{file_path.stem}.md"

    def _read_cache(self, file_path: Path) -> Optional[str]:
        """读缓存（源文件未修改时有效）"""
        cache = self._cache_path(file_path)
        if not cache.exists():
            return None
        # 源文件修改时间 > 缓存修改时间 → 缓存过期
        if file_path.stat().st_mtime > cache.stat().st_mtime:
            return None
        return cache.read_text(encoding="utf-8").strip() or None

    def _write_cache(self, file_path: Path, markdown: str) -> None:
        """写缓存"""
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache = self._cache_path(file_path)
        cache.write_text(markdown, encoding="utf-8")


# 全局单例
_client: Optional[MinerUClient] = None


def get_mineru_client() -> MinerUClient:
    """获取全局 MinerU 客户端单例"""
    global _client
    if _client is None:
        _client = MinerUClient()
    return _client
