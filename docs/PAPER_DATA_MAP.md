# 论文数据映射表（PAPER_DATA_MAP）

本表把《多版本 Android 分区存储下原子化取证数据集生成方法》正文中的每个表、图和关键数字，映射到仓库内的脚本、数据文件和复算命令。**表里的“复算值”由 `experiments/paper/verify_paper_claims.py` 自动核对，对外发布前必须跑通。**

统一口径：

- 运行时统一入口 `experiments/paper/run_parallel.py`（并发引擎）。旧的 `experiments/run_real_device.py` 为串行入口，不产生并发，其输出不得与本文数据混用。
- `W=1` 指并发上限为 1，不是旧串行入口。
- 每组重复 5 次，前两轮为冷启动预热；**表4 取后三轮中位数**，**图3、表6、表7 取 5 轮均值±样本标准差**（表6 ④组为 20 轮合并）；**图4 取 5 轮中位数，误差棒为四分位距**（同批热态采集，不用均值±标准差）。
- **表6 注的同会话 2×2 补测**另立口径：每组剔除各批的 `r1` 预热轮，W=1 FIFO 以先后两批合并（n=10，用两批均值之差作会话内漂移界），其余三组取第二批 5 轮（n=5）。
- **表5 四格**数值为 6 条标准痕迹中可检索到的条数；API 33 首轮因命中 2026-11-16 旧残留而作废，一律以 `retest_api33/` 的重跑为准。
- 一键校验：仓库内执行 `python experiments/paper/verify_paper_claims.py --repo`，脚本会把第三轮四组证据按本仓库目录布局读取（`--repo` 会自动把 `--r3-dir`、`--reweight` 指向 `output/paper` 下的对应子目录）。

| 论文位置 | 数字 | 脚本 | 数据（仓库内路径） | 复算命令 | 说明 |
|---|---|---|---|---|---|
| 表3 抖动分解 | 10.26±1.90、14.82±0.84、0.66、29.60±3.15、合计 54.68 | `experiments/paper/measure_jitter.py`（复测用）；表3 定值出自 2026-08-22 的 W=6 采集 | `output/jitter_w6/measurement_result.txt`（汇总值，含三项均值±标准差与 kernel_jitter）、`clock_read_100.txt`（读取窗原始 100 次） | `python experiments/paper/verify_paper_claims.py --repo`（表3 段） | 合计＝前二项＋读取窗长；内核调度噪声（kernel_jitter）单列“—”，不参与合计与占比。**两项缺口**：① 1000 次原始采样日志当时未写盘，未归档，只能核到汇总值；② 另有 2026-11-13 的一次重测，含 host overhead 扣除、api33 出现负值，方法本身不成立，已移出发布集，不用于核对表3 |
| 表4 版本×耗时 | 11.27/10.79/24.11/7.12/8.67/6.93/7.74（W=1，n=3 中位） | `run_parallel.py`、`version_policy.py`、`run_matrix.py` | `output/paper/table4_version_matrix/session_v2/runs/api{28..34}_on_r{3,4,5}.json/<同名运行记录>.json`；适配关闭组 `api*_off_r1.json` | 同上（表4 段） | 逐轮原始耗时随本仓库公开，正文表4 注所指即此 |
| 图3 / 4.3.1 W 敏感性 | 6.86、6.39、6.61、6.51、6.48、6.53、6.48 | `run_parallel.py --max-concurrency W` | `output/paper/table5_6_and_fig3_timing/timing_v2/api33_baseline_50_priority_w{1,2,3,4,6,8,12}_on_wm*_r1..5.json` | 同上（图3 段） | W=1 含冷启动，取后三轮均值；W≥2 取五轮均值 |
| 表6 消融 | ①43.47 ②15.34 ③13.65 ④42.35 | ①②③ `run_parallel.py`（`--scheduler priority/fifo`）；④ `run_parallel.py --atomic-mode single` | ①②③ `output/paper/table5_6_and_fig3_timing/timing_v2/api33_high_parallel_120_*`；④ `output/paper/table5_ablation_group4/hp120_single_1436_api33`、`_1447_api33`、`_1454_api33`、`_1502_api34`（共 20 轮） | 同上（表6 段） | ②即 FIFO 就绪顺序对照，`--scheduler basic` 为兼容别名，落盘统一记 fifo。①→② 同时改变了并发上限与出队顺序，单因素分解见表6 注的 2×2 补测行 |
| 表6 注 同会话 2×2 补测 | W=1 FIFO 29.95±0.78、W=1 优先级 28.90±0.60、W=6 FIFO 12.92±1.30、W=6 优先级 11.61±0.42 | `run_parallel.py --max-concurrency W --scheduler priority\|fifo`（四组在同一会话内依次采集） | `output/paper/table6_w1fifo_2x2_20261230/runs/`（四组共 36 份，文件名 `api33_high_parallel_120_{fifo|priority}_w{N}_on_*_rN.json`，其中 `w1b` 为 W=1 FIFO 的第二批补测） | 同上（表6 2×2 段，8 项） | 每组剔除各批 `r1`：W=1 FIFO 两批合并 n=10，其余 n=5。据此得顺序因子 1.04／1.11、并发因子 2.32／2.49，以 2.83 为基准扣除顺序分量后并发上限单独贡献 2.55～2.72。该补测组与①②③④ 分属不同会话，绝对值相差约 34%，**只用于比值分解，不与表内合并统计** |
| 表7 恶意场景 | 隐私 36/2.39±0.31、钓鱼 46/2.85±0.11、勒索 35/2.32±0.02 | `run_parallel.py`（W=1，同会话 5 轮） | `output/paper/table5_6_and_fig3_timing/timing_v2/api33_malicious_{privacy,phishing,ransomware}_priority_w1_on_*_r1..5.json` | 同上（表7 段） | 原子数为 `total_nodes`，耗时为 5 轮均值 |
| 表8 虚实对比 | 模拟器(API35) 2.06±0.26/100%、Pixel 7 真机(API35) 1.53±0.05/100% | `run_parallel.py`（同一勒索场景，两侧各 11 轮、剔首轮取 10 轮，`--serial` 显式绑定设备） | `output/paper/table7_virtual_real/{sim,real}/`（真机侧 `serial` 已脱敏） | 不计入自动校验 | 逐类原子比例与复现命令见同目录 `README.md` |
| 表9 场景完整执行率 | ADB断开 100%（20/20）9.89 s；SAF拒绝 100% 6.83 s；池占满 100% 6.81 s；环依赖 0%（20/20拒绝加载）0.00 s | `experiments/paper/fault_inject.py`、`run_parallel.py`（加载期环检测）、`package_results.sh` | `output/paper/table8_fault_adb_saf_pool/{adb_disconnect,saf_deny,pool_exhaust}/`＋`output/paper/table8_fault_dag_cycle/` | 同上（表9 段，6 项断言） | API35、W=1、baseline_50、各 20 次；环依赖为预期拒绝加载，`completion_rate=0` 不表示机制失效 |
| 表5 策略分支 × 适配开关四格 | 6 条标准痕迹的检出条数：API 28 四格均 6/6；API 29～34 为 6/0/0/6（顺序为关写·关查／关写·开查／开写·关查／开写·开查） | `version_policy.py`、`storage_probe.py`、`collect_policy_evidence.sh` | `output/paper/table5_policy_matrix_20261230/`：顶层 53 份 `api{28..34}_{offwrite\|onwrite}_{offsearch\|onsearch}.txt` 为四格逐版本结果；`audit/` 14 份 trace 审计；`runs/` 14 份运行记录；API 33 首轮作废后的重跑在 `retest_api33/`（`a_{格}.log` 四份 ＋ `audit/` 2 份 ＋ `runs/` 2 份） | 同上（表5 段，28 格 ＋ 14 项检索端口径） | ②③两列为写读错配：痕迹已生成，落点与检索目录不一致，故 0/6；①④两列为同口径，故 6/6。API 29 的策略目录为 `/sdcard/Download`、API 30～32 以 `/data/local/tmp` 代理、API 33 为 `/sdcard/Pictures`、API 34 为 `/sdcard/DCIM`。API 33 首轮 `/sdcard/Pictures` 命中 2026-11-16 旧残留导致 ①格误报，已清场重跑，首轮结果标记作废（`INVALID_api33.txt`）；`/data/media/0` 在 shell 下报 Permission denied 属预期，以 `/storage/emulated/0` 与 `/mnt/user/0/primary` 为准 |
| 1-2 路径常量与目录快照 | 7 版本 × 每版 11 项 | `collect_policy_evidence.sh`、`storage_probe.py` | `output/paper/appendix_policy_evidence/api{28..34}/`（每版 11 个文件）；决策值 `output/paper/policy_target_snapshots/api{28..34}/`（每版 2 个 JSON） | 同上（1-2 段，7×11 齐备性 ＋ 无 FUSE 未就绪） | 应用内 MediaStore/SAF 行为需另配原型应用，见 `experiments/paper/README.md` 第五节；API 33 首采时 FUSE 未就绪，已按“等 `/storage/emulated/0` 可列举”补采覆盖 |
| 4.3.6 重复运行抖动 | 预热后三轮同原子耗时标准差：中位 8.9 ms；文件类原子 0.4~3.9 ms；UI 与进程启停类最高 68.0 ms | `run_parallel.py`（5 轮） | `output/paper/table5_6_and_fig3_timing/timing_v2/api33_baseline_50_priority_w1_on_*_r1..5.json` | `python experiments/paper/verify_paper_claims.py --repo` 输出对应 INFO 行（不做判定） | 正文已据实改写。“≤2.7 ms”在五轮（含冷启动）口径下不成立——全 5 轮标准差中位 55.4 ms、最大 1949 ms，主因是文件类与 UI_INPUT 首轮冷启动；故改按预热后三轮统计并分操作类型说明，与表3 的 1000 次抖动分解口径不同。该量刻画“同一原子重复执行的稳定性”，**不是**标注时刻的绝对偏差，后者见下一行 |
| 4.3.6 标注偏差（三类发生时刻已知的事件） | 时钟对齐：中位 83.96 ms（SD 1.03、p95 84.45，n=30）；文件写入：偏差中位 12.13 ms（p95 14.53、范围 10.63～14.53，n=20）；冷启动：偏差中位 18.19 ms（p95 26.44、范围 14.37～26.44，n=20），对应 `am start -W` 中位 903.4 ms | `r3_probe2.py`（A1 时钟对齐、A2 文件写入）、`r3_probe2_a3.py`（A3 冷启动） | `output/paper/appendix_annotation_bias/`：`probe2.json`（`clock`/`rtt` 为 30 次配对的统计量，`file.rows` 为 20 条逐次偏差）、`r3_probe2_a3_20261230_2320.json`（`rows` 20 条、`missing=0`）、两个脚本与 `files.txt`/`SHA256SUMS` | 同上（4.3.6 标注偏差段，14 项） | 真值一律由设备侧独立记录给出：A1 取设备 `date +%s.%N` 与主机发出的中点时刻配对，A2 取内核 `stat -c %y` 的纳秒级 mtime，A3 取 logcat `Displayed` 行。A1 **只落盘统计量**（逐次 off 与 rtt 仅存内存），A2/A3 落逐次偏差；A3 因 `probe2.py` 的 logcat 段 `rows=0`，改由 `r3_probe2_a3.py` 单独采集（各 20 次）。三类事件的 ADB 往返中位为 17.77～21.56 ms |
| 4.3.7 下游验证 | 随机划分 87.6%±3.8／78.6%±1.1；分组划分 87.0%±2.3／74.2%±2.0（**主报告值**）；按测试集正常类占比折算 90.3%±2.7／75.9%±3.4；正常轮增至 3 轮后 90.5%±1.2／76.8%±2.1；四分类 47.3% | `experiments/paper/recalc_downstream_grouped.py`、`r3_class_reweight.py`、`analyze_r3.py`、`probe.py`、`r3_rand_seeds.py` | `output/paper/downstream_split_grouped_20261230/`：`analysis.json`（各任务随机／分组／折算均值与差值）、`results.json`（逐折结果）、`rand_seeds.json`、`runs_cache.jsonl`、`run.log`／`run_rand_seeds.log`；分组键定义另见 `output/paper/downstream_split/split_summary.json` | 同上（4.3.7 段，20 项） | 两条任务线上的两组数字分别对应“勒索加密（二分类）”与“三类合并（二分类）”。随机划分下测试集正常类占比 50.6%／29.9%，分组划分下为 58.8%／29.9%，故另给折算值；分组划分的测试集稀有类占比更低，是主报告值。**训练样本集不随仓库公开**（1185 条，见 `docs/DATA_CARD.md` 缺口第 4 条），但复算产物已入库，数字可逐项核对 |
| 4.3.9 故障注入 | 四类各 20 次；ADB 断开单轮中位 9.89 s（最长 12.36 s），基线约 6.8 s | `experiments/paper/fault_inject.py` | 同表9 路径 | 同表9 | 边方向语义为 `A.depends_on:[B]` ⇒ 边 B→A，构造真环须把尾节点追加到首节点 `depends_on`；旧批 `dag_cycle`（指纹 `60d7d6dd45de4eb4`）未成环，已作废 |
| 4.3.8 峰值内存 | **0.82~1.45 GB**（API28 818.7–833.1 MB 最低，API34 1447.3 MB 最高；各版 3 次采样取峰；GB 按 1000 MB 计） | `run_parallel.py`（记忆采样模式） | `output/paper/table4_version_matrix/mem_v2/api{28..34}_baseline_50_priority_w1_on_mem_{1,2,3}.json` 的 `mem_peak_mb`（21 个采样） | 同上（4.3.8 段） | 正文已按实测改为“0.82~1.45 GB（最低 API28、最高 API34）”，结论“未超 2 GB”成立；早期稿写的 1.22~1.45 只覆盖 API32–34 |
| 表2 原子清单 | 4 类原子、共 20 种操作 | `core/executor/atomic_ops.py` | 无独立数据，定义即代码 | 不计入自动校验 | 数量与场景 yaml 的节点类型一致 |
| 图1 / 图2 | 调度流程与四层架构示意 | — | 示意图，无数据依赖 | 不计入自动校验 | 两图均按实现绘制，不承载数值 |
| 图4 规模扩展性 | 20/30/50/80/100 原子五档：2.094/4.048/6.146/10.866/11.948 s（中位数）；拟合 0.126 s/原子、R²≈0.98 | `run_parallel.py`（`--max-concurrency 6 --scheduler priority --adapter on --serial emulator-5554`） | `output/paper/fig4_scale_family/scale_stats.json`（五档各 5 轮原始值、中位数、四分位距、峰值重叠与拟合，场景为 `config/scenarios/baseline_{20s,30,50,80,100s}.yaml`） | 同上（图4 段，14 项断言） | 五档由同一 50 步基准场景按 UI∶文件∶应用≈60∶24∶16 配置，20、30、80 步按原子数取整、偏差不超过 1 个原子；API33、W=6、同一会话连续采集（不重启以保热轨迹连续），整批前一轮预热。原生 `baseline_20.yaml`／`baseline_100.yaml` 构成比例与本族不同（100 步另含 4 个网络下载原子），不用于图4 |

## 一键校验

```bash
python experiments/paper/verify_paper_claims.py --repo
```

`--repo` 表示四组第三轮证据就在本仓库 `output/paper` 下，脚本按目录布局自行映射（表5 四格与 API33 重跑、表6 2×2 补测、4.3.7 复算产物、4.3.6 标注偏差）。输出逐项 PASS/FAIL；退出码 0 表示正文数字与仓库数据完全一致。任何 FAIL 都应先改数据或改文，不允许调小容差。

不带参数直接运行时，等价于 `--dir output/paper`，但表5 与 4.3.7 两段会因找不到批次目录而输出 MISSING 提示（`--r3-dir`／`--reweight` 的缺省值指向采集侧归档路径）；需要完整覆盖时请加 `--repo`。
