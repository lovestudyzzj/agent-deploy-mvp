"""Agent 内核：纯函数，与 FastAPI / Docker 完全解耦。

对应课程 9-6 的 triage()：先有内核，再谈接口和部署。
这里是离线教学版（用规则代替真实模型），但返回结构与 9-6 一致，
将来换成在线模型只需改 triage() 内部，app.py 一行都不用动。
"""
from __future__ import annotations

P1_KEYWORDS = ("生产", "中断", "大面积", "全部", "宕机", "瘫痪", "批量")
P2_KEYWORDS = ("失败", "报错", "异常", "无法", "超时", "不能")
SLA_HOURS = {"P1": 1, "P2": 4, "P3": 24}


def triage(question: str) -> dict:
    """输入客户描述，输出分诊结论。

    返回 answer / trace / sources / need_approval，和 9-6 的契约相同。
    need_approval=True 表示「交给人工审批」——这是 FDE 自检表第 3 条
    「清楚模型边界」的最小体现：有些决定不能由 Agent 自己拍板。
    """
    q = question.strip()
    if any(k in q for k in P1_KEYWORDS):
        priority = "P1"
        reason = "命中生产中断/大面积影响关键词"
    elif any(k in q for k in P2_KEYWORDS):
        priority = "P2"
        reason = "命中单点故障/功能异常关键词"
    else:
        priority = "P3"
        reason = "未命中故障关键词，按一般咨询处理"

    return {
        "priority": priority,
        "answer": f"判定为 {priority}（{reason}），SLA 响应时限 {SLA_HOURS[priority]} 小时。",
        "trace": [
            "① 接单：收到问题",
            f"② 分诊：{priority}，{reason}",
            f"③ 查 SLA：{SLA_HOURS[priority]} 小时",
            "④ 边界检查：" + ("P1 需人工审批" if priority == "P1" else "自动回复"),
        ],
        "sources": ["rules://triage-keywords/v1"],
        "need_approval": priority == "P1",
    }
