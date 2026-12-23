"""长任务内核：9-8 讲义的「王牌 1｜带状态的 write_todos 摁住任务漂移」。

与 agent_core 同样遵循「内核与部署解耦」：返回的是结构化 dict，
app.py 只管把它包成 HTTP 响应，不碰任何 Agent 逻辑。

依赖 deepagents==0.7.30 + langchain==1.4.7 + langchain-openai（锁版本，见 requirements.txt）。
ECNU 这类 OpenAI 兼容端点必须 use_responses_api=False，否则直接报错。
"""
from __future__ import annotations

import os
from langchain.chat_models import init_chat_model
from deepagents import create_deep_agent

SLA_HOURS = {"P1": 1, "P2": 4, "P3": 24}


def plan_and_execute(question: str) -> dict:
    """跑一个多步长任务，返回工具调用序列 + 清单最终状态 + 结论。

    核心不是「提示词让它规划」，而是一个带状态的内置工具 write_todos：
    清单 (pending / in_progress / completed) 一直在上下文里，
    模型每走一步就回头对账，任务漂移被状态约束摁住（9-8 实测的结论）。
    """
    llm = init_chat_model(
        "openai:" + os.environ.get("LLM_MODEL", "ecnu-max"),
        base_url=os.environ["ECNU_API_URL"],
        api_key=os.environ["ECNU_API_KEY"],
        use_responses_api=False,   # ★ ECNU 兼容端点必须加
        max_tokens=1200,
    )

    todo_state: list[dict] = []

    def write_todos(todos: list[dict]) -> str:
        """带状态的待办清单。每条 {"content": str, "status": "pending|in_progress|completed"}。"""
        todo_state.clear()
        todo_state.extend(todos)
        return "当前清单：\n" + "\n".join(f"[{t['status']}] {t['content']}" for t in todos)

    def sla_hours(priority: str) -> str:
        """按优先级 P1/P2/P3 查询 SLA 响应时限（小时）。"""
        return f"{priority.upper()} 的 SLA 响应时限为 {SLA_HOURS.get(priority.upper(), '未知')} 小时。"

    agent = create_deep_agent(
        model=llm,
        tools=[write_todos, sla_hours],
        system_prompt=(
            "你是严谨的售后工单处理员。处理多步任务时：\n"
            "1) 先用 write_todos 写清单（3~4 步：判优先级 / 查 SLA / 给建议）；\n"
            "2) 每完成一步就调用 write_todos 更新对应条目的 status（pending→in_progress→completed）；\n"
            "3) 查 SLA 必须调用 sla_hours 工具，不要凭记忆；\n"
            "4) 全部 completed 后才给出最终结论。只说必要的话。"
        ),
    )
    result = agent.invoke({"messages": [{"role": "user", "content": question}]})
    messages = result["messages"]

    # 抽出工具调用序列（让「模型在干什么」看得见，呼应 9-3）
    tool_calls: list[str] = []
    for m in messages:
        if getattr(m, "type", "") == "ai" and getattr(m, "tool_calls", None):
            tool_calls.extend(tc["name"] for tc in m.tool_calls)

    answer = ""
    for m in reversed(messages):
        if getattr(m, "type", "") == "ai" and not getattr(m, "tool_calls", None):
            answer = getattr(m, "content", "") or ""
            break

    return {
        "tool_calls": tool_calls,
        "todos": todo_state,
        "answer": answer,
        "source": "deepagents://write_todos",
    }
