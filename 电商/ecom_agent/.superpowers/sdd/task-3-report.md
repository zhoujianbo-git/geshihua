# Task 3 Report: 飞书告警 + diff 落库

> **状态**: NEEDS_CONTEXT（测试未全过，未 commit）
> **分支**: `feat/m5-sync-agent`（BASE = 0201afe）
> **执行日期**: 2026-08-06

## 1. 实际创建的文件列表

| 文件 | 状态 | 说明 |
|---|---|---|
| `ecom_agent/core/sync_alert/__init__.py` | 已创建 | 逐字照搬 brief |
| `ecom_agent/core/sync_alert/feishu_alert.py` | 已创建 | 逐字照搬 brief（save_diffs + push_diff_alert） |
| `ecom_agent/tests/test_sync_alert.py` | 已创建 | 逐字照搬 brief（3 个测试） |

> 三个文件均**逐字照搬** task-3-brief.md，未做任何增删改。

## 2. 测试命令 + 输出

命令（在 `c:\Users\32584\Desktop\电商\ecom_agent` 下执行）：

```
pytest tests/test_sync_alert.py -v
```

输出摘要：

```
tests/test_sync_alert.py::test_save_diffs PASSED                         [ 33%]
tests/test_sync_alert.py::test_push_alert_no_webhook FAILED              [ 66%]
tests/test_sync_alert.py::test_push_alert_low_no_call FAILED             [100%]

FAILED tests/test_sync_alert.py::test_push_alert_no_webhook - AttributeError: <class 'config.settings.Settings'> has no attribute 'FEISHU_WEBHOOK_URL'
FAILED tests/test_sync_alert.py::test_push_alert_low_no_call - AttributeError: <class 'config.settings.Settings'> has no attribute 'FEISHU_WEBHOOK_URL'
=================== 2 failed, 1 passed, 2 warnings in 2.63s ===================
```

- 通过：`test_save_diffs`（save_diffs 落库逻辑正确，2 条写入 + severity="high" 断言通过）
- 失败：`test_push_alert_no_webhook`、`test_push_alert_low_no_call` —— **同一根因**。

## 3. commit hash

**未 commit**。brief 约束“测试全过才能 commit”，当前 2/3 失败，故未执行 `git add` / `git commit`。三个文件以未暂存状态留在工作区，待用户决策修复方案后再 commit。

## 4. 根因分析（证据已验证，非猜测）

### 4.1 这不是“settings 缺字段”

`FEISHU_WEBHOOK_URL` 字段**确实存在**于 `ecom_agent/config/settings.py` 第 34 行：

```python
# 飞书售后群机器人 webhook
FEISHU_WEBHOOK_URL: str = ""
```

且 `.env.dev` 第 20 行覆盖为真实 webhook URL：

```
FEISHU_WEBHOOK_URL=https://open.feishu.cn/open-apis/bot/v2/hook/xxxxxxxx
```

所以 brief「特别注意」里设想的“settings 缺这个字段”场景**不成立**。

### 4.2 真正根因：pydantic v2 + 类级 monkeypatch 不兼容

brief 的测试代码对 **类** 做 monkeypatch：

```python
monkeypatch.setattr(Settings, "FEISHU_WEBHOOK_URL", "")
```

但 pydantic v2 的 `BaseSettings` **不会把字段默认值保留为类级属性**——字段值只在实例化时写入实例 `__dict__`。因此 `Settings` 类本身没有 `FEISHU_WEBHOOK_URL` 属性，`monkeypatch.setattr`（默认 `raising=True`）找不到目标 → 抛 `AttributeError`。

验证证据（`python -c` 实测）：

```
class has attr: False
instance value: 'https://open.feishu.cn/open-apis/bot/v2/hook/xxxxxxxx'
instance dict has key: True
```

- `hasattr(Settings, "FEISHU_WEBHOOK_URL")` → `False`（类级无此属性）
- `get_settings()`（`@lru_cache` 单例）实例 `__dict__` 里持有真实 URL
- 实例属性优先于类属性，即使强行给类塞一个属性，`push_diff_alert` 读到的仍是实例里的真实 URL

### 4.3 一个危险的“伪修复”陷阱（务必避免）

有人可能想用 `monkeypatch.setattr(Settings, "FEISHU_WEBHOOK_URL", "", raising=False)` 绕过 AttributeError。**这会通过测试收集阶段，但实际是有害的**：因为 `get_settings()` 返回的是已缓存的实例，实例 `__dict__` 仍是真实 URL，`push_diff_alert` 会真的对售后群 webhook 发起 HTTP POST，往群里发“🚨 对账异常告警”垃圾消息。本任务 brief 的 `test_push_alert_no_webhook` 意图正是验证“URL 为空 → 跳过告警不发请求”，用 `raising=False` 会**完全绕过该意图并产生真实副作用**。请勿采纳。

## 5. 待用户决策的修复方案（候选）

我**未实现任何一项**，以下供决策（均偏离 brief 逐字代码，需用户拍板）：

### 方案 A（推荐，最小改动，1 行 ×2）

把 monkeypatch 目标从“类”改为“缓存的实例”：

```python
# test_push_alert_no_webhook
from config.settings import get_settings
monkeypatch.setattr(get_settings(), "FEISHU_WEBHOOK_URL", "")

# test_push_alert_low_no_call
from config.settings import get_settings
monkeypatch.setattr(get_settings(), "FEISHU_WEBHOOK_URL", "http://fake")
```

- `get_settings()` 是 `@lru_cache`，返回同一个实例；patch 实例 `__dict__` → `push_diff_alert` 内 `s = get_settings()` 读到 patch 后的值。
- `test_push_alert_no_webhook`：url="" → 早返回，无网络调用，**真正达成测试意图**且不发垃圾消息。
- `test_push_alert_low_no_call`：url="http://fake"（truthy）但 severity="low" → high/medium 均空 → 早返回；`called==[]` 断言成立。httpx monkeypatch 不被触发但无害。
- 副作用：patch 的是全局缓存实例，函数级 monkeypatch 会在测试结束自动 undo（恢复实例属性）；由于 `@lru_cache` 实例持续存活，undo 后实例属性恢复为真实 URL——不影响后续 `test_save_diffs`（不读 webhook）。
- 改动量：测试文件内 2 行（import + setattr 各算），生产代码与 settings.py 零改动。

### 方案 B（环境变量 + 清缓存）

```python
monkeypatch.setenv("FEISHU_WEBHOOK_URL", "")
get_settings.cache_clear()
```

- 更贴近“从无 URL 的环境加载”语义，但 `cache_clear()` 是全局操作，若测试顺序/并行执行可能波及读 `SYNC_DB_PATH` 等其它依赖 `get_settings()` 的用例，隔离性弱于方案 A。
- 改动量同样小，但语义侵入性更高。

### 方案 C（monkeypatch get_settings 工厂）

```python
import core.sync_alert.feishu_alert as fa
monkeypatch.setattr(fa, "get_settings", lambda: SimpleNamespace(FEISHU_WEBHOOK_URL=""))
```

- 最解耦，但 stub 对象需保证字段齐全（当前只读 webhook 一个字段，可接受）。
- 偏离 brief 测试代码较多，且对 `test_push_alert_low_no_call` 仍需同法处理。

## 6. 自我审查发现

1. **三个文件均逐字照搬 brief**，无擅自增删。
2. **未创建 brief 未列出的文件**（YAGNI）。
3. **未修改 settings.py**（跨 Task，且字段本就存在，无需加）。
4. **未 commit**：2/3 测试失败，符合“测试全过才能 commit”约束。
5. `save_diffs` 落库逻辑经 `test_save_diffs` 验证正确（2 条写入、severity 排序、commit/close 流程均 OK）。
6. `push_diff_alert` 生产代码本身**未被执行到**（两个相关测试在 monkeypatch 阶段即失败，未进入函数体）。因此 `push_diff_alert` 的 high/medium 分支、httpx 调用、异常捕获逻辑**尚无测试覆盖**——待修复 monkeypatch 后才能间接验证。

## 7. 状态

**NEEDS_CONTEXT** —— 需用户在方案 A/B/C 中选定一个，我再据此修改 `tests/test_sync_alert.py`（生产代码 `feishu_alert.py` 与 `settings.py` 均无需改动），重跑 3 个测试全过后按 brief 的 commit message `feat(sync): Task3 add feishu alert + diff persistence` 提交。

## 8. 验证清单

- [x] 2 个文件创建（`__init__.py` / `feishu_alert.py`）
- [x] 1 个测试文件创建（`tests/test_sync_alert.py`）
- [ ] `pytest tests/test_sync_alert.py -v` 3 个测试全过 —— **当前 1 过 2 败，根因见第 4 节**
- [ ] `git add` 用具体文件名 —— 待测试全过后执行
- [ ] commit message 是 `feat(sync): Task3 ...` —— 待测试全过后执行

## 9. 修复后结果

> **状态**: DONE（测试全过，已 commit）
> **修复方案**: 方案 A（patch 缓存实例而非类）
> **执行日期**: 2026-08-06

### 9.1 修复内容

按 brief 方案 A，仅修改 `tests/test_sync_alert.py` 两个失败用例的 monkeypatch 目标，把对**类** `Settings` 的 patch 改为对 `get_settings()` 返回的**缓存实例**的 patch。生产代码 `feishu_alert.py` 与 `config/settings.py` **零改动**。`test_save_diffs` 未动。

| 测试 | 原代码 | 修复后 |
|---|---|---|
| `test_push_alert_no_webhook` | `monkeypatch.setattr(Settings, "FEISHU_WEBHOOK_URL", "")` | `monkeypatch.setattr(get_settings(), "FEISHU_WEBHOOK_URL", "")` |
| `test_push_alert_low_no_call` | `monkeypatch.setattr(Settings, "FEISHU_WEBHOOK_URL", "http://fake")` | `monkeypatch.setattr(get_settings(), "FEISHU_WEBHOOK_URL", "http://fake")` |

两处 import 同步从 `from config.settings import Settings` 改为 `from config.settings import get_settings`。未用 `raising=False` 绕过（避免向飞书群发真实垃圾告警）。

### 9.2 测试输出

```
tests/test_sync_alert.py::test_save_diffs PASSED                         [ 33%]
tests/test_sync_alert.py::test_push_alert_no_webhook PASSED              [ 66%]
tests/test_sync_alert.py::test_push_alert_low_no_call PASSED             [100%]
======================== 3 passed, 2 warnings in 1.68s ========================
```

3 个测试全过。

### 9.3 commit

```
ba777d5 feat(sync): Task3 add feishu alert + diff persistence
```

- `git add core/sync_alert/ tests/test_sync_alert.py`
- 3 files changed, 123 insertions(+)
- 分支: `feat/m5-sync-agent`

### 9.4 验证清单（更新）

- [x] `tests/test_sync_alert.py` 两个 monkeypatch 改为 patch 实例
- [x] `pytest tests/test_sync_alert.py -v` 3 个测试全过
- [x] `git add core/sync_alert/ tests/test_sync_alert.py`
- [x] commit message 是 `feat(sync): Task3 add feishu alert + diff persistence`

### 9.5 concerns

无。`@lru_cache` 实例在测试结束后由 monkeypatch 自动 undo 属性，恢复为 `.env.dev` 的真实 URL；由于 `test_save_diffs` 不读 webhook 字段，不受影响。
