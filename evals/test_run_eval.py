"""评估脚本自检：用假分数验证指标计算是否真的能识别问题。

不依赖 AI 服务，随时可跑：
    python evals/test_run_eval.py

验证两件事：
    1. 系统分和人工分完全一致时，所有指标满分、所有及格线通过
    2. 同岗候选人的分数被压成一样（扎堆）时，区分度指标必须报警

这两个用例保证评估集本身是可信的——如果它连扎堆都测不出来，就白搭了。
"""

import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_eval

SCRIPT_DIR = Path(__file__).resolve().parent
DATA = run_eval.load_cases(SCRIPT_DIR / "cases.json")


def find_case(payload):
    """根据请求里的画像名+岗位标题反查样本（请求本身不含 expected）。"""
    name = payload["profile"]["name"]
    title = payload["job_title"]
    for c in DATA["cases"]:
        if (DATA["profiles"][c["profile"]]["name"] == name
                and DATA["jobs"][c["job"]]["title"] == title):
            return c
    raise AssertionError(f"样本集匹配失败：{name} / {title}")


def fake_perfect(url, payload, timeout, retries):
    case = find_case(payload)
    return case["expected"]["score"], "自检模拟", None


def fake_bunched(url, payload, timeout, retries):
    """模拟扎堆：同岗区分度组的所有人一律给 40 分。"""
    case = find_case(payload)
    if case["dimension"] == "dispersion":
        return 40, "自检模拟-扎堆", None
    return case["expected"]["score"], "自检模拟", None


def evaluate(fake):
    with patch.object(run_eval, "call_match", side_effect=fake):
        rows = run_eval.run_cases(DATA, DATA["cases"], "http://mock", 5, 1, 4)
    metrics = run_eval.compute_metrics(rows, DATA)
    checks = run_eval.check_thresholds(metrics, run_eval.DEFAULT_THRESHOLDS)
    return rows, metrics, checks


def test_perfect():
    rows, metrics, checks = evaluate(fake_perfect)
    assert metrics["succeeded"] == len(DATA["cases"]), metrics
    assert metrics["mae"] == 0, metrics
    assert metrics["band_accuracy"] == 1, metrics
    assert metrics["tolerance_hit_rate"] == 1, metrics
    assert all(c["passed"] for c in checks), checks
    print("[PASS] 完美打分：MAE=0，档位/容差命中率=100%，全部及格线通过")


def test_bunched():
    rows, metrics, checks = evaluate(fake_bunched)
    dg = metrics["_dispersion_group"]
    group = metrics["groups"][dg]
    assert group["actual_std"] == 0, group
    assert group["std_ratio"] == 0, group
    failed = [c["name"] for c in checks if not c["passed"]]
    assert any("同岗区分度" in n for n in failed), failed
    print(f"[PASS] 扎堆打分：{dg} 组 σ=0 被识别，区分度指标报警（不达标项：{failed}）")


if __name__ == "__main__":
    test_perfect()
    test_bunched()
    print("\n评估脚本自检通过。")
