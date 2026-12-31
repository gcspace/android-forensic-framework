# -*- coding: utf-8 -*-
"""汇总 4.3.7 同比例复算：把分组划分每次抽样的 (tpr,tnr) 折算到随机划分的测试集正常占比，
再与随机划分 10 个种子的分布对照，输出 analysis.json 与控制台表。"""
import json
import os

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
R3 = json.load(open(os.path.join(BASE, "results.json"), encoding="utf-8"))
RS = json.load(open(os.path.join(BASE, "rand_seeds.json"), encoding="utf-8"))

out = {"tasks": {}}
for tag, t in R3["tasks"].items():
    p_tgt = RS["tasks"][tag]["rows"][0]["normal_share"]
    rand = np.array([r["acc"] for r in RS["tasks"][tag]["rows"]])
    block = {"target_normal_share": p_tgt,
             "random_split": {"mean": round(float(rand.mean()), 4),
                              "std": round(float(rand.std(ddof=1)), 4),
                              "min": round(float(rand.min()), 4),
                              "max": round(float(rand.max()), 4), "n_seeds": len(rand)},
             "by_k": {}}
    print("\n===== %s  随机划分=%.4f±%.4f [%.4f,%.4f]  目标正常占比 %.4f"
          % (tag, rand.mean(), rand.std(ddof=1), rand.min(), rand.max(), p_tgt))
    for k in ("1", "2", "3"):
        rows = t["group_rows"][k]
        raw = np.array([r["acc"] for r in rows])
        adj = np.array([p_tgt * r["tnr"] + (1 - p_tgt) * r["tpr"] for r in rows])
        block["by_k"][k] = {
            "n_draw": len(rows), "n_test": rows[0]["n_test"],
            "normal_share": rows[0]["normal_share"],
            "raw_mean": round(float(raw.mean()), 4), "raw_std": round(float(raw.std(ddof=1)), 4),
            "raw_min": round(float(raw.min()), 4), "raw_max": round(float(raw.max()), 4),
            "adj_mean": round(float(adj.mean()), 4), "adj_std": round(float(adj.std(ddof=1)), 4),
            "adj_min": round(float(adj.min()), 4), "adj_max": round(float(adj.max()), 4)}
        print("  %s n=%d 正常%.1f%% | 原始 %.4f±%.4f [%.4f,%.4f] | 折算 %.4f±%.4f [%.4f,%.4f]"
              % (k, rows[0]["n_test"], 100 * rows[0]["normal_share"],
                 raw.mean(), raw.std(ddof=1), raw.min(), raw.max(),
                 adj.mean(), adj.std(ddof=1), adj.min(), adj.max()))
    g = block["by_k"]["1"]
    block["gap"] = {
        "raw_gap_pp": round(100 * (rand.mean() - g["raw_mean"]), 2),
        "ratio_effect_pp": round(100 * ((g["raw_mean"]) - g["adj_mean"]), 2),
        "residual_pp": round(100 * (rand.mean() - g["adj_mean"]), 2),
        "residual_in_sd": round(float((rand.mean() - g["adj_mean"]) / rand.std(ddof=1)), 2)}
    print("  对照：原始差 %.2f pp = 比例效应 %.2f pp + 剩余 %.2f pp（剩余 = %.2f 个随机划分标准差）"
          % (block["gap"]["raw_gap_pp"], block["gap"]["ratio_effect_pp"],
             block["gap"]["residual_pp"], -block["gap"]["residual_in_sd"]))
    out["tasks"][tag] = block

with open(os.path.join(BASE, "analysis.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("\nwritten analysis.json")


