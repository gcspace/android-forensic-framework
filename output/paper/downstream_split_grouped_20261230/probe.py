# -*- coding: utf-8 -*-
import os, sys, time, json, glob
import numpy as np

SCRIPTS = r"D:\REV3\_frozen_20261230\02_paper_evidence\scripts"
sys.path.insert(0, SCRIPTS)
import recalc_downstream_grouped as R

DATA = r"D:\REV3\_frozen_20261230\02_paper_evidence\output_paper\table5_6_and_fig3_timing"
print("dir exists:", os.path.isdir(DATA))
files = glob.glob(os.path.join(DATA, "**", "*.json"), recursive=True)
print("json files:", len(files))
print("sample paths:", files[:5])

args = type("A", (), {"dir": DATA, "tar": None})()
runs = R.load_runs(args)
print("runs loaded:", len(runs))
from collections import Counter
print("scenarios:", Counter(r["sc"] for r in runs))
normal = sorted([r for r in runs if "baseline_50" in r["sc"]], key=lambda x: (x["w"] if x["w"] else 99, x["name"]))[:12]
mr = [r for r in runs if "ransomware" in r["sc"]]
mp = [r for r in runs if "phishing" in r["sc"]]
mv = [r for r in runs if "privacy" in r["sc"]]
print("normal", len(normal), sum(len(r["atoms"]) for r in normal),
      "| ransom", len(mr), "| phish", len(mp), "| priv", len(mv))
print("normal names:", [r["name"] for r in normal][:3], "...", [r["name"] for r in normal][-2:])

t0 = time.time()
rs = normal + mr + mp + mv
y = np.array([0] * sum(len(r["atoms"]) for r in normal) + [1] * sum(len(r["atoms"]) for r in mr + mp + mv))
grp = np.array([r["name"] for r in rs for _ in r["atoms"]])
X = R.to_X(rs, True)
print("X shape", X.shape, "y mean", y.mean(), "load+tf %.1fs" % (time.time() - t0))

test_runs = {sorted(gp, key=lambda z: z["name"])[-1]["name"] for gp in (normal, mr, mp, mv) if gp}
spi = np.array([x in test_runs for x in grp])
print("test runs:", test_runs, "test n", int(spi.sum()), "normal share", float((y[spi] == 0).mean()))

t1 = time.time()
m = R.RF().fit(X[~spi], y[~spi])
print("fit %.1fs" % (time.time() - t1))
p = m.predict(X[spi])
print("acc %.4f" % float((p == y[spi]).mean()), R.metrics(y[spi], p))

