# 用 H20 Run 比较候选速度

平台样例通过后，使用诊断版在 H20 对实际计分形状做配对计时。一次 Run 内交替执行现役和候选，在相同数据、缓存条件和测量边界下得到每档完整入口耗时。平台正式分由 Submit 回执给出。

## 先跑通工具

在仓库根目录执行。Python 脚本使用标准库，离线生成源码和解析日志。macOS 或 Linux 可把 `python` 换成 `python3`。

```sh
python -B tools/h20-run/run_speed.py compose --fixture tools/h20-run/toy_run_fixture.cuh --output toy-pair-run.cu
python -B tools/h20-run/run_speed.py summarize tools/h20-run/sample.log --case 4096 --rounds 4
```

合成日志显示候选在 4/4 轮更快，节省量中位数为 **+0.150 µs**。真实玩具夹具默认测 8 轮，解析实际日志时使用默认 `--rounds 8`。玩具算子实现 `y[i] = x[i] + 1`，用独立 CPU 参考逐元素验算，供编译和移植练习。

## 用到真题

1. **固定输入和版本。** 冻结完整的现役和候选生产源码，记录 SHA-256。使用相同的计分形状、数据分布、地址对齐、步幅和合法边界，从自己的确定性输入生成对照。每个 case 给一个唯一短名，例如 `M512-N2048-K4096`。
2. **接入夹具。** 参考 [CUDA Event 框架](pair_cuda.cuh)和[玩具适配](toy_run_fixture.cuh)，让 `launch` 调用两份真实完整入口，arm 0 为现役，arm 1 起为候选。先重命名重复的入口、符号和宏，根据需要给实现加命名空间。用 `setup` 构造每种验算输入，`reset_output` 清候选输出，`compare` 等 GPU 完成后用独立参考验证基线和候选的完整输出。诊断版保留题面原始 ABI，并写完平台实际传入的输出。诊断输入和缓冲单独分配。
3. **核对计时边界。** `stream()` 返回计时流，CUDA events 夹住完整入口。多流实现把所有产出流的事件依赖接回计时流，再记录 stop。每轮每臂执行一次完整入口，按 AB、BA、BA、AB 轮换，默认 8 轮。预热在计时外，`prepare_sample` 对每臂施加相同准备。测热态时用相同的热身和复用条件。测冷态时每臂独立刷新或轮换输入区，刷新在 start 前完成。入口本身承担的打包、清零、同步和写回放进计时区间。
4. **组装并 Run。** 将两份已处理符号的源码作为 `compose` 的位置参数，传入本题夹具和一个新输出文件。命令打印输入与生成文件的 SHA-256。先照当场 FAQ 检查允许的头文件、诊断和资源上限。将生成的单文件用于 Run，把终态回执和完整原始输出保存为 UTF-8。遇到平台只展示样例状态时，检查诊断是否执行以及日志是否完整送达，按题面允许的方式或本机独立驱动复测。
5. **解析并判读。** 重复传入 `--case`，顺序与夹具一致。根据夹具设置传入 `--rounds`、`--arms`、`--scenarios`。缺档、缺轮、错序、校验失败、重复日志或缺完成标记会报错。存下源 SHA、设备、形状、工况、回执和逐档结果，生产版按日常流程冻结。

```sh
python -B tools/h20-run/run_speed.py compose baseline-body.cu candidate-body.cu --fixture my_fixture.cuh --output candidate-pair-run.cu
python -B tools/h20-run/run_speed.py summarize actual-run.txt --case small --case large --rounds 8
```

## 根据数字选线

- `median_us` 是该臂完整入口的中位时长。`paired_saved_us` 是逐轮用现役减候选后再取中位数，正值表示候选更快。`min_saved_us`、`max_saved_us` 和 `wins` 展示逐轮方向与波动。
- 先测同源 A/A，估计各档测量波动。候选的收益稳定高于 A/A 波动时推进。接近噪声或频繁变号时，换独立种子复测，核对缓存条件和真实分派。
- 用完整入口结果决定是否推进，用阶段计时定位成本。跨题、跨设备或不同缓存条件的数值各自保留。显存放不下两份实现时，分别用同一夹具运行，交错提交并穿插 A/A，记录为跨 Run 对照。
- 优先看有增分空间的档及其他档的回归。只有掌握当场标准耗时和计分公式时才回算估分，并记录估分条件。需要校准时比同 SHA 的 Run 和正式逐档耗时。

[队友 Playbook](../../PLAYBOOK.md) · [正式赛 FAQ](../../docs/FAQ-正式赛速查.md)
