#!/usr/bin/env python3
# 意见2 补充：logcat 事件（冷启动）的标注偏差
import subprocess, time, statistics as st, sys, json, os
SER = sys.argv[1] if len(sys.argv) > 1 else "emulator-5554"
def sh(*a):
    return subprocess.run(["adb", "-s", SER] + list(a), capture_output=True, text=True).stdout.strip()
offs = []
for _ in range(20):
    h0 = time.time(); d = float(sh("shell", "date", "+%s.%N")); h1 = time.time()
    offs.append((h0 + h1) / 2 - d)
OFF = st.median(offs)
print("时钟偏移 中位 %.1f ms" % (OFF * 1e3))
rows, miss = [], 0
for i in range(20):
    sh("logcat", "-c"); sh("shell", "am", "force-stop", "com.android.settings")
    time.sleep(0.3)
    tb = time.time()
    sh("shell", "am", "start", "-W", "-n", "com.android.settings/.Settings")
    ta = time.time()
    real = None
    for _ in range(6):
        time.sleep(0.4)
        for line in sh("logcat", "-d", "-s", "ActivityTaskManager:I", "*:S", "-v", "epoch").splitlines():
            if "Displayed" in line:
                real = float(line.split()[0]); break
        if real:
            break
    if real is None:
        miss += 1; continue
    rows.append(dict(dev_end=(ta - OFF - real) * 1e3, dev_start=(tb - OFF - real) * 1e3, op_ms=(ta - tb) * 1e3))
    time.sleep(0.6)
v = [r["dev_end"] for r in rows]; v2 = [r["dev_start"] for r in rows]
print("有效 %d 次，未捕获 %d 次" % (len(v), miss))
if v:
    print("偏差(标注-真实) 中位 %.1f ms，p95 %.1f ms，范围 [%.1f, %.1f]" % (st.median(v), sorted(v)[int(0.95*len(v))], min(v), max(v)))
    print("am start -W 往返 中位 %.1f ms" % st.median([r["op_ms"] for r in rows]))
out = os.path.expanduser("~/r3_out/r3_probe2_a3_%s.json" % time.strftime("%Y%m%d_%H%M"))
os.makedirs(os.path.dirname(out), exist_ok=True)
json.dump(dict(serial=SER, off=OFF, rows=rows, missing=miss), open(out, "w"), ensure_ascii=False, indent=1)
print("落盘：%s" % out)
