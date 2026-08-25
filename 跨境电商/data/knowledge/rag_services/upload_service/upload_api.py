from fastapi import FastAPI, UploadFile, File, HTTPException
import shutil
from pathlib import Path
# 导入公共md5工具
from common.md5_utils import (
    RAW_DOCS_DIR,
    get_file_md5,
    load_md5_record
)

# 初始化接口服务
app = FastAPI(title="文档上传服务")
def save_upload_file(upload_file: UploadFile, target_path: Path):
    """将前端上传的文件写入本地磁盘"""
    with open(target_path, "wb") as buffer:
        shutil.copyfileobj(upload_file.file, buffer)
    # 重置文件指针，后续还要读取计算md5
    upload_file.file.seek(0)

@app.post("/upload/pdf", summary="上传PDF知识库文件")
async def upload_pdf(file: UploadFile = File(...)):
     # 1. 限制只能上传pdf
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="仅支持上传PDF格式文件")
    file_name=file.filename
    save_path=RAW_DOCS_DIR / file_name
    md5_record = load_md5_record()
    # 2. 保存文件到本地
    save_upload_file(file, save_path)
    # 3. 计算文件md5值
    file_md5 = get_file_md5(save_path)
    if file_md5 in md5_record.values():
        # 重复文件，删除刚保存的文件
        save_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"文件 {file_name} 内容已存在，禁止重复上传")

    # 上传成功返回结果
    return {
        "code": 200,
        "msg": "文件上传成功",
        "filename": file_name,
        "file_md5": file_md5,
        "save_path": str(save_path)
    }

if __name__ == "__main__":
 import uvicorn
 uvicorn.run(app, host="0.0.0.0", port=9002)
