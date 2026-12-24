"""Agent 内核：与 FastAPI / Docker 完全解耦。

对应课程 9-6 的 triage()：先有内核，再谈接口和部署。
两种模式，由环境变量 AGENT_MODE 切换，返回结构完全一致：
  - offline（默认）：关键词规则，CI 里跑测试用，不需要 Key
  - online：真的调用大模型判优先级 + 写回复，密钥走环境变量，绝不进镜像

把内核从规则换成模型，app.py / Dockerfile / ci.yml / deploy.sh 一行都不用改——
这就是「内核与部署解耦」的兑现。
"""
from __future__ import annotations

import json
import os
import urllib.request

P1_KEYWORDS = ("生产", "中断", "大面积", "全部", "宕机", "瘫痪", "批量")
P2_KEYWORDS = ("失败", "报错", "异常", "无法", "超时", "不能")
SLA_HOURS = {"P1": 1, "P2": 4, "P3": 24}

PRIORITY_RULES = """P1：生产环境故障、批量/大面积影响、业务中断、设备大面积失联。
P2：单点问题、客户咨询、有影响但业务未中断。
P3：一般咨询、进度查询、无技术故障。"""


def _pack(priority: str, reason: str, answer: str, source: str, via: str) -> dict:
    """统一出口：两种模式返回同一份契约，上层无感。"""
    return {
        "priority": priority,
        "answer": "【售后助手 v5】" + answer,
        "trace": [
            "① 接单：收到问题",
            f"② 分诊：{priority}，{reason}（{via}）",
            f"③ 查 SLA：{SLA_HOURS[priority]} 小时",
            "④ 边界检查：" + ("P1 需人工审批" if priority == "P1" else "自动回复"),
        ],
        "sources": [source],
        "need_approval": priority == "P1",
    }


def triage_offline(question: str) -> dict:
    """离线规则版：CI 测试用，不依赖网络和密钥。"""
    q = question.strip()
    if any(k in q for k in P1_KEYWORDS):
        priority, reason = "P1", "命中生产中断/大面积影响关键词"
    elif any(k in q for k in P2_KEYWORDS):
        priority, reason = "P2", "命中单点故障/功能异常关键词"
    else:
        priority, reason = "P3", "未命中故障关键词，按一般咨询处理"
    answer = f"判定为 {priority}（{reason}），SLA 响应时限 {SLA_HOURS[priority]} 小时。"
    return _pack(priority, reason, answer, "rules://triage-keywords/v1", "规则")


def triage_online(question: str) -> dict:
    """真模型版：让模型判优先级并写回复（OpenAI 兼容端点）。

    密钥/端点/模型名全走环境变量，不硬编码、不进镜像。
    模型不可用或输出不合规时诚实降级为「转人工」，不硬编结论
    ——呼应 9-3 的诚实降级、9-8 FDE 纪律 1「不藏」。
    """
    url = os.environ.get("ECNU_API_URL", "").rstrip("/") + "/chat/completions"
    key = os.environ.get("ECNU_API_KEY", "")
    model = os.environ.get("LLM_MODEL", "ecnu-max")
    if not url or not key:
        return _pack("P1", "未配置模型端点或密钥，无法自动分诊",
                     "模型服务未配置，为避免误判已转人工处理。", "fallback://no-config", "降级")

    messages = [
        {"role": "system", "content":
            "你是售后工单分诊员。根据客户描述判定优先级，只输出 JSON，不要多余文字。\n"
            "格式：{\"priority\": \"P1|P2|P3\", \"reason\": \"一句话理由\", \"reply\": \"给客户的一句话回复\"}\n"
            "判定标准：\n" + PRIORITY_RULES},
        {"role": "user", "content": f"客户描述：{question}"},
    ]
    req = urllib.request.Request(
        url,
        data=json.dumps({"model": model, "messages": messages, "temperature": 0}).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            content = json.load(resp)["choices"][0]["message"]["content"]
        # 模型偶尔会包 ```json ```，容错剥掉
        text = content.strip().strip("`").removeprefix("json").strip()
        data = json.loads(text)
        priority = str(data.get("priority", "")).upper().strip()
        if priority not in SLA_HOURS:
            raise ValueError("模型未给出合法优先级")
        reason = str(data.get("reason", "")).strip() or "模型判定"
        reply = str(data.get("reply", "")).strip() or f"已按 {priority} 受理，SLA 响应时限 {SLA_HOURS[priority]} 小时。"
        answer = f"{reply}（{priority}，SLA {SLA_HOURS[priority]} 小时）"
        return _pack(priority, reason, answer, f"model://{model}", "模型")
    except Exception as e:
        return _pack("P1", f"模型调用失败：{type(e).__name__}",
                     "模型暂时不可用，为避免误判已转人工处理。", "fallback://model-error", "降级")


def triage(question: str) -> dict:
    """统一入口：给出与 9-6 相同的契约，上层只认这个函数。"""
    if os.environ.get("AGENT_MODE", "offline").lower() == "online":
        return triage_online(question)
    return triage_offline(question)
