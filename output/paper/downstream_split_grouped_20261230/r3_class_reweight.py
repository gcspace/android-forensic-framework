# -*- coding: utf-8 -*-
"""第三轮意见4：在同类别比例条件下重做 4.3.7 的两种划分比较。

输入：冻结证据树 output_paper/table5_6_and_fig3_timing（timing_v2 的 W 扫描 + 三类恶意场景）
输出：results.json + 屏幕汇总表

三件事：
1. 复现正文两组数（随机分层 8:2、按运行轮次分组留一轮），核对混淆矩阵；
2. 解析折算：把分组划分的 TPR/TNR 折算到随机划分的测试集类别比例，得到"同比例"准确率，
   并把 3.4 / 6.5 个百分点的差值分解为"比例效应"与"同比例下的剩余差"；
3. 直接实验：分组划分下把正常测试轮由 1 轮增到 2、3 轮（恶意仍各留最后一轮），
   使测试集正常占比接近随机划分的 50.6%，重训重测；对"选哪几轮作测试轮"做多次抽样，
   报告均值/标准差/范围。
"""
import json
import os
import sys
import time
from datetime import datetime

import numpy as np

SCRIPTS = r"D:\REV3\_frozen_20261230\02_paper_evidence\scripts"
sys.path.insert(0, SCRIPTS)
import recalc_downstream_grouped as R  # noqa: E402

DATA = r"D:\REV3\_frozen_20261230\02_paper_evidence\output_paper\table5_6_and_fig3_timing"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json")

args = type("A", (), {"dir": DATA, "tar": None})()
runs = R.load_runs(args)
normal_all = sorted([r for r in runs if "baseline_50" in r["sc"]],
                    key=lambda x: (x["w"] if x["w"] else 99, x["name"]))[:12]
mr = [r for r in runs if "ransomware" in r["sc"]]
mp = [r for r in runs if "phishing" in r["sc"]]
mv = [r for r in runs if "privacy" in r["sc"]]

TASKS = [("ransom", [mr]), ("three_class", [mr, mp, mv])]   # 每个任务按恶意类别分组，同类各留最后一轮
SEED_SETS = {1: 12, 2: 8, 3: 8}          # 每个 k 抽样多少次（k=1 时 12 轮全覆盖）
result = {"generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
          "data_dir": DATA, "script": os.path.abspath(__file__), "tasks": {}}


def build(mal_groups):
    mals = [r for g in mal_groups for r in g]
    rs = normal_all + mals
    y = np.array([0] * sum(len(r["atoms"]) for r in normal_all)
                 + [1] * sum(len(r["atoms"]) for r in mals))
    grp = np.array([r["name"] for r in rs for _ in r["atoms"]])
    return mals, R.to_X(rs, True), y, grp


def cm_of(yte, p):
    tp = int(((yte == 1) & p).sum()); fp = int(((yte == 0) & p).sum())
    fn = int(((yte == 1) & (~p)).sum()); tn = int(((yte == 0) & (~p)).sum())
    return [tn, fp, fn, tp]


CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs_cache.jsonl")
_cache = {}
if os.path.exists(CACHE):
    for line in open(CACHE, encoding="utf-8"):
        try:
            d = json.loads(line)
            _cache[d["key"]] = d
        except Exception:
            pass
print("cache entries:", len(_cache), flush=True)


def evaluate(X, y, grp, test_names, tag=""):
    key = tag + "|" + "|".join(sorted(test_names))
    if key in _cache:
        row = dict(_cache[key]["row"])
        print("  [%s] cached acc=%.4f" % (tag, row["acc"]), flush=True)
        return row
    spi = np.array([g in test_names for g in grp])
    t0 = time.time()
    model = R.RF().fit(X[~spi], y[~spi])
    p = model.predict(X[spi])
    acc = float((p == y[spi]).mean())
    tn, fp, fn, tp = cm_of(y[spi], p)
    tnr = tn / (tn + fp) if tn + fp else float("nan")
    tpr = tp / (tp + fn) if tp + fn else float("nan")
    row = {"acc": round(acc, 4), "tnr": round(tnr, 4), "tpr": round(tpr, 4),
           "cm": [tn, fp, fn, tp], "n_test": int(spi.sum()),
           "normal_share": round(float((y[spi] == 0).mean()), 4),
           "test_runs": sorted(test_names), "fit_s": round(time.time() - t0, 1)}
    with open(CACHE, "a", encoding="utf-8") as f:
        f.write(json.dumps({"key": key, "row": row}, ensure_ascii=False) + "\n")
    print("  [%s] acc=%.4f tpr=%.4f tnr=%.4f n=%d normal=%.1f%% (%.0fs)"
          % (tag, acc, tpr, tnr, row["n_test"], 100 * row["normal_share"], row["fit_s"]), flush=True)
    return row


def adj_acc(tpr, tnr, p_normal):
    """把 (tpr,tnr) 折算到测试集正常占比 p_normal 的准确率。"""
    return p_normal * tnr + (1 - p_normal) * tpr


for tag, mal_groups in TASKS:
    if tag in result["tasks"]:
        print("\n===== %s 已有结果，跳过 =====" % tag, flush=True)
        continue
    print("\n===== %s =====" % tag, flush=True)
    mals, X, y, grp = build(mal_groups)
    n_atoms_normal = sum(len(r["atoms"]) for r in normal_all)
    print("样本 %d（正常 %d 原子/%d 轮，恶意 %d 原子/%d 轮）"
          % (len(y), n_atoms_normal, len(normal_all),
             len(y) - n_atoms_normal, len(mals)), flush=True)

    # ---- 1. 随机分层 8:2（复现正文，seed 42）----
    rng = np.random.RandomState(42)
    idx = rng.permutation(len(y))
    tr, te = [], []
    for cls in (0, 1):
        ii = idx[y[idx] == cls]
        kk = int(round(len(ii) * 0.8))
        tr += list(ii[:kk]); te += list(ii[kk:])
    tr, te = np.array(tr), np.array(te)
    model = R.RF().fit(X[tr], y[tr])
    pr = model.predict(X[te])
    tn, fp, fn, tp = cm_of(y[te], pr)
    rand = {"acc": round(float((pr == y[te]).mean()), 4),
            "cm": [tn, fp, fn, tp], "n_test": int(len(te)),
            "normal_share": round(float((y[te] == 0).mean()), 4),
            "tpr": round(tp / (tp + fn), 4), "tnr": round(tn / (tn + fp), 4),
            "precision": round(tp / (tp + fp), 4), "recall": round(tp / (tp + fn), 4)}
    print("随机8:2  acc=%.4f tpr=%.4f tnr=%.4f n=%d 正常占比=%.1f%%"
          % (rand["acc"], rand["tpr"], rand["tnr"], rand["n_test"],
             100 * rand["normal_share"]), flush=True)

    # ---- 2. 分组划分：正常测试轮 k=1/2/3，恶意按类别各留最后一轮（与原文一致）----
    mal_test = {sorted(g, key=lambda z: z["name"])[-1]["name"] for g in mal_groups if g}
    rng2 = np.random.RandomState(2026)
    by_k = {}
    for k in (1, 2, 3):
        n_draw = SEED_SETS[k]
        if k == 1:
            picks = [[i] for i in range(len(normal_all))]           # 12 轮全覆盖
        else:
            seen, picks = set(), []
            while len(picks) < n_draw:
                c = tuple(sorted(rng2.choice(len(normal_all), k, replace=False)))
                if c not in seen:
                    seen.add(c); picks.append(list(c))
        rows = []
        for pick in picks:
            names = set(mal_test) | {normal_all[i]["name"] for i in pick}
            rows.append(evaluate(X, y, grp, names, tag="%s|k=%d" % (tag, k)))
        accs = [r["acc"] for r in rows]
        by_k[k] = {
            "n_draw": len(rows),
            "acc_mean": round(float(np.mean(accs)), 4),
            "acc_sd": round(float(np.std(accs, ddof=1)) if len(accs) > 1 else 0.0, 4),
            "acc_min": round(float(min(accs)), 4),
            "acc_max": round(float(max(accs)), 4),
            "tpr_mean": round(float(np.mean([r["tpr"] for r in rows])), 4),
            "tnr_mean": round(float(np.mean([r["tnr"] for r in rows])), 4),
            "normal_share": rows[0]["normal_share"],
            "rows": rows,
        }
        print("k=%d 汇总：acc %.4f±%.4f [%.4f, %.4f] 正常占比 %.1f%%"
              % (k, by_k[k]["acc_mean"], by_k[k]["acc_sd"], by_k[k]["acc_min"],
                 by_k[k]["acc_max"], 100 * by_k[k]["normal_share"]), flush=True)

    # ---- 3. 解析折算与差值分解 ----
    base = by_k[1]["rows"]
    # 原文那一次（正常测试轮 = 名称排序最后一个，即 W=3 的 r2）
    orig_names = set(mal_test) | {normal_all[-1]["name"]}
    orig = next((r for r in base if set(r["test_runs"]) == orig_names), base[-1])
    p0 = rand["normal_share"]
    adj_from_group = adj_acc(orig["tpr"], orig["tnr"], p0)
    adj_from_rand = adj_acc(rand["tpr"], rand["tnr"], orig["normal_share"])
    delta = rand["acc"] - orig["acc"]
    ratio_part = adj_from_group - orig["acc"]
    result["tasks"][tag] = {
        "n_samples": int(len(y)), "n_normal_atoms": int(n_atoms_normal),
        "n_normal_runs": len(normal_all), "n_mal_runs": len(mals),
        "normal_run_families": sorted({"%s(W=%s)" % (r["name"].split("_on_")[0], r["w"]) for r in normal_all}),
        "random_8_2": rand,
        "group_k1_original": {k: orig[k] for k in ("acc", "tpr", "tnr", "cm", "n_test", "normal_share", "test_runs")},
        "group_by_k": {str(k): {kk: vv for kk, vv in by_k[k].items() if kk != "rows"} for k in by_k},
        "group_rows": {str(k): by_k[k]["rows"] for k in by_k},
        "analytic": {
            "p_normal_random": p0,
            "p_normal_group": orig["normal_share"],
            "acc_group_adjusted_to_random_ratio": round(float(adj_from_group), 4),
            "acc_random_adjusted_to_group_ratio": round(float(adj_from_rand), 4),
            "delta_total_pp": round(100 * delta, 2),
            "delta_ratio_effect_pp": round(100 * ratio_part, 2),
            "delta_residual_pp": round(100 * (delta - ratio_part), 2),
        },
    }
    print("折算：分组划分按 %.2f%% 正常比例 → %.4f（原 %.4f，随机 %.4f）"
          % (100 * p0, adj_from_group, orig["acc"], rand["acc"]), flush=True)
    print("差值分解：总差 %.2f pp = 比例效应 %.2f pp + 同比例下剩余 %.2f pp"
          % (100 * delta, 100 * ratio_part, 100 * (delta - ratio_part)), flush=True)
    with open(OUT, "w", encoding="utf-8") as f:      # 每个任务完成后即落盘，避免中途丢弃
        json.dump(result, f, ensure_ascii=False, indent=2)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print("\nsaved", OUT, flush=True)
