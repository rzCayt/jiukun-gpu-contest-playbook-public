# 正式赛 FAQ

供队友赛前快速核对。以赛场当场页面和每题题面为准。 [官方初赛](https://competition.iquestlab.com/contests/preliminary-round)

## 哪些 CUDA 头文件容易导致编译错误？

从当题模板的头文件开始，每次只加实际用到的一项。优先排查下面几个有代表性的情况。

| 可疑头文件或报错 | 怎么修 |
|---|---|
| `<math_constants.h>`、`<cublasLt.h>` | 赛前说明的直接引用白名单未列出这两个 Toolkit 头文件。为用 `CUDART_INF_F` 添加 `<math_constants.h>` 曾触发练习赛预检。只需要无穷大时，用当题允许的 `<math.h>` 和 `INFINITY`。用到 cuBLASLt 时，按当题规定改为允许的原语或自编算子。 |
| `<cub/device/device_histogram.cuh>`、`<cub/block/block_histogram.cuh>` | 两个头文件同时引入曾在练习赛被拦截。当前白名单确认后再引入 CUB。需要直方图或扫描时，可用题目允许的 CUDA 原语实现。 |
| `<chrono>`、`<atomic>`、`<time.h>` | 练习赛出现过这些主机诊断依赖的拦截。计时和主机同步辅助代码留在本机测试程序。简单设备端原子累加可核对当题规则和数据类型，再用 `atomicAdd`。 |
| `namespace "std" has no member "memcpy"` | 显式加当题允许的 `<cstring>` 供 `std::memcpy` 使用。练习赛曾在合并诊断代码时漏掉这一项，单独补回后 Run 通过。 |
| `No such file or directory`，或 `__half` 等类型未声明 | 核对拼写、大小写和后缀。FP16 用 `<cuda_fp16.h>`，BF16 用 `<cuda_bf16.h>`，FP8 用 `<cuda_fp8.h>`。例如把 `cuda_bfloat16.h` 改成 `cuda_bf16.h`。按白名单写公开的 `.h` 入口。 |

看到 `allowed bundled or standard header` 时，检查提交文件中直接写出的全部 `#include`。练习赛曾拦截关闭的条件分支里的 `<time.h>`，赛场版本应去掉这类未用依赖。若首条是 `undefined reference` 或 `undefined symbol`，优先核对链接和 API 权限。头文件、库调用和赛场链接方式分别核对，尤其是 `<cublas_v2.h>`、cuBLASLt 与编译命令里的 `-lcublas`。 [NVIDIA cuBLAS 文档](https://docs.nvidia.com/cuda/cublas/index.html)

提交前可用 `rg -n "^\s*#\s*include\b" solution.cu` 列出直接引用。先修第一条错误，再用同一份完整源码 Run。 [NVIDIA FP16 文档](https://docs.nvidia.com/cuda/cuda-math-api/cuda_math_api/group__CUDA__MATH__INTRINSIC__HALF.html) · [NVIDIA BF16 文档](https://docs.nvidia.com/cuda/cuda-math-api/cuda_math_api/group__CUDA__MATH__INTRINSIC__BFLOAT16.html) · [NVIDIA FP8 文档](https://docs.nvidia.com/cuda/cuda-math-api/cuda_math_api/group__CUDA__MATH__FP8__MISC.html)

## Run 通过后怎样 Submit？

1. 先核对接口、输入范围、允许的库、输出精度和实际计时边界。用参考实现验算完整输出，并覆盖不同形状以及精度边界。
2. 冻结候选，记录源码 SHA-256。有多个依赖时一并记录版本。先用赛场 **Run** 检查编译、样例正确性和耗时。Run 只显示样例时，补上可做的全档验算和同条件对照。
3. 使用同一份冻结源码 **Submit**。核对编辑器全文、题号和场次。正式得分以 Submit 的有效回执为准。源码有改动就重新 Run。

## 编译错误会用掉提交次数吗？

**平台已经受理的 Submit 按一次正式提交记账，即使结果是 Compile Error。** 队长开场抄录平台显示的全题额度与剩余次数。页面超时先查原 attempt 和平台计数，等原单确定后再继续。团队共用评测位时，由总控安排 Run 和 Submit，合并队友的有效回执。

## 第一份成绩和后续高分怎么安排？

赛场按 10:00–18:00（UTC+8）开赛时，**12:00 前五题各提交一份经过 Run 的强基线，力争五题都有有效分**。后续提交目标按队内作战板执行。Run 只显示耗时时，用可比的逐档标准时间或正式回执校准，并在台账标为估分。 [队友 Playbook](../PLAYBOOK.md)
