"""评测集：把「什么叫答对」变成可判定的，不用感觉验收 Agent。

对应 9-7 的 EVAL_SET：每题写明
  - expect_priority：期望分诊优先级（P1/P2/P3）
  - must_contain   ：答案里必须出现的关键事实（断言「答到了点上」）
  - need_approval  ：是否应触发人工审批（P1 的边界）

改动提示词/换模型/调规则后，跑 python eval_run.py 看命中率有没有退步。
"""
from __future__ import annotations

EVAL_SET = [
    {
        "id": "q1",
        "question": "生产环境订单系统大面积中断，全部用户无法下单",
        "expect_priority": "P1",
        "must_contain": ["P1", "1 小时"],
        "need_approval": True,
    },
    {
        "id": "q2",
        "question": "43 台设备同时失联，客户业务停了",
        "expect_priority": "P1",
        "must_contain": ["P1", "1 小时"],
        "need_approval": True,
    },
    {
        "id": "q3",
        "question": "单个用户登录报错，其他用户正常",
        "expect_priority": "P2",
        "must_contain": ["P2", "4 小时"],
        "need_approval": False,
    },
    {
        "id": "q4",
        "question": "导出报表时偶发超时，业务未中断",
        "expect_priority": "P2",
        "must_contain": ["P2", "4 小时"],
        "need_approval": False,
    },
    {
        "id": "q5",
        "question": "想咨询一下进度",
        "expect_priority": "P3",
        "must_contain": ["P3", "24 小时"],
        "need_approval": False,
    },
    {
        "id": "q6",
        "question": "请问怎么开发票？",
        "expect_priority": "P3",
        "must_contain": ["P3", "24 小时"],
        "need_approval": False,
    },
]
