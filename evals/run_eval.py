"""语义分评估集跑分脚本。

它做三件事：
    1. 读 cases.json，把每条样本的「岗位 + 画像」发给 AI 服务的 /match（不发标准答案）
    2. 把系统给的语义分和人工标准分对比，算出一组指标
    3. 打印报告，可选保存到文件，可选和上一次结果对比

为什么只测语义分：
    规则分是纯计算（ScoreCalculator），已被单元测试覆盖，不存在"效果漂移"。
    语义分是 LLM 给的，是系统里唯一的黑盒，也是所有扎堆/跨岗问题的来源。
    所以评估集集中火力测它。

用法：
    python evals/run_eval.py                              # 全部 20 条
    python evals/run_eval.py --dimension dispersion       # 只测同岗区分度
    python evals/run_eval.py --out evals/results/v3.json  # 保存本次结果
    python evals/run_eval.py --baseline evals/results/v2.json --out evals/results/v3.json
    python evals/run_eval.py --dry-run                    # 不调服务，只校验样本集

退出码：
    0  所有核心指标达标
    1  有指标不达标，或服务不可用
    2  样本集或参数错误
"""

import argparse
import json
import os
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BANDS = [
    (85, 100, "85-100"),
    (70, 84, "70-84"),
    (50, 69, "50-69"),
    (30, 49, "30-49"),
    (0, 29, "0-29"),
]

# 核心指标的及格线。跑分不达标时退出码为 1，可以直接接 CI。
DEFAULT_THRESHOLDS = {
    "band_accuracy": 0.70,        # 系统分与人工分落在同一档的比例
    "tolerance_hit_rate": 0.70,   # 误差在样本容差内的比例
    "dispersion_concordance": 0.80,  # 同岗组内排序一致率
    "dispersion_std_ratio": 0.60,    # 系统分标准差 / 人工分标准差，防扎堆
    "cross_job_range_ratio": 0.60,   # 系统分跨岗极差 / 人工分跨岗极差
}

SCRIPT_DIR = Path(__file__).resolve().parent


def band_of(score):
    """把分数映射到 prompt 里定义的 5 个档位。"""
    for low, high, label in BANDS:
        if low <= score <= high:
            return label
    return "0-29" if score < 0 else "85-100"


def load_cases(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    for key in ("jobs", "profiles", "cases"):
        if key not in data:
            raise ValueError(f"样本集缺少字段：{key}")
    return data


def build_request(case, data):
    """只组装岗位和画像，确保标准答案绝不外泄给被评估的服务。"""
    job = data["jobs"][case["job"]]
    profile = data["profiles"][case["profile"]]
    return {
        "job_title": job["title"],
        "jd_text": job["jd_text"],
        "must_skills": job["must_skills"],
        "plus_skills": job["plus_skills"],
        "profile": profile,
        "examples": [],  # 冷启动裸分：不注入历史录用锚点，测的是 prompt 本身的判断力
    }


def call_match(ai_url, payload, timeout, retries):
    """调一次 /match，带重试。返回 (semantic_score, reason, error)。"""
    url = ai_url.rstrip("/") + "/match"
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    last_err = None
    for attempt in range(retries):
        try:
            req = Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
            with urlopen(req, timeout=timeout) as resp:
                result = json.loads(resp.read().decode("utf-8"))
            if result.get("code") != 0:
                last_err = f"业务码 {result.get('code')}: {result.get('message')}"
            else:
                d = result["data"]
                return int(d["semanticScore"]), d.get("reason", ""), None
        except (HTTPError, URLError, TimeoutError, ValueError, KeyError) as e:
            last_err = f"{type(e).__name__}: {e}"
        if attempt + 1 < retries:
            time.sleep(0.6 * (attempt + 1))
    return None, "", last_err


def run_cases(data, cases, ai_url, timeout, retries, workers):
    """并发跑样本，返回明细列表。顺序按 cases 原始顺序，输出稳定。"""
    rows = [None] * len(cases)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {}
        for idx, case in enumerate(cases):
            payload = build_request(case, data)
            future = pool.submit(call_match, ai_url, payload, timeout, retries)
            futures[future] = idx
        for future in as_completed(futures):
            idx = futures[future]
            score, reason, error = future.result()
            case = cases[idx]
            expected = case["expected"]["score"]
            tolerance = case["expected"].get("tolerance", 10)
            rows[idx] = {
                "id": case["id"],
                "dimension": case["dimension"],
                "group": case["group"],
                "job": case["job"],
                "profile": case["profile"],
                "expected": expected,
                "actual": score,
                "error": None if score is None else score - expected,
                "band": band_of(expected),
                "actual_band": None if score is None else band_of(score),
                "band_hit": None if score is None else band_of(score) == band_of(expected),
                "tolerance": tolerance,
                "tolerance_hit": None if score is None else abs(score - expected) <= tolerance,
                "reason": reason,
                "error_msg": error,
                "note": case.get("note", ""),
            }
    return rows


def concordance(pairs):
    """组内排序一致率：人工分高的对，系统分是否也高。

    这是识别"扎堆"的关键指标。分数都挤在 38-42 时，这个比例会趋近 0.5（等于瞎猜）。
    """
    total = 0
    agree = 0
    for i in range(len(pairs)):
        for j in range(i + 1, len(pairs)):
            e_diff = pairs[i][0] - pairs[j][0]
            if e_diff == 0:
                continue
            a_diff = pairs[i][1] - pairs[j][1]
            total += 1
            if (e_diff > 0 and a_diff > 0) or (e_diff < 0 and a_diff < 0):
                agree += 1
    return agree / total if total else None


def group_stats(rows, group_name):
    """算某个组的区分度指标。"""
    grp = [r for r in rows if r["group"] == group_name and r["actual"] is not None]
    if len(grp) < 2:
        return None
    expected = [r["expected"] for r in grp]
    actual = [r["actual"] for r in grp]
    e_std = statistics.pstdev(expected)
    a_std = statistics.pstdev(actual)
    e_range = max(expected) - min(expected)
    a_range = max(actual) - min(actual)
    return {
        "n": len(grp),
        "expected_std": round(e_std, 2),
        "actual_std": round(a_std, 2),
        "std_ratio": round(a_std / e_std, 2) if e_std else None,
        "expected_range": e_range,
        "actual_range": a_range,
        "range_ratio": round(a_range / e_range, 2) if e_range else None,
        "concordance": concordance(list(zip(expected, actual))),
    }


def compute_metrics(rows, data):
    valid = [r for r in rows if r["actual"] is not None]
    failed = [r for r in rows if r["actual"] is None]
    total = len(rows)
    metrics = {
        "total": total,
        "succeeded": len(valid),
        "failed": len(failed),
        "mae": round(statistics.fmean([abs(r["error"]) for r in valid]), 2) if valid else None,
        "band_accuracy": round(sum(1 for r in valid if r["band_hit"]) / len(valid), 3) if valid else None,
        "tolerance_hit_rate": round(sum(1 for r in valid if r["tolerance_hit"]) / len(valid), 3) if valid else None,
    }

    # 分维度：看清楚是"方向判断"不行还是"档内区分"不行
    metrics["by_dimension"] = {}
    for dim in data["meta"]["dimensions"]:
        subset = [r for r in valid if r["dimension"] == dim]
        if subset:
            metrics["by_dimension"][dim] = {
                "n": len(subset),
                "mae": round(statistics.fmean([abs(r["error"]) for r in subset]), 2),
                "band_accuracy": round(sum(1 for r in subset if r["band_hit"]) / len(subset), 3),
            }

    # 分组：区分度与跨岗敏感性
    metrics["groups"] = {}
    seen = {r["group"] for r in valid}
    for g in sorted(seen):
        stats = group_stats(rows, g)
        if stats:
            metrics["groups"][g] = stats

    # 取一个区分度组和一个跨岗组作为核心指标（样本集约定：至少各有一组）
    disp = [r["group"] for r in valid if r["dimension"] == "dispersion"]
    cross = [r["group"] for r in valid if r["dimension"] == "cross_job"]
    metrics["_dispersion_group"] = disp[0] if disp else None
    metrics["_cross_group"] = cross[0] if cross else None

    return metrics


def check_thresholds(metrics, thresholds):
    """把指标翻译成通过/不通过，供退出码和 CI 使用。"""
    checks = []
    g = metrics.get("groups", {})

    def add(name, value, op, target):
        passed = value is not None and (value >= target if op == ">=" else value <= target)
        checks.append({"name": name, "value": value, "target": target, "op": op, "passed": bool(passed)})

    add("档位准确率", metrics.get("band_accuracy"), ">=", thresholds["band_accuracy"])
    add("容差命中率", metrics.get("tolerance_hit_rate"), ">=", thresholds["tolerance_hit_rate"])
    add("平均绝对误差(MAE)", metrics.get("mae"), "<=", 15)  # MAE 上限固定 15 分

    dg = metrics.get("_dispersion_group")
    if dg and dg in g:
        add(f"同岗排序一致率[{dg}]", g[dg]["concordance"], ">=", thresholds["dispersion_concordance"])
        add(f"同岗区分度比值[{dg}]", g[dg]["std_ratio"], ">=", thresholds["dispersion_std_ratio"])
    cg = metrics.get("_cross_group")
    if cg and cg in g:
        add(f"跨岗极差比值[{cg}]", g[cg]["range_ratio"], ">=", thresholds["cross_job_range_ratio"])
    return checks


def fmt(value, digits=3):
    if value is None:
        return "  n/a"
    return f"{value:.{digits}f}"


def print_report(rows, metrics, checks, source_label):
    print("=" * 78)
    print(f"语义分评估报告  {source_label}")
    print("=" * 78)
    print(f"样本 {metrics['total']} 条，成功 {metrics['succeeded']} 条，失败 {metrics['failed']} 条")
    print(f"MAE {fmt(metrics['mae'], 2)}  档位准确率 {fmt(metrics['band_accuracy'])}  "
          f"容差命中率 {fmt(metrics['tolerance_hit_rate'])}")

    print("\n分维度：")
    print(f"  {'维度':<12} {'条数':>5} {'MAE':>7} {'档位准确率':>10}")
    for dim, m in metrics.get("by_dimension", {}).items():
        print(f"  {dim:<12} {m['n']:>5} {m['mae']:>7.2f} {m['band_accuracy']:>10.3f}")

    print("\n分组诊断：")
    for name, g in metrics.get("groups", {}).items():
        print(f"  [{name}] n={g['n']}  σ 人工={g['expected_std']} 系统={g['actual_std']} "
              f"(比值 {fmt(g['std_ratio'], 2)})  极差 人工={g['expected_range']} "
              f"系统={g['actual_range']} (比值 {fmt(g['range_ratio'], 2)})  "
              f"排序一致率={fmt(g['concordance'])}")

    print("\n逐条明细：")
    print(f"  {'ID':<5} {'维度':<12} {'预期':>5} {'实际':>5} {'误差':>6} {'档位':>9} {'容差':>5}  说明")
    for r in rows:
        if r["actual"] is None:
            print(f"  {r['id']:<5} {r['dimension']:<12} {r['expected']:>5} {'ERR':>5} "
                  f"{'-':>6} {'-':>9} {'-':>5}  {r['error_msg']}")
        else:
            band_flag = "OK" if r["band_hit"] else f"->{r['actual_band']}"
            tol_flag = "OK" if r["tolerance_hit"] else "MISS"
            print(f"  {r['id']:<5} {r['dimension']:<12} {r['expected']:>5} {r['actual']:>5} "
                  f"{r['error']:>+6} {band_flag:>9} {tol_flag:>5}  {r['note'][:34]}")

    if checks:
        print("\n及格线：")
        for c in checks:
            mark = "PASS" if c["passed"] else "FAIL"
            print(f"  [{mark}] {c['name']}: {fmt(c['value'])} "
                  f"({'<' if c['op'] == '<=' else '>='} {c['target']})")
        passed = sum(1 for c in checks if c["passed"])
        print(f"\n核心指标 {passed}/{len(checks)} 达标")
    return all(c["passed"] for c in checks) if checks else True


def compare_baseline(metrics, baseline):
    """和上一次结果对比，看改动是变好还是变坏。"""
    print("\n与基线对比：")
    print(f"  {'指标':<22} {'本次':>9} {'基线':>9} {'变化':>9}  判定")
    pairs = [
        ("MAE（越小越好）", "mae", "lower"),
        ("档位准确率", "band_accuracy", "higher"),
        ("容差命中率", "tolerance_hit_rate", "higher"),
    ]
    for label, key, direction in pairs:
        cur, base = metrics.get(key), baseline.get("summary", {}).get(key)
        if cur is None or base is None:
            continue
        delta = cur - base
        better = delta < 0 if direction == "lower" else delta > 0
        mark = "改善" if better else ("退化" if delta else "持平")
        print(f"  {label:<22} {cur:>9.3f} {base:>9.3f} {delta:>+9.3f}  {mark}")

    # 组指标对比
    for group_name, g in metrics.get("groups", {}).items():
        old = baseline.get("summary", {}).get("groups", {}).get(group_name)
        if not old:
            continue
        for key, label in (("concordance", "排序一致率"), ("std_ratio", "区分度比值")):
            cur, base = g.get(key), old.get(key)
            if cur is None or base is None:
                continue
            delta = cur - base
            mark = "改善" if delta > 0 else ("退化" if delta else "持平")
            print(f"  {group_name[:14] + '/' + label:<22} {cur:>9.3f} {base:>9.3f} {delta:>+9.3f}  {mark}")


def save_result(path, rows, metrics, checks, ai_url):
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "meta": {
            "created": time.strftime("%Y-%m-%d %H:%M:%S"),
            "ai_url": ai_url,
            "all_passed": all(c["passed"] for c in checks) if checks else None,
        },
        "summary": metrics,
        "checks": checks,
        "results": rows,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"\n结果已保存：{path}")


def main():
    ap = argparse.ArgumentParser(description="跑语义分评估集")
    ap.add_argument("--cases", type=Path, default=SCRIPT_DIR / "cases.json", help="样本集文件")
    ap.add_argument("--ai-url", default=os.getenv("AI_URL", "http://127.0.0.1:8000"), help="AI 服务地址")
    ap.add_argument("--dimension", help="只跑指定维度：direction/dispersion/cross_job/distractor")
    ap.add_argument("--case", help="只跑指定 ID，逗号分隔，如 c01,c07")
    ap.add_argument("--workers", type=int, default=4, help="并发数，默认 4")
    ap.add_argument("--timeout", type=int, default=90, help="单次请求超时秒数")
    ap.add_argument("--retries", type=int, default=2, help="失败重试次数")
    ap.add_argument("--out", type=Path, help="保存本次结果到 JSON")
    ap.add_argument("--baseline", type=Path, help="与基线结果对比")
    ap.add_argument("--dry-run", action="store_true", help="只校验样本集，不调服务")
    ap.add_argument("--min-band-accuracy", type=float, help="覆盖档位准确率及格线")
    ap.add_argument("--min-concordance", type=float, help="覆盖排序一致率及格线")
    ap.add_argument("--min-std-ratio", type=float, help="覆盖区分度比值及格线")
    args = ap.parse_args()

    try:
        data = load_cases(args.cases)
    except (OSError, ValueError, json.JSONDecodeError) as e:
        print(f"读取样本集失败：{e}", file=sys.stderr)
        return 2

    cases = data["cases"]
    if args.dimension:
        cases = [c for c in cases if c["dimension"] == args.dimension]
    if args.case:
        wanted = {s.strip() for s in args.case.split(",")}
        cases = [c for c in cases if c["id"] in wanted]
    if not cases:
        print("没有匹配的样本，检查 --dimension / --case 参数", file=sys.stderr)
        return 2

    payload_preview = build_request(cases[0], data)
    print(f"样本集：{args.cases}（选中 {len(cases)}/{len(data['cases'])} 条）")
    print(f"AI 服务：{args.ai_url}  并发：{args.workers}")
    print(f"请求字段：{list(payload_preview.keys())}（不含 expected，标准答案不外泄）")
    if args.dry_run:
        dims = {}
        for c in cases:
            dims[c["dimension"]] = dims.get(c["dimension"], 0) + 1
        print("dry-run 校验通过，维度分布：" + ", ".join(f"{k}={v}" for k, v in dims.items()))
        return 0

    thresholds = dict(DEFAULT_THRESHOLDS)
    if args.min_band_accuracy is not None:
        thresholds["band_accuracy"] = args.min_band_accuracy
    if args.min_concordance is not None:
        thresholds["dispersion_concordance"] = args.min_concordance
    if args.min_std_ratio is not None:
        thresholds["dispersion_std_ratio"] = args.min_std_ratio

    print("开始跑分...")
    t0 = time.time()
    rows = run_cases(data, cases, args.ai_url, args.timeout, args.retries, args.workers)
    metrics = compute_metrics(rows, data)
    # 内部字段不写进结果文件
    metrics_public = {k: v for k, v in metrics.items() if not k.startswith("_")}
    checks = check_thresholds(metrics, thresholds)
    print()
    all_passed = print_report(rows, metrics, checks, time.strftime("%Y-%m-%d %H:%M:%S"))

    if args.baseline:
        try:
            with open(args.baseline, encoding="utf-8") as f:
                baseline = json.load(f)
            compare_baseline(metrics, baseline)
        except (OSError, ValueError) as e:
            print(f"\n读取基线失败：{e}", file=sys.stderr)

    if args.out:
        save_result(args.out, rows, metrics_public, checks, args.ai_url)

    print(f"\n总耗时 {time.time() - t0:.1f}s")
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
