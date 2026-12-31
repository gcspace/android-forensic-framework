# downstream_split_grouped_20261230

下游检测任务在“同类别比例”条件下的复算结果（采集日期 2026-12-30）。

## 文件

- `analysis.json`：主报告值——分组划分与随机划分的准确率、标准差、折算值与残差。
- `results.json`：逐次运行的原始指标。
- `rand_seeds.json`：随机划分所用的随机种子及其结果。
- `runs_cache.jsonl`：运行特征缓存（每条一行）。
- `r3_class_reweight.py`、`analyze_r3.py`、`probe.py`、`r3_rand_seeds.py`：复算脚本。
- `run.log`、`run_rand_seeds.log`：两次运行的日志。

## 口径

划分方式：按运行批次分组（同一 run 不跨训练与测试集）与随机分层两种；类别比例：正常样本与恶意样本按同类别比例对齐后再比较。二分类与四分类两种标注口径分别给出。

## 校验

`files.txt` 为文件清单，`SHA256SUMS` 为对应哈希，在本目录执行 `sha256sum -c SHA256SUMS` 校验。
