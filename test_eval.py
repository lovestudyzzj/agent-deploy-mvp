"""CI 守门员：评测集防回归。

每次 push，pytest 会跑这个测试，确保离线内核的命中率不低于基线——
改规则/改提示词改坏了，CI 直接变红，坏代码进不了镜像（9-7 的「别用感觉验收」）。
真模型版的评测手动跑 `AGENT_MODE=online python eval_run.py` 看全量分数。
"""
from eval_run import run
from eval_set import EVAL_SET

BASELINE = 0.66  # 离线规则版的当前基线（4/6≈0.667）；优化后应上调


def test_eval_set_shape():
    assert len(EVAL_SET) >= 5
    for c in EVAL_SET:
        assert c["expect_priority"] in ("P1", "P2", "P3")
        assert c["must_contain"]


def test_offline_no_regression():
    rep = run("offline")
    assert rep["priority_hit"] >= BASELINE, f"优先级命中率退步：{rep['priority_hit']:.0%}"
    assert rep["fact_hit"] >= BASELINE, f"事实命中率退步：{rep['fact_hit']:.0%}"
    assert rep["boundary_hit"] >= BASELINE, f"边界命中率退步：{rep['boundary_hit']:.0%}"
