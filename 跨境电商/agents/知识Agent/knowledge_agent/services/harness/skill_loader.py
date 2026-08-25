"""
Skill 文档加载器
读取 .agents/skills/ 下的 Skill 定义文件，解析为结构化配置供 Agent 使用
"""

import re
from pathlib import Path
from typing import Dict, List

# Skill 文件存放目录（项目根目录/.agents/skills/）
SKILL_DIR = Path(__file__).parent.parent.parent.parent.parent.parent / ".agents" / "skills"


def load_skill(skill_name: str) -> Dict:
    """
    加载指定 Skill 文档并解析为结构化配置

    Args:
        skill_name: Skill 名称（如 "rag-harness-knowledge-qa"）

    Returns:
        {
            "name": "rag-harness-knowledge-qa",
            "content": "完整 Markdown 内容",
            "tools": ["intent_classify", "query_rewrite", ...],
            "steps": ["Step 1: 权限获取", "Step 2: 意图识别", ...],
        }
    """
    skill_file = SKILL_DIR / f"{skill_name}.md"
    if not skill_file.exists():
        raise FileNotFoundError(f"Skill 文档不存在: {skill_file}")

    content = skill_file.read_text(encoding="utf-8")

    return {
        "name": skill_name,
        "content": content,
        "tools": _extract_tool_names(content),
        "steps": _extract_steps(content),
    }


def get_skill_for_intent(intent: str) -> str:
    """
    根据意图类型选择对应的 Skill 文档

    Args:
        intent: 意图分类结果

    Returns:
        Skill 名称
    """
    SKILL_MAP = {
        "factual_qa":   "rag-harness-knowledge-qa",
        "procedural":   "rag-harness-knowledge-qa",
        "comparison":   "rag-harness-knowledge-qa",
        "data_query":   "rag-harness-knowledge-qa",
        "troubleshoot": "rag-harness-knowledge-qa",
        "multi_turn":   "rag-harness-knowledge-qa",
        "chitchat":     "rag-harness-chitchat",
    }
    return SKILL_MAP.get(intent, "rag-harness-knowledge-qa")


def list_skills() -> List[Dict]:
    """列出所有可用的 Skill 文档"""
    if not SKILL_DIR.exists():
        return []

    skills = []
    for f in sorted(SKILL_DIR.glob("*.md")):
        content = f.read_text(encoding="utf-8")
        first_line = content.strip().split("\n")[0] if content.strip() else ""
        description = first_line.lstrip("# ").strip()
        skills.append({
            "name": f.stem,
            "file": str(f),
            "description": description,
        })
    return skills


def _extract_tool_names(content: str) -> List[str]:
    """从 Skill Markdown 中提取可用工具列表"""
    pattern = re.compile(r'-\s*`(\w+)`\s*[—\-]')
    return pattern.findall(content)


def _extract_steps(content: str) -> List[str]:
    """从 Skill Markdown 中提取执行步骤"""
    pattern = re.compile(r'###\s+(Step\s+\d+:\s+.+)')
    return pattern.findall(content)
