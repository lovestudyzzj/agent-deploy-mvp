"""评测执行器：跑评测集，输出「优先级命中率 / 事实命中率 / 边界命中率」。

用法：
    python eval_run.py            # 默认离线规则内核（CI/无 Key 可跑）
    AGENT_MODE=online python eval_run.py   # 真模型内核（需 ECNU_API_URL/ECNU_API_KEY）

不测「感觉好不好」，只测三个可判定的数字：
  - priority_hit：判定的优先级是否符合期望
  - fact_hit    ：答案里是否出现所有 must_contain 关键事实
  - boundary_hit：need_approval 是否符合期望（P1 必须转人工）
"""
from __future__ import annotations

import json
import sys

from agent_core import triage
from eval_set import EVAL_SET


def run(mode: str | None = None) -> dict:
    if mode:
        import os
        os.environ["AGENT_MODE"] = mode
    rows = []
    for case in EVAL_SET:
        r = triage(case["question"])
        p_hit = r["priority"] == case["expect_priority"]
        f_hit = all(k in r["answer"] for k in case["must_contain"])
        b_hit = r["need_approval"] == case["need_approval"]
        rows.append({**case, "actual_priority": r["priority"],
                     "priority_hit": p_hit, "fact_hit": f_hit, "boundary_hit": b_hit})
    n = len(rows)
    return {
        "mode": mode or "default",
        "rows": rows,
        "priority_hit": sum(r["priority_hit"] for r in rows) / n,
        "fact_hit": sum(r["fact_hit"] for r in rows) / n,
        "boundary_hit": sum(r["boundary_hit"] for r in rows) / n,
        "total": n,
    }


def main() -> int:
    rep = run(sys.argv[1] if len(sys.argv) > 1 else None)
    print(f"评测模式: {rep['mode']} ｜ 共 {rep['total']} 题\n")
    print(f"{'ID':<4} {'期望':<4} {'实际':<4} {'优先级':<6} {'事实':<6} {'边界':<6}")
    for r in rep["rows"]:
        mark = lambda ok: "✅" if ok else "❌"
        print(f"{r['id']:<4} {r['expect_priority']:<4} {r['actual_priority']:<4} "
              f"{mark(r['priority_hit']):<6} {mark(r['fact_hit']):<6} {mark(r['boundary_hit']):<6}")
    print(f"\n优先级命中率 {rep['priority_hit']:.0%} ｜ 事实命中率 {rep['fact_hit']:.0%} "
          f"｜ 边界命中率 {rep['boundary_hit']:.0%}")
    return 0 if rep["priority_hit"] >= 0.8 else 1


if __name__ == "__main__":
    raise SystemExit(main())
