import hashlib
import json
from pathlib import Path
from typing import Dict, List, Tuple
from knowledge_agent.core.config import (
    RAW_DOCS_DIR,
    VECTOR_DB_DIR,
    LOGS_DIR,
    MD5_RECORD_FILE,
)

# 确保核心目录存在
RAW_DOCS_DIR.mkdir(parents=True, exist_ok=True)
VECTOR_DB_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# 支持的文档格式
SUPPORTED_EXTENSIONS = {".pdf", ".md", ".html", ".mdx"}


def get_file_md5(file_path: Path) -> str:
    """计算文件的 MD5 值"""
    md5_obj = hashlib.md5()
    with open(file_path, "rb") as f:
        while chunk := f.read(4096):
            md5_obj.update(chunk)
    return md5_obj.hexdigest()


def get_file_md5_safe(file_path: Path) -> str | None:
    """安全计算文件 MD5，失败返回 None"""
    try:
        return get_file_md5(file_path)
    except Exception as e:
        print(f"计算 MD5 失败 {file_path}: {e}")
        return None


def load_md5_record() -> Dict[str, str]:
    """读取本地保存的文件-MD5 映射记录"""
    if not MD5_RECORD_FILE.exists():
        return {}
    try:
        with open(MD5_RECORD_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"读取 MD5 记录失败：{e}")
        return {}


def save_md5_record(record: Dict[str, str]):
    """将最新的文件 MD5 字典写入 JSON 文件持久化"""
    with open(MD5_RECORD_FILE, "w", encoding="utf-8") as f:
        json.dump(record, f, ensure_ascii=False, indent=2)


def scan_supported_files(directory: Path = RAW_DOCS_DIR) -> List[Path]:
    """递归扫描目录下所有支持的文档文件"""
    files = []
    for ext in SUPPORTED_EXTENSIONS:
        files.extend(directory.rglob(f"*{ext}"))
    return files


def build_new_record(directory: Path = RAW_DOCS_DIR) -> Dict[str, str]:
    """扫描目录下所有支持文件，构建最新的文件名-MD5 映射"""
    new_record = {}
    for file_path in scan_supported_files(directory):
        file_md5 = get_file_md5_safe(file_path)
        if file_md5:
            # 使用相对路径作为 key，避免子目录下同名文件冲突
            rel_path = file_path.relative_to(directory).as_posix()
            new_record[rel_path] = file_md5
    return new_record


def get_file_changes(old_record: Dict[str, str], directory: Path = RAW_DOCS_DIR) -> Tuple[List[str], List[str], List[str]]:
    """
    对比磁盘真实文件与历史 MD5 记录，返回三类变更文件
    :return: (新增文件列表, 修改文件列表, 删除文件列表)
    """
    new_record = build_new_record(directory)

    new_files = [fname for fname in new_record if fname not in old_record]
    modified_files = [
        fname for fname in new_record
        if fname in old_record and old_record[fname] != new_record[fname]
    ]
    deleted_files = [fname for fname in old_record if fname not in new_record]

    return new_files, modified_files, deleted_files


if __name__ == "__main__":
    # 读取旧记录
    record = load_md5_record()
    print("当前已有文件 MD5 记录：", record)

    # 检测文件变动
    new, modify, delete = get_file_changes(record)
    print("新增文件：", new)
    print("修改文件：", modify)
    print("已删除文件：", delete)

    # 更新并保存最新记录
    new_record = build_new_record()
    save_md5_record(new_record)
    print("MD5 记录已更新保存！")