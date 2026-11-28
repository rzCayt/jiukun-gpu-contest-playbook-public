# 正式赛 FAQ

供队友赛前快速核对。以赛场当场页面和每题题面为准。 [官方初赛](https://competition.iquestlab.com/contests/preliminary-round)

## CUDA 要检查哪些头文件？

- 常用基础头文件有 `<cuda_runtime.h>`、`<stdint.h>`、`<math.h>`。使用 FP16 或 BF16 时分别核对 `<cuda_fp16.h>`、`<cuda_bf16.h>`。使用 FP8、协作组或矩阵指令时再核对 `<cuda_fp8.h>`、`<cooperative_groups.h>`、`<mma.h>`。 [NVIDIA FP16 文档](https://docs.nvidia.com/cuda/cuda-math-api/cuda_math_api/group__CUDA__MATH__INTRINSIC__HALF.html) · [NVIDIA BF16 文档](https://docs.nvidia.com/cuda/cuda-math-api/cuda_math_api/group__CUDA__MATH__INTRINSIC__BFLOAT16.html)
- 提交前扫描整份源码的 `#include`，包括条件分支。每个头文件和库调用都按当题白名单核对。只需要无穷大时，优先核对能否使用 `<math.h>` 的 `INFINITY`。源文件能在本机编译后，再用赛场 Run 检查当场工具链与接口。

## Run 通过后怎样 Submit？

1. 先核对接口、输入范围、允许的库、输出精度和实际计时边界。用参考实现验算完整输出，并覆盖不同形状以及精度边界。
2. 冻结候选，记录源码 SHA-256。有多个依赖时一并记录版本。先用赛场 **Run** 检查编译、样例正确性和耗时。Run 只显示样例时，补上可做的全档验算和同条件对照。
3. 使用同一份冻结源码 **Submit**。核对编辑器全文、题号和场次。正式得分以 Submit 的有效回执为准。源码有改动就重新 Run。

## 编译错误会用掉提交次数吗？

**平台已经受理的 Submit 按一次正式提交记账，即使结果是 Compile Error。** 队长开场抄录平台显示的全题额度与剩余次数。页面超时先查原 attempt 和平台计数，等原单确定后再继续。团队共用评测位时，由总控安排 Run 和 Submit，合并队友的有效回执。

## 第一份成绩和后续高分怎么安排？

赛场按 10:00–18:00（UTC+8）开赛时，**12:00 前五题各提交一份经过 Run 的强基线，力争五题都有有效分**。此后团队把 A/B/C 各 **1000 分**、D/E 各 **1500 分**作为常规升级提交目标。Run 只显示耗时时，用可比的逐档标准时间或正式回执校准，并在台账标为估分。 [八小时协作](02-五题协作与Astra续审.md)
