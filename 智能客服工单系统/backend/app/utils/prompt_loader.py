"""提示词管理：从 prompts/ 目录加载，支持 {context} 等模板变量。

对应模板的 prompts/ 哲学：提示词独立成文件，可评审、可版本化。
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from app.config import get_settings

PROMPT_EXT = ".md"


@lru_cache
def load_prompt(name: str) -> str:
    """加载 prompts/{name}.md 原始内容。"""
    s = get_settings()
    path = Path(s.prompts_dir) / f"{name}{PROMPT_EXT}"
    if not path.exists():
        raise FileNotFoundError(f"提示词文件不存在: {path}")
    return path.read_text(encoding="utf-8")


def render_prompt(name: str, **kwargs) -> str:
    """加载并渲染：用 kwargs 替换 {placeholder}。"""
    template = load_prompt(name)
    try:
        return template.format(**kwargs)
    except KeyError as e:
        raise ValueError(f"提示词 {name} 缺少模板变量: {e}") from e
