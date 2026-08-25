import shutil
from typing import Optional
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Header
from knowledge_agent.core.config import RAW_DOCS_DIR
from knowledge_agent.services.md5_utils import (
    get_file_md5,
    load_md5_record,
    SUPPORTED_EXTENSIONS,
)
from knowledge_agent.services.mq_producer import publish_sync_task
from knowledge_agent.services.user_store import verify_token
from knowledge_agent.services.operation_log import log_operation

router = APIRouter()


def _require_admin(authorization: Optional[str]):
    """校验当前用户是否为管理员，否则抛出 401/403"""
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
    user = verify_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="未登录或登录已过期")
    if user.get("role") != "管理员":
        raise HTTPException(status_code=403, detail="仅管理员可执行上传操作")
    return user


def save_upload_file(upload_file: UploadFile, target_path: Path):
    """将前端上传的文件写入本地磁盘"""
    with open(target_path, "wb") as buffer:
        shutil.copyfileobj(upload_file.file, buffer)
    upload_file.file.seek(0)


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    category: str = Form("uncategorized"),
    authorization: Optional[str] = Header(None)
):
    """上传知识库文档（支持 PDF / MD / HTML），仅管理员可操作，上传后通过 MQ 触发同步"""
    # 0. 权限校验：仅管理员可上传
    user = _require_admin(authorization)

    # 1. 校验文件后缀
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"仅支持上传 {', '.join(SUPPORTED_EXTENSIONS)} 格式文件"
        )

    # 2. 确定保存路径：raw_docs/{category}/filename
    save_dir = RAW_DOCS_DIR / category
    save_dir.mkdir(parents=True, exist_ok=True)
    save_path = save_dir / file.filename

    # 3. 保存文件
    save_upload_file(file, save_path)

    # 4. 计算 MD5
    file_md5 = get_file_md5(save_path)

    # 5. 检查重复（基于内容）
    md5_record = load_md5_record()
    if file_md5 in md5_record.values():
        save_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail=f"文件 {file.filename} 内容已存在，禁止重复上传"
        )

    # 6. 不在此处更新 MD5 记录，由同步消费者统一处理，
    #    否则消费者对比新旧记录时检测不到新增文件

    # 7. 通过 MQ 发布同步任务（单一消费者串行处理，避免并发锁冲突）
    try:
        publish_sync_task()
    except Exception as e:
        print(f"发布同步任务失败：{e}")

    # 8. 记录操作日志
    log_operation(
        action="upload",
        file_name=file.filename,
        category=category,
        detail=f"上传文档 {file.filename} 到分类 {category}",
        operator=user.get("display_name", user.get("username", "unknown"))
    )

    return {
        "code": 200,
        "msg": "文件上传成功，后台正在同步到知识库",
        "filename": file.filename,
        "category": category,
        "file_md5": file_md5,
        "save_path": str(save_path)
    }


# 兼容旧接口路径
@router.post("/upload/pdf")
async def upload_pdf_compat(
    file: UploadFile = File(...),
    category: str = Form("uncategorized"),
    authorization: Optional[str] = Header(None)
):
    return await upload_document(file, category, authorization)