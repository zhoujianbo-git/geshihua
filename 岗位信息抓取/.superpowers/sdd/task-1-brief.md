## Task 1: 项目脚手架与配置加载

**Files:**
- Create: `requirements.txt`、`.env.example`、`config.yaml`、`.gitignore`、`src/jobs/__init__.py`、`src/jobs/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `load_config() -> dict`（合并 `.env` 与 `config.yaml`，键见下）

- [ ] **Step 1: 创建 `.gitignore`**

```gitignore
# Python
__pycache__/
*.pyc
*.pyo
.pytest_cache/
.venv/
venv/

# Secrets
.env

# Runtime artifacts
output/
profiles/
```

- [ ] **Step 2: 创建 `requirements.txt`**

```
playwright>=1.45
openai>=1.30
pyyaml>=6.0
python-dotenv>=1.0
pytest>=8.0
```

- [ ] **Step 3: 创建 `.env.example`**

```env
DEEPSEEK_API_KEY=sk-your-key-here
DEEPSEEK_BASE_URL=https://api.deepseek.com
OUTPUT_DIR=output
PROFILE_DIR=profiles
```

- [ ] **Step 4: 创建 `config.yaml`**

```yaml
# 每平台抓取上限
limit_per_platform: 30
# 请求间随机延迟(秒) [min, max]
delay_range: [1.5, 4.0]
# 去重相似度阈值(0-1)
dedup_threshold: 0.85
# DeepSeek 模型
deepseek_model: deepseek-chat
# 各平台配置(具体 xhr_endpoint 经现场探查后填入)
platforms:
  boss:
    login_url: https://login.zhipin.com/
    search_url: https://www.zhipin.com/web/geek/job?query={q}&city={city}
    xhr_endpoint_pattern: ""
  zhaopin:
    login_url: https://passport.zhaopin.com/
    search_url: https://sou.zhaopin.com/?kw={q}&jl={city}
    xhr_endpoint_pattern: "fe-api.zhaopin.com"
  job51:
    login_url: https://login.51job.com/
    search_url: https://we.51job.com/pc/search?keyword={q}&jobArea={city}
    xhr_endpoint_pattern: ""
  liepin:
    login_url: https://login.liepin.com/
    search_url: https://www.liepin.com/zhaopin/?key={q}&dqs={city}
    xhr_endpoint_pattern: "api-c.liepin.com"
    detail_url: https://www.liepin.com/lptjob/{job_id}
```

- [ ] **Step 5: 创建 `src/jobs/__init__.py`（空）与 `tests/__init__.py`（空）**

- [ ] **Step 5b: 安装依赖（一次性，后续任务复用）**

Run: `pip install -r requirements.txt`
Expected: 安装 playwright/openai/pyyaml/python-dotenv/pytest 成功。

- [ ] **Step 6: 写失败测试 `tests/test_config.py`**

```python
import os
from src.jobs.config import load_config

def test_load_config_merges_env_and_yaml(tmp_path, monkeypatch):
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(
        "limit_per_platform: 5\n"
        "dedup_threshold: 0.9\n"
        "platforms:\n"
        "  liepin:\n"
        "    detail_url: https://www.liepin.com/lptjob/{job_id}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.chdir(tmp_path)  # 让 load_dotenv() 在临时目录找 .env（此处无 .env，不污染）

    cfg = load_config(config_path=str(cfg_file))

    assert cfg["limit_per_platform"] == 5
    assert cfg["dedup_threshold"] == 0.9
    assert cfg["deepseek_api_key"] == "test-key"
    assert cfg["platforms"]["liepin"]["detail_url"] == "https://www.liepin.com/lptjob/{job_id}"
```

- [ ] **Step 7: 运行测试确认失败**

Run: `python -m pytest tests/test_config.py -v`
Expected: FAIL（`ModuleNotFoundError: src.jobs.config`）

- [ ] **Step 8: 实现 `src/jobs/config.py`**

```python
import os
import yaml
from dotenv import load_dotenv

_DEFAULT_CONFIG_PATH = "config.yaml"


def load_config(config_path: str = _DEFAULT_CONFIG_PATH) -> dict:
    load_dotenv()
    with open(config_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    cfg["deepseek_api_key"] = os.getenv("DEEPSEEK_API_KEY")
    cfg["deepseek_base_url"] = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    cfg["output_dir"] = os.getenv("OUTPUT_DIR", "output")
    cfg["profile_dir"] = os.getenv("PROFILE_DIR", "profiles")
    return cfg
```

- [ ] **Step 9: 运行测试确认通过**

Run: `python -m pytest tests/test_config.py -v`
Expected: PASS

- [ ] **Step 10: 提交**

```bash
git add .gitignore requirements.txt .env.example config.yaml src/jobs/__init__.py src/jobs/config.py tests/__init__.py tests/test_config.py
git commit -m "feat: 项目脚手架与配置加载"
```

---

