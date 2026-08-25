from pathlib import Path
import hashlib
import json
# 当前文件往上4层 = 项目根目录
BASE_DIR = Path(__file__).parent.parent.parent.parent
# 核心业务目录
RAW_DOCS_DIR = BASE_DIR / "data" / "knowledge" / "raw_docs"
VECTOR_DB_DIR = BASE_DIR / "data" / "knowledge" / "vector_db"
LOGS_DIR = BASE_DIR / "data" / "knowledge" / "logs"
# MD5记录保存文件（存在logs下，记录每个文件的md5值）
MD5_RECORD_FILE = LOGS_DIR / "file_md5_record.json"
# 不存在则自动创建所有文件夹
RAW_DOCS_DIR.mkdir(parents=True, exist_ok=True)
VECTOR_DB_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

def get_file_md5(file_path: Path) -> str:
    """计算文件的md5值"""
    md5_obj = hashlib.md5()
    # 二进制分块读取文件
    with open(file_path, "rb") as f:
        while chunk := f.read(4096):
            md5_obj.update(chunk)
    return md5_obj.hexdigest()

def load_md5_record() -> dict:
    """读取本地保存的文件-md5映射记录，无文件返回空字典"""
    if not MD5_RECORD_FILE.exists():
        return {}
    with open(MD5_RECORD_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_md5_record(record: dict):
    """将最新的文件md5字典写入json文件持久化"""
    with open(MD5_RECORD_FILE, "w", encoding="utf-8") as f:
        json.dump(record, f, ensure_ascii=False, indent=2)

def get_file_changes(old_record: dict) -> tuple[list, list, list]:
    """
    对比磁盘真实PDF与历史md5记录，返回三类变更文件
    :param old_record: 上次保存的md5字典 {文件名: md5}
    :return: new_files(新增), modified_files(修改), deleted_files(删除)
    """
    new_record = {}
    # 遍历raw_docs下所有pdf
    all_pdf = list(RAW_DOCS_DIR.glob("*.pdf"))
    for pdf in all_pdf:
        file_name = pdf.name
        file_md5 = get_file_md5(pdf)
        new_record[file_name] = file_md5

    new_files = []       # 全新上传的文件
    modified_files = []  # 文件内容被修改
    deleted_files = []   # 本地已删除的旧文件

    # 1. 找出新增/修改文件
    for fname, md5_val in new_record.items():
        if fname not in old_record:
            new_files.append(fname)
        elif old_record[fname] != md5_val:
            modified_files.append(fname)

    # 2. 找出被删除的文件（历史记录有，现在磁盘没有）
    for fname in old_record.keys():
        if fname not in new_record:
            deleted_files.append(fname)

    return new_files, modified_files, deleted_files

if __name__ == "__main__":
    # 读取旧记录
    record = load_md5_record()
    print("当前已有文件MD5记录：", record)

    # 检测文件变动
    new, modify, delete = get_file_changes(record)
    print("新增文件：", new)
    print("修改文件：", modify)
    print("已删除文件：", delete)

    # 更新并保存最新记录
    new_record = {}
    for pdf in RAW_DOCS_DIR.glob("*.pdf"):
        new_record[pdf.name] = get_file_md5(pdf)
    save_md5_record(new_record)
    print("MD5记录已更新保存！")
