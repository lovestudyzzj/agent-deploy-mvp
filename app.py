"""FastAPI 服务层：只负责 HTTP、校验、日志、探针，不碰业务逻辑。

企业级部署最基础的四件事都在这一个文件里：
  1) /health 存活探针 + /ready 就绪探针（K8s / Compose 用来判断何时重启、何时放流量）
  2) 结构化日志 + request_id（出事能定位到某一次请求，呼应 9-7 的轨迹）
  3) Pydantic 输入校验（把非法请求挡在内核之外，返回 422）
  4) /metrics 计数器（成本、延迟、准确率的「仪表盘」最小版，呼应 FDE 第 5 条）
"""
from __future__ import annotations

import json
import os
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from agent_core import triage

APP_NAME = os.environ.get("APP_NAME", "agent-triage-mvp")
MAX_CHARS = int(os.environ.get("REQUEST_MAX_CHARS", "500"))
METRICS = {"requests": 0, "p1": 0, "errors": 0}


def log(event: str, **fields) -> None:
    """一行一个 JSON，方便被 Docker / 日志系统直接采集。"""
    print(json.dumps({"ts": round(time.time(), 3), "event": event, **fields}, ensure_ascii=False), flush=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    log("startup", app=APP_NAME)
    yield
    log("shutdown", app=APP_NAME)


app = FastAPI(title=APP_NAME, version="0.1.0", lifespan=lifespan)


@app.middleware("http")
async def request_context(request: Request, call_next):
    rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    request.state.request_id = rid
    t0 = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        METRICS["errors"] += 1
        log("request_failed", request_id=rid, path=request.url.path)
        return JSONResponse({"error": "internal error", "request_id": rid}, status_code=500)
    log("request", request_id=rid, method=request.method, path=request.url.path,
        status=response.status_code, latency_ms=round((time.perf_counter() - t0) * 1000, 2))
    response.headers["X-Request-ID"] = rid
    return response


@app.get("/health")
def health():
    """存活探针：进程还在就返回 200，别查数据库、别查外部模型。"""
    return {"status": "ok", "app": APP_NAME}


@app.get("/ready")
def ready():
    """就绪探针：依赖可用才放流量进来（这里报出当前内核模式）。"""
    kernel = "online-llm" if os.environ.get("AGENT_MODE", "offline").lower() == "online" else "offline-rules-v1"
    return {"status": "ready", "kernel": kernel}


@app.get("/metrics")
def metrics():
    """最小仪表盘：真实项目换成 Prometheus /metrics 或接监控平台。"""
    return {"app": APP_NAME, **METRICS}


# 输入校验放在模型里：空串、超长串由 FastAPI 自动返回 422，不进内核
class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=MAX_CHARS)


@app.post("/ask")
def ask(payload: AskRequest, request: Request):
    """业务入口：校验 → 调内核 → 带上 request_id 返回。"""
    result = triage(payload.question)
    METRICS["requests"] += 1
    if result["priority"] == "P1":
        METRICS["p1"] += 1
    return {"request_id": request.state.request_id, **result}


@app.post("/plan")
def plan(payload: AskRequest, request: Request):
    """长任务入口（9-8）：带状态 write_todos 规划，返回工具调用序列与清单状态。"""
    from agent_longtask import plan_and_execute
    result = plan_and_execute(payload.question)
    METRICS["requests"] += 1
    return {"request_id": request.state.request_id, **result}
