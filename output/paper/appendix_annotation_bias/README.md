# appendix_annotation_bias

对应论文 4.3.6 节"标注偏差"一段：以**发生时刻已知**的三类事件为真值，测量"标注时刻"相对真值的偏差，用以说明标注时刻的可信区间，替代 2.4 节中曾误用的"原子前后时间戳差"。

## 三类事件与真值口径

| 编号 | 事件 | 真值来源 | 标注时刻 | 次数 |
|---|---|---|---|---|
| A1 | 时钟对齐 | 设备侧 `date +%s.%N` | 主机侧取 host 发送与返回时刻的中点 | 30 次配对 |
| A2 | 文件写入 | 文件内核 `mtime`（`stat -c %y`） | `adb shell` 写命令返回时刻 | 20 次 |
| A3 | 冷启动 | logcat `ActivityTaskManager` 的 `Displayed` 行时间戳 | `adb shell am start -W` 返回时刻 | 20 次 |

偏差定义：`dev_end = 标注时刻 − 真值 − 时钟偏移`，单位 ms；`op_ms` 为该次 ADB 操作本身的耗时，属操作开销而非偏差。时钟偏移取 A1 的中位数（`probe2.json` 中 `clock.med`，脚本内变量 `OFF`；A3 单独测量时记入 `off`）。

## 文件

| 文件 | 说明 |
|---|---|
| `r3_probe2.py` | A1 + A2 测量脚本（同时尝试 A3，见下）；用法 `python3 r3_probe2.py <serial>` |
| `probe2.json` | A1、A2 输出。`clock`、`rtt` 为 30 次配对的**统计量**（`n/mean/med/sd/p95/mn/mx`，单位 s，乘 1e3 得 ms）；`file.rows` 为 20 次**逐次**记录（`dev_end`、`dev_start`、`op_ms`，单位 ms） |
| `r3_probe2_a3.py` | A3 测量脚本；用法 `python3 r3_probe2_a3.py <serial>` |
| `r3_probe2_a3_20261230_2320.json` | A3 输出。`rows` 为 20 条逐次记录，`off` 为所用时钟偏移（s），`missing` 为未捕获 `Displayed` 行而丢弃的次数（本次为 0） |
| `files.txt` / `SHA256SUMS` | 本目录索引与哈希；`sha256sum -c SHA256SUMS` 可校验 |

## 两点需要说明的口径

1. **A1 只落盘统计量，不落盘逐次配对值。** `r3_probe2.py` 把 30 次配对的偏移与往返时延在内存中算完即写入统计量，逐次值未单独保存；统计量可由脚本按同一流程重跑复现。A2、A3 的逐次记录均完整保留。
2. **`probe2.json` 中 `logcat.rows` 为空。** 该次运行未解析到 `Displayed` 行，故 A3 改由 `r3_probe2_a3.py` 单独测量（即 `r3_probe2_a3_20261230_2320.json`，20 次全部命中）。两文件不重复计入。

## 百分位取法

脚本采用最近秩（nearest-rank）：`p95 = sorted[:][min(n-1, int(0.95*n))]`。n = 20 时该索引取到最大值，故论文中 A2、A3 的 p95 等于各自最大值（A2 为 14.53 ms，A3 为 26.44 ms）。
