"""FastAPI Web 端：表单式提需求 + SSE 实时进度。"""
from __future__ import annotations
import json
import os
import queue
import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, StreamingResponse, FileResponse, JSONResponse
from pydantic import BaseModel

from src.jobs.config import load_config
from src.jobs.pipeline import DEFAULT_PLATFORMS, run_pipeline

app = FastAPI(title="岗位信息抓取")

_HERE = Path(__file__).parent
_HTML = (_HERE / "templates" / "index.html").read_text(encoding="utf-8")


@app.get("/", response_class=HTMLResponse)
async def index():
    return _HTML


@app.get("/api/file")
async def download_file(path: str):
    """下载生成的 jobs.json / report.md（限定在 output 目录内）。"""
    try:
        out_root = os.path.abspath(load_config().get("output_dir", "output"))
        abs_path = os.path.abspath(path)
        if not abs_path.startswith(out_root):
            return JSONResponse({"error": "路径越权"}, status_code=400)
        if not os.path.isfile(abs_path):
            return JSONResponse({"error": "文件不存在"}, status_code=404)
        return FileResponse(abs_path, filename=os.path.basename(abs_path))
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


class ScrapeReq(BaseModel):
    requirement: str
    platforms: str = ",".join(DEFAULT_PLATFORMS)
    limit: int | None = 5


# 简易 task registry（单进程内，task_id -> queue）
_REGISTRY: dict[str, "queue.Queue"] = {}


@app.post("/api/scrape")
async def scrape(req: ScrapeReq):
    """提交抓取任务，返回 task_id；通过 /api/progress/{task_id} 接收 SSE 进度。"""
    q: "queue.Queue[dict | None]" = queue.Queue()
    task_id = f"t{len(_REGISTRY) + 1}_{id(q)}"
    _REGISTRY[task_id] = q

    def progress(ev: dict):
        q.put(ev)

    def worker():
        try:
            run_pipeline(req.requirement, req.platforms.split(","),
                          req.limit, progress)
        except Exception as e:
            q.put({"stage": "fatal", "error": str(e)})
        finally:
            q.put(None)  # 结束信号

    threading.Thread(target=worker, daemon=True).start()
    return {"task_id": task_id}


@app.get("/api/progress/{task_id}")
async def progress(task_id: str):
    """SSE 流：推送进度事件，直到收到 None（结束）。"""
    q = _REGISTRY.get(task_id)
    if q is None:
        return {"error": "task not found"}

    def event_stream():
        try:
            while True:
                ev = q.get(timeout=600)
                if ev is None:
                    yield f"data: {json.dumps({'stage': 'end'}, ensure_ascii=False)}\n\n"
                    break
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
        finally:
            _REGISTRY.pop(task_id, None)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
