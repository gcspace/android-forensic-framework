# -*- coding: utf-8 -*-
"""补强：随机分层 8:2 划分自身的种子波动（10 个种子），用于判断"同比例剩余差"是否超出划分噪声。

只做一件事：对 ransom / three_class 两个任务，各用 10 个不同的划分随机种子做原子级分层 8:2，
记录 acc/tpr/tnr/测试集正常占比，输出 mean±std 与范围到 rand_seeds.json。
"""
import json
import os
import sys

import numpy as np

SCRIPTS = r"D:\REV3\_frozen_20261230\02_paper_evidence\scripts"
sys.path.insert(0, SCRIPTS)
import recalc_downstream_grouped as R  # noqa: E402

DATA = r"D:\REV3\_frozen_20261230\02_paper_evidence\output_paper\table5_6_and_fig3_timing"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rand_seeds.json")

args = type("A", (), {"dir": DATA, "tar": None})()
runs = R.load_runs(args)
normal_all = sorted([r for r in runs if "baseline_50" in r["sc"]],
                    key=lambda x: (x["w"] if x["w"] else 99, x["name"]))[:12]
mr = [r for r in runs if "ransomware" in r["sc"]]
mp = [r for r in runs if "phishing" in r["sc"]]
mv = [r for r in runs if "privacy" in r["sc"]]
TASKS = [("ransom", {"mr": mr}), ("three_class", {"mr": mr, "mp": mp, "mv": mv})]
SEEDS = [42, 7, 2024, 0, 1, 2, 3, 5, 11, 99]


def build(d):
    mals = [r for g in d.values() for r in g]
    rs = normal_all + mals
    y = np.array([0] * sum(len(r["atoms"]) for r in normal_all)
                 + [1] * sum(len(r["atoms"]) for r in mals))
    return R.to_X(rs, True), y


def cm_of(yte, p):
    tp = int(((yte == 1) & p).sum()); fp = int(((yte == 0) & p).sum())
    fn = int(((yte == 1) & (~p)).sum()); tn = int(((yte == 0) & (~p)).sum())
    return tn, fp, fn, tp


out = {"data_dir": DATA, "seeds": SEEDS, "tasks": {}}
for tag, d in TASKS:
    X, y = build(d)
    rows = []
    for s in SEEDS:
        rng = np.random.RandomState(s)
        idx = rng.permutation(len(y))
        tr, te = [], []
        for cls in (0, 1):
            ii = idx[y[idx] == cls]
            kk = int(round(len(ii) * 0.8))
            tr += list(ii[:kk]); te += list(ii[kk:])
        tr, te = np.array(tr), np.array(te)
        model = R.RF().fit(X[tr], y[tr])
        p = model.predict(X[te])
        tn, fp, fn, tp = cm_of(y[te], p)
        acc = float((p == y[te]).mean())
        rows.append({"seed": s, "acc": round(acc, 4),
                     "tpr": round(tp / (tp + fn), 4), "tnr": round(tn / (tn + fp), 4),
                     "n_test": int(len(te)),
                     "normal_share": round(float((y[te] == 0).mean()), 4)})
        print("[%s] seed=%s acc=%.4f tpr=%.4f tnr=%.4f n=%d normal=%.1f%%"
              % (tag, s, acc, rows[-1]["tpr"], rows[-1]["tnr"], len(te),
                 100 * rows[-1]["normal_share"]), flush=True)
    a = np.array([r["acc"] for r in rows])
    out["tasks"][tag] = {"rows": rows, "acc_mean": round(float(a.mean()), 4),
                         "acc_std": round(float(a.std(ddof=1)), 4),
                         "acc_min": round(float(a.min()), 4),
                         "acc_max": round(float(a.max()), 4)}
    print("== %s 随机划分 10 种子：%.4f±%.4f [%.4f, %.4f]"
          % (tag, a.mean(), a.std(ddof=1), a.min(), a.max()), flush=True)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("written:", OUT, flush=True)
