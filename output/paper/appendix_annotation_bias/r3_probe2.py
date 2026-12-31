#!/usr/bin/env python3
# 意见2：标注时间 vs 已知发生时刻的偏差
import subprocess, time, statistics as st, re, datetime, json, sys, os
SER = sys.argv[1] if len(sys.argv) > 1 else "emulator-5554"
ADB = ["adb", "-s", SER]
DIR = "/sdcard/Pictures"
OUT = os.path.expanduser("~/r3_out/r3_probe2_%s" % time.strftime("%Y%m%d_%H%M"))
os.makedirs(OUT, exist_ok=True)
def sh(*a, timeout=120):
    t0 = time.time()
    r = subprocess.run(ADB + list(a), capture_output=True, text=True, timeout=timeout)
    return r.stdout.strip(), time.time() - t0
def dev_epoch():
    s, rtt = sh("shell", "date", "+%s.%N")
    return float(s), rtt
def mt(s):
    m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\.(\d+)\s*([+-]\d{4})", s)
    if not m:
        return None
    dt = datetime.datetime.strptime(m.group(1) + " " + m.group(3), "%Y-%m-%d %H:%M:%S %z")
    return dt.timestamp() + float("0." + m.group(2)[:6].ljust(6, "0"))
def pct(v, q):
    v = sorted(v); return v[min(len(v) - 1, int(q * len(v)))]
def stat(v):
    return dict(n=len(v), mean=st.mean(v), med=st.median(v), sd=st.pstdev(v), p95=pct(v, 0.95), mn=min(v), mx=max(v))
def fmt(d):
    return "中位 %.1f ms，p95 %.1f ms，范围 [%.1f, %.1f]" % (d["med"], d["p95"], d["mn"], d["mx"])
print("== A1 时钟偏移与 adb 往返（30 次） ==")
offs, rtts = [], []
for _ in range(30):
    h0 = time.time(); d, _ = dev_epoch(); h1 = time.time()
    offs.append((h0 + h1) / 2 - d); rtts.append(h1 - h0)
    time.sleep(0.2)
o, rt = stat(offs), stat(rtts)
print("  偏移(host-device) 中位 %.1f ms，波动 ±%.1f ms" % (o["med"]*1e3, o["sd"]*1e3))
print("  adb 往返 中位 %.1f ms，p95 %.1f ms，最大 %.1f ms" % (rt["med"]*1e3, rt["p95"]*1e3, rt["mx"]*1e3))
OFF = o["med"]
print("== A2 文件写入：真值=内核 mtime，标注=adb 返回时刻（20 次） ==")
sh("shell", "mkdir -p " + DIR)
rows2 = []; tag = time.strftime("%H%M%S")
for i in range(20):
    p = "%s/r3probe_%s_%d.txt" % (DIR, tag, i)
    tb = time.time(); sh("shell", "sh", "-c", "echo probe%d > %s" % (i, p)); ta = time.time()
    s, _ = sh("shell", "stat", "-c", "%y", p)
    real = mt(s)
    if real is None:
        continue
    rows2.append(dict(i=i, dev_end=(ta-OFF-real)*1e3, dev_start=(tb-OFF-real)*1e3, op_ms=(ta-tb)*1e3))
    time.sleep(0.15)
d2 = stat([r["dev_end"] for r in rows2]); op2 = stat([r["op_ms"] for r in rows2])
print("  偏差(标注-真实) " + fmt(d2))
print("  adb 写文件往返 中位 %.1f ms（属操作本身耗时）" % op2["med"])
print("== A3 logcat 事件：真值=日志时间戳（20 次） ==")
VER = sh("shell", "date", "+%Y")[0].strip()
rows3 = []
for i in range(20):
    sh("logcat", "-c")
    tb = time.time(); sh("shell", "am", "start", "-W", "-n", "com.android.settings/.Settings"); ta = time.time()
    real = None
    for _ in range(5):
        time.sleep(0.4)
        s, _ = sh("logcat", "-d", "-s", "ActivityTaskManager:I", "*:S", "-v", "epoch")
        for line in s.splitlines():
            if "Displayed" in line:
                tok = line.split()[0] if line.split() else ""
                if re.match(r"^\d{9,}(\.\d+)?$", tok):
                    real = float(tok)
                elif re.match(r"^\d\d-\d\d \d\d:\d\d:\d\d\.\d+$", tok):
                    real = datetime.datetime.strptime("%s-%s" % (VER, tok), "%Y-%m-%d %H:%M:%S.%f").timestamp()
                if real is not None:
                    break
        if real is not None:
            break
    if real is None:
        continue
    rows3.append(dict(i=i, dev_end=(ta-OFF-real)*1e3, op_ms=(ta-tb)*1e3))
    time.sleep(0.8)
d3 = stat([r["dev_end"] for r in rows3]) if rows3 else None
print("  偏差(标注-真实) " + fmt(d3) if d3 else "  未捕获 Displayed 行")
json.dump(dict(serial=SER, clock=o, rtt=rt, file=dict(rows=rows2, dev_end=d2, op=op2), logcat=dict(rows=rows3, dev_end=d3)),
          open(os.path.join(OUT, "probe2.json"), "w"), ensure_ascii=False, indent=1)
print("\n落盘：%s/probe2.json" % OUT)
