# Task 3 Brief: 飞书告警 + diff 落库

> **项目位置**: `c:\Users\32584\Desktop\电商\ecom_agent`
> **分支**: `feat/m5-sync-agent` (BASE = 0201afe，Task 2 已完成)
> **语言**: 中文注释、中文 commit message

## 全局约束

- 飞书用 webhook 告警（不做多维表格同步，MVP 阶段）
- high 级 @所有人，medium 级普通文本，low 级跳过
- 沿用 ecom_agent 惯例：`config.log_config.get_logger()`、`config.settings.get_settings()`
- Task 1/2 已完成：`core/sync_data/`（含 `ReconcileDiffRecord` ORM、`get_db_session`/`init_db`）和 `core/reconcile/base.ReconcileDiff` 可用

## 文件清单

- Create: `ecom_agent/core/sync_alert/__init__.py`
- Create: `ecom_agent/core/sync_alert/feishu_alert.py`
- Test: `ecom_agent/tests/test_sync_alert.py`

## 接口契约

- Consumes: `list[ReconcileDiff]`
- Produces: `save_diffs(diffs) -> int`（落库返回条数）
- Produces: `async push_diff_alert(diffs, day=None) -> None`（推送飞书）

## Step 1: 告警 + 落库 (`__init__.py` + `feishu_alert.py`)

`__init__.py`:
```python
"""M5 同步告警"""
```

`feishu_alert.py`:
```python
"""飞书 webhook 告警 + diff 落库

high：@所有人；medium：普通文本；low：跳过
"""
from __future__ import annotations
import json
from datetime import date
from typing import Optional
import httpx
from config.log_config import get_logger
from config.settings import get_settings
from core.reconcile.base import ReconcileDiff
from core.sync_data.db import get_db_session
from core.sync_data.models import ReconcileDiffRecord

logger = get_logger("sync.alert")


def save_diffs(diffs: list[ReconcileDiff]) -> int:
    """diff 落库，返回条数"""
    if not diffs:
        return 0
    session = get_db_session()
    try:
        for d in diffs:
            rec = ReconcileDiffRecord(
                rule=d.rule, platform=d.platform, diff_key=d.diff_key,
                diff_type=d.diff_type, expected=d.expected, actual=d.actual,
                severity=d.severity, detail=json.dumps(d.detail, ensure_ascii=False),
            )
            session.add(rec)
        session.commit()
        return len(diffs)
    finally:
        session.close()


async def push_diff_alert(diffs: list[ReconcileDiff], day: Optional[date] = None) -> None:
    """推送 diff 飞书告警"""
    s = get_settings()
    url = s.FEISHU_WEBHOOK_URL
    if not url:
        logger.warning("FEISHU_WEBHOOK_URL 未配置，跳过告警")
        return

    high = [d for d in diffs if d.severity == "high"]
    medium = [d for d in diffs if d.severity == "medium"]
    if not high and not medium:
        return

    day_str = day.isoformat() if day else "最近"

    if high:
        lines = [f"🚨【对账异常告警 - {day_str}】共 {len(high)} 条 high 级差异："]
        for d in high[:5]:
            lines.append(f"- [{d.platform}] {d.diff_key}: {d.diff_type}（{d.detail.get('reason','')}）")
        if len(high) > 5:
            lines.append(f"...还有 {len(high)-5} 条")
        payload = {"msg_type": "text", "content": {"text": "\n".join(lines)}, "at": {"isAtAll": True}}
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(url, json=payload)
                logger.info(f"飞书告警推送 status={resp.status_code}")
        except Exception as e:
            logger.error(f"飞书告警异常: {e}")

    if medium:
        lines = [f"⚠️【对账观察 - {day_str}】共 {len(medium)} 条 medium 级差异："]
        for d in medium[:3]:
            lines.append(f"- [{d.platform}] {d.diff_key}: {d.detail.get('reason','')}")
        payload = {"msg_type": "text", "content": {"text": "\n".join(lines)}}
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(url, json=payload)
                logger.info(f"飞书观察推送 status={resp.status_code}")
        except Exception as e:
            logger.error(f"飞书观察异常: {e}")
```

## Step 2: 测试 + 跑通 + commit

`tests/test_sync_alert.py`:
```python
import pytest
from datetime import date
from core.reconcile.base import ReconcileDiff
from core.sync_alert.feishu_alert import save_diffs, push_diff_alert
from core.sync_data.db import init_db, get_db_session
from core.sync_data.models import ReconcileDiffRecord


def test_save_diffs(tmp_path):
    init_db(str(tmp_path / "test.db"))
    diffs = [
        ReconcileDiff(rule="order_vs_payment", platform="amazon", diff_key="O1",
                      diff_type="missing_payment", severity="high", detail={"reason":"test"}),
        ReconcileDiff(rule="ad_roas", platform="google_ads", diff_key="SKU-A01",
                      diff_type="low_roas", severity="medium", detail={"reason":"观察"}),
    ]
    count = save_diffs(diffs)
    assert count == 2
    session = get_db_session()
    recs = session.query(ReconcileDiffRecord).all()
    assert len(recs) == 2
    assert recs[0].severity == "high"
    session.close()


@pytest.mark.asyncio
async def test_push_alert_no_webhook(monkeypatch):
    from config.settings import Settings
    monkeypatch.setattr(Settings, "FEISHU_WEBHOOK_URL", "")
    diffs = [ReconcileDiff(rule="x",platform="x",diff_key="x",diff_type="x",severity="high")]
    await push_diff_alert(diffs, day=date(2026,7,15))


@pytest.mark.asyncio
async def test_push_alert_low_no_call(monkeypatch):
    from config.settings import Settings
    monkeypatch.setattr(Settings, "FEISHU_WEBHOOK_URL", "http://fake")
    diffs = [ReconcileDiff(rule="x",platform="x",diff_key="x",diff_type="x",severity="low")]
    called = []
    async def _fake_post(*a, **kw):
        called.append(1)
    import httpx
    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)
    await push_diff_alert(diffs, day=date(2026,7,15))
    assert called == []
```

Run: `pytest ecom_agent/tests/test_sync_alert.py -v`
Expected: 3 个测试全过

Commit:
```bash
cd ecom_agent
git add core/sync_alert/ tests/test_sync_alert.py
git commit -m "feat(sync): Task3 add feishu alert + diff persistence"
```

## 报告要求

完成后写报告到 `.superpowers/sdd/task-3-report.md`，包含：
1. 实际创建的文件列表
2. 测试命令 + 输出（3 个测试全过的摘要）
3. commit hash
4. 自我审查发现（如有）
5. 状态（DONE / DONE_WITH_CONCERNS / NEEDS_CONTEXT / BLOCKED）

返回给我时只给：状态、commit hash、一行测试摘要、concerns（如有）。

## 注意事项

- `FEISHU_WEBHOOK_URL` 字段可能不在 settings 里——如果不在，测试 `test_push_alert_no_webhook` 会失败。这时**不要瞎猜**：在 report 里标 NEEDS_CONTEXT，说明 settings 缺这个字段，让我决定怎么加（可能要在 Task 1 的 settings 里补，但 Task 1 已 commit，这里要权衡）。
- 不要擅自给 settings.py 加字段（YAGNI + 跨 task 修改需协调）。
