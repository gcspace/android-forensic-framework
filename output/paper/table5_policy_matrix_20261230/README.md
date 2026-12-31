# table5_policy_matrix_20261230

表5“各版本策略目录与适配开关 2×2 检出对照”的四格原始记录（采集日期 2026-12-30，API 28～34 共 7 个版本）。

## 文件命名

- `apiNN_onwrite_onsearch.txt` / `apiNN_onwrite_offsearch.txt` / `apiNN_offwrite_onsearch.txt` / `apiNN_offwrite_offsearch.txt`：四格中的一格对应一个文件。`onwrite`/`offwrite` 表示版本适配开或关时文件的落盘位置，`onsearch`/`offsearch` 表示检索是否按该版本策略目录进行。
- `apiNN_write_on.txt` / `apiNN_write_off.txt`：该版本适配开、关两种写入的实际落点清单。
- `audit/`：痕迹审计结果（`trace_apiNN_on.json`、`trace_apiNN_off.json`），给出期望痕迹集合与检出情况。
- `runs/`：对应的执行结果 JSON（`apiNN_baseline_50_priority_w1_on/off_*.json`）。
- `emu_NN.log`：各版本模拟器运行日志。
- `INVALID_api33.txt`：API 33 的首轮运行因前一版本残留文件造成误报，该轮作废，重跑记录在 `retest_api33/` 下。

## 校验

`files.txt` 为文件清单，`SHA256SUMS` 为对应哈希，在本目录执行 `sha256sum -c SHA256SUMS` 校验。
