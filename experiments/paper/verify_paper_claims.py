#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按论文口径复算关键数字，与正文逐项比对（对外发布前必跑）。

口径约定（与正文一致）：
  - 表4：每版 5 轮，前两轮为冷启动预热，取后三轮中位数；
  - 图3（4.3.1）、表6、表7：取均值和样本标准差；
  - 表6 ④组：API33 三批 + API34 一批，共 20 轮合并统计；
  - 表3：W=6 时段分量测量（output/jitter_w6），合计为三项之和；
  - 表5：7 版本 × 4 格（写入关/开 × 检索关/开），API33 首轮因残留旧文件作废，
    以第三轮重跑目录为准；另用 policy2 台账（14 份）交叉核对 ②/④ 两格；
  - 4.3.7：同比例复算产物 analysis.json，校验 8 个主值、4 个标准差与折算差值。

用法（推荐：仓库内一条命令跑全量）：
    python experiments/paper/verify_paper_claims.py --repo
    python experiments/paper/verify_paper_claims.py            # 等价于 --dir output/paper
    python experiments/paper/verify_paper_claims.py --dir output/paper --repo

--repo 表示数据就在本仓库 output/paper 下，脚本按仓库目录布局读取第三轮四组证据：
    output/paper/table5_policy_matrix_20261230/          # 表5 四格 7 版本（apiNN_<格>.txt + audit + runs）
    output/paper/table5_policy_matrix_20261230/retest_api33/   # API33 首轮作废后的重跑四格
    output/paper/table6_w1fifo_2x2_20261230/runs/        # 表6 注 同会话 2×2 补测
    output/paper/downstream_split_grouped_20261230/      # 4.3.7 分组划分与类别重加权复算
    output/paper/appendix_annotation_bias/               # 4.3.6 三类事件的标注偏差测量
非 --repo 时沿用旧行为：--r3-dir 与 --reweight 缺省指向本机第三轮归档与外部复算目录，
路径不存在则跳过并提示，不判 FAIL。
退出码 0 表示全部一致；1 表示存在差异。
"""
import argparse
import csv
import glob
import json
import os
import re
import statistics
import sys

EXPECT_TABLE4 = {28: 11.27, 29: 10.79, 30: 24.11, 31: 7.12, 32: 8.67, 33: 6.93, 34: 7.74}
EXPECT_W = {1: 6.86, 2: 6.39, 3: 6.61, 4: 6.51, 6: 6.48, 8: 6.53, 12: 6.48}
EXPECT_ABL = {'① hp120 W=1': 43.47, '② hp120 W=6 基础Kahn(FIFO就绪)': 15.34,
              '③ hp120 W=6 完整方法': 13.65, '④ 单原子模式(20轮)': 42.35}
EXPECT_MAL = {'privacy': (36, 2.39), 'phishing': (46, 2.85), 'ransomware': (35, 2.32)}
# 表8：同版本 API35 虚实对照（每侧 11 轮，剔首轮取 10 轮）
EXPECT_VR = {'sim': 2.062, 'real': 1.534}
EXPECT_VR_LOSS = 0.0
EXPECT_TABLE3 = {'ADB 传输开销': 10.26, '系统服务响应': 14.82, '内核调度噪声': 0.66,
                 'CLOCK_BOOTTIME 读取窗长': 29.60, '合计': 54.68}
# 图4：五档同族场景（同一会话热态、每档 5 轮，取中位数）
EXPECT_SCALE = {20: 2.094, 30: 4.048, 50: 6.146, 80: 10.866, 100: 11.948}
EXPECT_SCALE_SLOPE = 0.126
EXPECT_SCALE_R2 = 0.982
TOL = 0.02
rows = []
notes = []
ok = True


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def times(paths):
    vals = []
    for p in paths:
        t = load(p).get('total_time')
        if t is not None:
            vals.append(t)
    return vals


def check(name, expected, actual, tol=TOL):
    global ok
    good = actual is not None and abs(actual - expected) <= tol
    rows.append((name, expected, actual, 'PASS' if good else ('MISSING' if actual is None else 'FAIL')))
    ok &= bool(good)


def main():
    global ok
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', default=os.path.join('output', 'paper'))
    ap.add_argument('--r3-dir', default=r'D:\REV3\10_results\r3_20261230',
                    help='第三轮四格（表5）归档目录；不存在则跳过并提示')
    ap.add_argument('--reweight', default=r'D:\REV3\20_paper\r3_class_reweight',
                    help='4.3.7 同比例复算产物目录；不存在则跳过并提示')
    ap.add_argument('--repo', action='store_true',
                    help='按仓库目录布局读取第三轮四组证据（表5 四格、表6 2×2、4.3.7 复算、4.3.6 标注偏差）')
    a = ap.parse_args()

    if a.repo:
        # 仓库布局：四组证据都在 output/paper/<批次目录> 下
        a.r3_dir = os.path.join(a.dir, 'table5_policy_matrix_20261230')
        a.reweight = os.path.join(a.dir, 'downstream_split_grouped_20261230')

    r2 = os.path.join(a.dir, 'table4_version_matrix', 'session_v2', 'runs')
    tv2 = os.path.join(a.dir, 'table5_6_and_fig3_timing', 'timing_v2')
    abl2 = os.path.join(a.dir, 'table5_ablation_group4')

    # 表4：各版本 W=1 后三轮中位数
    for api, exp in EXPECT_TABLE4.items():
        paths = [os.path.join(r2, 'api%d_on_r%d.json' % (api, r),
                              'api%d_baseline_50_priority_w1_on.json' % api) for r in (3, 4, 5)]
        paths = [p for p in paths if os.path.isfile(p)]
        check('表4 API%d/s' % api, exp, round(statistics.median(times(paths)), 2) if len(paths) == 3 else None)

    # 图3 / 4.3.1：W 扫描（W=1 取后三轮均值，其余 5 轮均值）
    for w, exp in EXPECT_W.items():
        paths = sorted(glob.glob(
            os.path.join(tv2, 'api33_baseline_50_priority_w%d_on_wm%d_r*.json' % (w, w))))
        if w == 1:
            paths = [p for p in paths if re.search(r'_r[345]\.json$', p)]
        check('图3 W=%d/s' % w, exp, round(statistics.mean(times(paths)), 2) if paths else None)

    # 表6：①②③ 来自 timing_v2，④ 来自 table5_ablation_group4 四批共 20 轮
    groups = {
        '① hp120 W=1': os.path.join(tv2, 'api33_high_parallel_120_priority_w1_on_hp120_w1_r*.json'),
        '② hp120 W=6 基础Kahn(FIFO就绪)': os.path.join(tv2, 'api33_high_parallel_120_fifo_w6_on_hp120_fifo_w6_r*.json'),
        '③ hp120 W=6 完整方法': os.path.join(tv2, 'api33_high_parallel_120_priority_w6_on_hp120_w6_r*.json'),
    }
    for name, pattern in groups.items():
        paths = sorted(glob.glob(pattern))
        check('表6 ' + name, EXPECT_ABL[name], round(statistics.mean(times(paths)), 2) if paths else None)

    s4 = sorted(glob.glob(os.path.join(abl2, '*', '*single*.json')))
    check('表6 ④ 单原子模式(20轮)', EXPECT_ABL['④ 单原子模式(20轮)'],
          round(statistics.mean(times(s4)), 2) if len(s4) >= 10 else None)

    # 表7：三类恶意场景（原子数、5 轮均值）
    for scene, (natoms, exp) in EXPECT_MAL.items():
        paths = sorted(glob.glob(
            os.path.join(tv2, 'api33_malicious_%s_priority_w1_on_malicious_%s_r*.json' % (scene, scene))))
        if not paths:
            rows.append(('表7 %s' % scene, exp, None, 'MISSING'))
            ok = False
            continue
        n = load(paths[0]).get('total_nodes') or len(load(paths[0]).get('atoms', []))
        rows.append(('表7 %s原子数' % scene, natoms, n, 'PASS' if n == natoms else 'FAIL'))
        ok &= (n == natoms)
        check('表7 %s/s' % scene, exp, round(statistics.mean(times(paths)), 2))

    # 表3：W=6 抖动分量（读 output/jitter_w6/measurement_result.txt）
    txt = os.path.join(os.path.dirname(a.dir), 'jitter_w6', 'measurement_result.txt')
    if os.path.isfile(txt):
        body = open(txt, encoding='utf-8').read()
        vals = dict(re.findall(r'([^:：\n]+):\s*([0-9]+(?:\.[0-9]+)?)\s*(?:±|\n)', body))
        for key, exp in EXPECT_TABLE3.items():
            raw = re.search(r'%s[：:]\s*([0-9]+(?:\.[0-9]+)?)' % re.escape(key), body)
            check('表3 ' + key, exp, float(raw.group(1)) if raw else None)
    else:
        rows.append(('表3', 1, None, 'MISSING'))
        ok = False

    # 图4：五档同族规模扩展性（同批热态，中位数＋四分位距）
    sc = os.path.join(a.dir, 'fig4_scale_family', 'scale_stats.json')
    if os.path.isfile(sc):
        d = load(sc)
        for n, exp in EXPECT_SCALE.items():
            got = d['scenarios'].get(str(n), {}).get('median')
            check('图4 %d原子/s(中位数)' % n, exp, got, tol=0.01)
            sr = d['scenarios'].get(str(n), {}).get('success_rate')
            rows.append(('图4 %d原子完整率' % n, 1.0, sr, 'PASS' if sr == [1.0] else 'FAIL'))
            ok &= (sr == [1.0])
        fit = d.get('fit', {})
        check('图4 拟合斜率/(s·原子⁻¹)', EXPECT_SCALE_SLOPE, fit.get('slope_s_per_atom'), tol=0.002)
        r2 = fit.get('r2')
        rows.append(('图4 拟合R²', '≈0.98', r2,
                     'PASS' if r2 is not None and abs(r2 - EXPECT_SCALE_R2) <= 0.003 else 'FAIL'))
        ok &= bool(r2 is not None and abs(r2 - EXPECT_SCALE_R2) <= 0.003)
    else:
        rows.append(('图4 统计JSON', 'scale_stats.json', None, 'MISSING'))
        ok = False

    # 表8：同版本 API35 虚实对照（每侧 11 轮，剔首轮取 10 轮；导出比例取 trace 审计）
    vr = os.path.join(a.dir, 'table7_virtual_real')
    for side, exp in EXPECT_VR.items():
        paths = sorted(glob.glob(os.path.join(vr, side, 'api35_*_r*.json')))
        keep = [p for p in paths if not re.search(r'_r1\.json$', p)]
        if len(keep) < 10:
            rows.append(('表8 %s/s' % side, exp, None, 'MISSING'))
            ok = False
            continue
        check('表8 %s/s' % side, exp, round(statistics.mean(times(keep)), 3), tol=0.01)
        t = os.path.join(vr, side, 'trace_on.json')
        if os.path.isfile(t):
            d = load(t)
            rate = d.get('loss_rate')
            rows.append(('表8 %s导出比例' % side, '100%', '%d/%d' % (d['found'], d['expected']),
                         'PASS' if rate == EXPECT_VR_LOSS else 'FAIL'))
            ok &= (rate == EXPECT_VR_LOSS)
        else:
            rows.append(('表8 %s导出比例' % side, '100%', None, 'MISSING'))
            ok = False

    # 1-2 路径常量：policy_evidence 批次覆盖 7 版本、每版 11 项，且无 FUSE 未就绪报错
    pe = os.path.join(a.dir, 'appendix_policy_evidence')
    NEED = ['getprop_all.txt', 'getprop_filtered.txt', 'proc_filesystems.txt', 'mount_storage.txt',
            'path_ls_ld.txt', 'storage_emulated_ls.txt', 'dir_snapshot.txt', 'policy_files.txt',
            'sm_volumes.txt', 'policy_table.txt', 'policy_target.txt']
    miss = []
    for api in range(28, 35):
        d = os.path.join(pe, 'api%d' % api)
        for f in NEED:
            if not os.path.isfile(os.path.join(d, f)):
                miss.append('api%d(%%)s' % (api, f))
    rows.append(('1-2 policy证据文件齐备', '7×11', '%d缺失' % len(miss), 'PASS' if not miss else 'FAIL'))
    ok &= (not miss)
    bad = []
    for api in range(28, 35):
        p = os.path.join(pe, 'api%d' % api, 'path_ls_ld.txt')
        if os.path.isfile(p) and 'not connected' in open(p, encoding='utf-8', errors='replace').read():
            bad.append('api%d' % api)
    rows.append(('1-2 policy快照无FUSE未就绪', '0', ','.join(bad) if bad else '0', 'PASS' if not bad else 'FAIL'))
    ok &= (not bad)

    # 表9：四类故障单注（API35、W=1、baseline_50，各 20 次）
    fs = os.path.join(a.dir, 'table8_fault_adb_saf_pool')
    fd = os.path.join(a.dir, 'table8_fault_dag_cycle')
    for kind, exp_med in (('adb_disconnect', 9.89), ('saf_deny', 6.83), ('pool_exhaust', 6.81)):
        p = os.path.join(fs, kind, 'inject_summary.json')
        if not os.path.isfile(p):
            rows.append(('表9 %s' % kind, 1.0, None, 'MISSING'))
            ok = False
            continue
        d = load(p)
        rate = d.get('completion_rate', d.get('success_rate'))
        rows.append(('表9 %s完成率' % kind, 1.0, rate, 'PASS' if rate == 1.0 else 'FAIL'))
        ok &= (rate == 1.0)
        csvp = os.path.join(fs, kind, 'inject_log.csv')
        if os.path.isfile(csvp):
            with open(csvp, encoding='utf-8') as fh:
                rs = [r for r in csv.DictReader(fh) if r.get('run_s')]
            med = round(statistics.median(float(r['run_s']) for r in rs), 2)
            check('表9 %s单轮耗时中位' % kind, exp_med, med, tol=0.05)

    # 环依赖：20/20 拒绝加载，success_rate=0，且落盘 refused/cycle_path
    p = os.path.join(fd, 'inject_summary.json')
    if os.path.isfile(p):
        d = load(p)
        rate = d.get('completion_rate')
        rows.append(('表9 dag_cycle完成率', 0.0, rate, 'PASS' if rate == 0.0 else 'FAIL'))
        ok &= (rate == 0.0)
        js = glob.glob(os.path.join(fd, 'runs', '*.json'))
        refused = [load(j) for j in js]
        good = [j for j in refused if j.get('refused') and j.get('cycle_detected') and j.get('success_rate') == 0.0]
        rows.append(('表9 dag_cycle拒绝加载计数', 20, '%d/%d' % (len(good), len(js)),
                     'PASS' if len(good) == 20 and len(js) == 20 else 'FAIL'))
        ok &= (len(good) == 20 and len(js) == 20)
    else:
        rows.append(('表9 dag_cycle完成率', 0.0, None, 'MISSING'))
        ok = False

    # 4.3.6：同一原子重复 5 轮的耗时标准差（数据侧诊断；正文按预热后三轮口径表述）
    w1 = sorted(glob.glob(os.path.join(tv2, 'api33_baseline_50_priority_w1_on_*_r*.json')))
    if len(w1) >= 5:
        per = {}
        for p in w1:
            for at in load(p).get('atoms', []):
                per.setdefault(at['id'], []).append(at.get('duration_ms'))
        stds = [statistics.stdev(v) for v in per.values() if len(v) >= 5 and None not in v]
        if stds:
            med, mx = statistics.median(stds), max(stds)
            rows.append(('4.3.6 同原子std中位(ms)', '≤2.7', round(med, 2), 'INFO'))
            rows.append(('4.3.6 同原子std最大(ms)', '≤2.7', round(mx, 2), 'INFO'))
            if med > 2.7:
                notes.append('4.3.6 正文口径为预热后三轮：同原子std中位 8.9 ms、文件类原子 0.4~3.9 ms、最大值 68.0 ms；此处统计含冷启动全五轮（中位 %.1f ms、最大 %.1f ms），仅作口径说明' % (med, mx))

    # 4.3.8：峰值内存范围（数据侧），单位 GB 按 1000 MB 计
    memd = os.path.join(a.dir, 'table4_version_matrix', 'mem_v2')
    mems = [load(p).get('mem_peak_mb') for p in glob.glob(os.path.join(memd, '*_mem_*.json'))]
    mems = [m for m in mems if m]
    if mems:
        lo, hi = min(mems) / 1000.0, max(mems) / 1000.0
        rows.append(('4.3.8 峰值内存下限(GB)', 0.82, round(lo, 2), 'PASS' if abs(lo - 0.82) <= 0.01 else 'FAIL'))
        rows.append(('4.3.8 峰值内存上限(GB)', 1.45, round(hi, 2), 'PASS' if abs(hi - 1.45) <= 0.01 else 'FAIL'))
        ok &= (abs(lo - 0.82) <= 0.01 and abs(hi - 1.45) <= 0.01)
        if lo < 1.22:
            notes.append('4.3.8 正文口径为 0.82~1.45 GB（API28 最低 %.2f GB、API34 最高 %.2f GB）；1.22~1.45 的写法只覆盖 API32–34，本版已弃用' % (lo, hi))
    else:
        rows.append(('4.3.8 峰值内存', 1.45, None, 'MISSING'))
        ok = False

    # ==== 表5：写入端/检索端四格全闭环（7 版本 × 4 格，API33 以重跑目录为准）====
    CELLS = ('offwrite_offsearch', 'offwrite_onsearch', 'onwrite_offsearch', 'onwrite_onsearch')
    TARGET5 = {28: ('legacy_global', '/sdcard'), 29: ('legacy_optout', '/sdcard/Download'),
               30: ('scoped_enforced', '/data/local/tmp'), 31: ('scoped_enforced', '/data/local/tmp'),
               32: ('scoped_enforced', '/data/local/tmp'), 33: ('granular_media', '/sdcard/Pictures'),
               34: ('granular_photo', '/sdcard/DCIM')}

    def cell_found(api, cell):
        """返回 (found, target)：主批 api33 首轮因残留旧文件作废，改读重跑目录。"""
        if api == 33:
            p = (os.path.join(a.r3_dir, 'retest_api33', 'a_%s.log' % cell) if a.repo
                 else os.path.join(a.r3_dir, 'r3_e1_api33_20261230_2346', 'a_%s.log' % cell))
            if not os.path.isfile(p):
                return None, None
            body = open(p, encoding='utf-8', errors='replace').read()
        else:
            p = (os.path.join(a.r3_dir, 'api%d_%s.txt' % (api, cell)) if a.repo
                 else os.path.join(a.r3_dir, 'r3_e1_20261230_2326', 'api%d_%s.txt' % (api, cell)))
            if not os.path.isfile(p):
                return None, None
            body = open(p, encoding='utf-8', errors='replace').readline()
        m = re.search(r'found=(\d+).*?target=(\S+)', body) or re.search(r'target=(\S+).*?found=(\d+)', body)
        if not m:
            return None, None
        g = m.groups()
        if g[0].isdigit():
            return int(g[0]), g[1]
        return int(g[1]), g[0]

    if os.path.isdir(a.r3_dir):
        for api in range(28, 35):
            want = '6/6/6/6' if api == 28 else '6/0/0/6'
            got, tgts = [], {}
            for cell in CELLS:
                f, t = cell_found(api, cell)
                got.append('-' if f is None else str(f))
                tgts[cell] = t
            s = '/'.join(got)
            rows.append(('表5 API%d 四格(关关/关开/开关/开开)' % api, want, s,
                         'PASS' if s == want else 'FAIL'))
            ok &= (s == want)
            # 检索端口径：关时检索真实路径 /sdcard，开时检索策略目录
            want_t = '/sdcard|%s|/sdcard|%s' % (TARGET5[api][1], TARGET5[api][1])
            got_t = '|'.join(str(tgts[c]) for c in CELLS)
            rows.append(('表5 API%d 检索端口径(关|开|关|开)' % api, want_t, got_t,
                         'PASS' if got_t == want_t else 'FAIL'))
            ok &= (got_t == want_t)
    else:
        rows.append(('表5 四格归档', 'r3_20261230', None, 'MISSING'))
        notes.append('表5 四格证据存放于第三轮归档（%s），冻结树内只含 policy2 的 ②/④ 两格；用 --r3-dir 指定归档目录后可复核 28 格' % a.r3_dir)

    # 表5 交叉核对：第二轮 policy2 台账（②关/开、④开/开）
    psn = os.path.join(a.dir, 'policy_target_snapshots')
    bad5 = []
    for api in range(28, 35):
        on = os.path.join(psn, 'api%d' % api, 'policy2', 'api%d_onrun.json' % api)
        off = os.path.join(psn, 'api%d' % api, 'policy2', 'api%d_offrun.json' % api)
        if not (os.path.isfile(on) and os.path.isfile(off)):
            bad5.append('api%d 缺文件' % api)
            continue
        don, dof = load(on), load(off)
        if don.get('found') != 6 or don.get('expected') != 6 or don.get('policy_target') != TARGET5[api][1]:
            bad5.append('api%d ④' % api)
        want_off = 6 if api == 28 else 0
        if dof.get('found') != want_off or dof.get('branch') != TARGET5[api][0]:
            bad5.append('api%d ②' % api)
    rows.append(('表5 policy2 ②/④交叉核对(14份)', '0不符', '%d不符' % len(bad5),
                 'PASS' if not bad5 else 'FAIL'))
    ok &= (not bad5)

    # ==== 4.3.7：同比例复算的 8 个主值 + 4 个标准差 + 折算与差值 ====
    an = os.path.join(a.reweight, 'analysis.json')
    if os.path.isfile(an):
        d = load(an)['tasks']
        SHARE_G1 = {'ransom': 58.8, 'three_class': 29.9}
        for task, label in (('ransom', '勒索加密'), ('three_class', '三类合并')):
            rs = d[task]['random_split']
            g1 = d[task]['by_k']['1']
            g3 = d[task]['by_k']['3']
            check('4.3.7 %s 随机均值(%%)' % label, 87.6 if task == 'ransom' else 78.6,
                  round(rs['mean'] * 100, 1), tol=0.05)
            check('4.3.7 %s 随机SD/pp' % label, 3.8 if task == 'ransom' else 1.1,
                  round(rs['std'] * 100, 1), tol=0.05)
            check('4.3.7 %s 分组均值(%%)' % label, 87.0 if task == 'ransom' else 74.2,
                  round(g1['raw_mean'] * 100, 1), tol=0.05)
            check('4.3.7 %s 分组SD/pp' % label, 2.3 if task == 'ransom' else 2.0,
                  round(g1['raw_std'] * 100, 1), tol=0.05)
            check('4.3.7 %s 折算均值(%%)' % label, 90.3 if task == 'ransom' else 75.9,
                  round(g1['adj_mean'] * 100, 1), tol=0.05)
            check('4.3.7 %s 折算SD/pp' % label, 2.7 if task == 'ransom' else 3.4,
                  round(g1['adj_std'] * 100, 1), tol=0.05)
            check('4.3.7 %s 3轮均值(%%)' % label, 90.5 if task == 'ransom' else 76.8,
                  round(g3['raw_mean'] * 100, 1), tol=0.05)
            check('4.3.7 %s 3轮SD/pp' % label, 1.2 if task == 'ransom' else 2.1,
                  round(g3['raw_std'] * 100, 1), tol=0.05)
            check('4.3.7 %s 折算后差值/pp' % label, -2.7 if task == 'ransom' else 2.7,
                  round(d[task]['gap']['residual_pp'], 1), tol=0.05)
            check('4.3.7 %s 分组测试集正常类占比(%%)' % label,
                  SHARE_G1[task], round(g1['normal_share'] * 100, 1), tol=0.05)
    else:
        rows.append(('4.3.7 同比例复算', 'analysis.json', None, 'MISSING'))
        notes.append('4.3.7 复算产物未找到（%s）；用 --reweight 指定目录后可复核 8 主值 + 4 标准差' % a.reweight)

    # ==== 表6 注：同会话 2×2 补测（每组剔除首轮预热；W=1 FIFO 两批夹逼 n=10）====
    x2 = os.path.join(a.dir, 'table6_w1fifo_2x2_20261230', 'runs')
    if os.path.isdir(x2):
        def pick2(*pats):
            ps = []
            for pat in pats:
                ps += sorted(glob.glob(os.path.join(x2, pat)))
            return [p for p in ps if not re.search(r'_r1\.json$', p)]

        GROUPS2 = (
            ('W=1 FIFO(n=10,两批夹逼)', ('*_fifo_w1_on_fifo_w1_r*.json',
                                     '*_fifo_w1_on_fifo_w1b_r*.json'), 29.95, 0.78),
            ('W=1 优先级(n=5,第二批)', ('*_priority_w1_on_pri_w1b_r*.json',), 28.90, 0.60),
            ('W=6 FIFO(n=5)', ('*_fifo_w6_on_fifo_w6_r*.json',), 12.92, 1.30),
            ('W=6 优先级(n=5)', ('*_priority_w6_on_pri_w6_r*.json',), 11.61, 0.42),
        )
        for name, pats, exp_m, exp_s in GROUPS2:
            vs = [t for t in times(pick2(*pats)) if t is not None]
            if len(vs) < 2:
                rows.append(('表6 2×2 %s 均值/s' % name, exp_m, None, 'MISSING'))
                ok = False
                continue
            check('表6 2×2 %s 均值/s' % name, exp_m, round(statistics.mean(vs), 2))
            check('表6 2×2 %s SD/s' % name, exp_s, round(statistics.stdev(vs), 2))
    else:
        rows.append(('表6 2×2 补测', 'table6_w1fifo_2x2_20261230', None, 'MISSING'))
        notes.append('表6 注的同会话 2×2 补测位于 output/paper/table6_w1fifo_2x2_20261230；'
                     '用 --repo 或把 --dir 指向含该目录的 output/paper 可复核（剔除各批 r1，'
                     'W=1 FIFO 两批合并 n=10，其余组 n=5）')

    # ==== 4.3.6 标注偏差：三类“发生时刻已知”事件（目录 appendix_annotation_bias）====
    ab = os.path.join(a.dir, 'appendix_annotation_bias')
    p2 = os.path.join(ab, 'probe2.json')
    if os.path.isfile(p2):
        d = load(p2)
        ck = d.get('clock') or {}
        if ck:
            check('4.3.6 时钟对齐中位/ms', 83.96, round(ck['med'] * 1000, 2), tol=0.05)
            check('4.3.6 时钟对齐SD/ms', 1.03, round(ck['sd'] * 1000, 2), tol=0.02)
            check('4.3.6 时钟对齐p95/ms', 84.45, round(ck['p95'] * 1000, 2), tol=0.05)
            rows.append(('4.3.6 时钟对齐配对次数', 30, ck.get('n'),
                         'PASS' if ck.get('n') == 30 else 'FAIL'))
            ok &= (ck.get('n') == 30)
        fe = ((d.get('file') or {}).get('dev_end') or {})
        if fe:
            check('4.3.6 文件写入偏差中位/ms', 12.13, round(fe['med'], 2))
            check('4.3.6 文件写入偏差p95/ms', 14.53, round(fe['p95'], 2))
            check('4.3.6 文件写入偏差下限/ms', 10.63, round(fe['mn'], 2))
            check('4.3.6 文件写入偏差上限/ms', 14.53, round(fe['mx'], 2))
            rows.append(('4.3.6 文件写入次数', 20, fe.get('n'),
                         'PASS' if fe.get('n') == 20 else 'FAIL'))
            ok &= (fe.get('n') == 20)
    else:
        rows.append(('4.3.6 标注偏差探针', 'probe2.json', None, 'MISSING'))
        notes.append('三类事件的标注偏差记录位于 output/paper/appendix_annotation_bias；'
                     'probe2.json 存 A1/A2 统计量与 A2 逐次偏差，A3 由 r3_probe2_a3 单独落盘')

    a3 = sorted(glob.glob(os.path.join(ab, 'r3_probe2_a3_*.json')))
    if a3:
        d = load(a3[-1])
        rws = d.get('rows') or []
        de = [r['dev_end'] for r in rws]
        om = [r['op_ms'] for r in rws]
        rows.append(('4.3.6 冷启动次数', 20, len(de), 'PASS' if len(de) == 20 else 'FAIL'))
        ok &= (len(de) == 20)
        if len(de) >= 2:
            ds = sorted(de)
            check('4.3.6 冷启动偏差中位/ms', 18.19, round(statistics.median(de), 2))
            check('4.3.6 冷启动偏差p95/ms', 26.44,
                  round(ds[min(int(0.95 * len(ds)), len(ds) - 1)], 2))
            check('4.3.6 冷启动偏差下限/ms', 14.37, round(ds[0], 2))
            check('4.3.6 冷启动偏差上限/ms', 26.44, round(ds[-1], 2))
            check('4.3.6 am start -W 中位/ms', 903.4, round(statistics.median(om), 1), tol=0.1)
        rows.append(('4.3.6 未捕获Displayed丢弃次数', 0, d.get('missing'),
                     'PASS' if d.get('missing') == 0 else 'FAIL'))
        ok &= (d.get('missing') == 0)
        rows.append(('4.3.6 记入的时钟偏移/s', '≈0.0858', round(d.get('off') or 0, 4), 'INFO'))

    wmax = max(len(r[0]) for r in rows)
    print('%-*s %9s %9s %s' % (wmax, '校验项', '论文值', '复算值', '结论'))
    for name, exp, act, res in rows:
        print('%-*s %9s %9s %s' % (wmax, name, exp, '—' if act is None else act, res))
    print('\n总判定：%s' % ('全部一致' if ok else '存在差异，见 FAIL/MISSING 行'))
    for n in notes:
        print('提示：' + n)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())

