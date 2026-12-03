# 32 mm 滚轮转 90° · A0 下舵机平衡

现有托架转 90° 后扣在底盖另一对边，滚轮轴和下舵机轴平行。A0 摆动整个上部机构，A1 保持中位。模型使用仓库装配 STEP 的镂空杆和连杆，打印件按实心 PETG 密度的 80% 作估算。此版用于仿真验证，真机尚待验证。

![滚轮转向与参与平衡的关节](rotation-preview.png)

## 下载和使用

| 文件 | 用途 |
| --- | --- |
| [Sim2Real 工程](roller32-a0-lqr.sim) | 模型、闭环控制器和映射，打开即可从配平姿态运行 |
| [LQR ONNX](roller32-a0-lqr.onnx) | 控制器，可用于已有对应模型和映射的工程 |
| [MuJoCo 模型](roller32-a0-mujoco.zip) | 仅模型和网格，`upright` 是配平起始姿态 |
| [控制器参数](controller.json) · [导出脚本](export_roll_lqr.py) | 可复现 ONNX 与 Sim2Real 工程 |

在 [StackForce Sim2Real](https://sim2real.stackforce.cc/) 里依次选「导入 → 选择 .sim」，再进入「MuJoCo 在线仿真」。工程的 A0 配平关节角约为 −8.64°。这个角度根据模型质量和重心估算，实物需要重新配平。

ONNX 以 50 Hz 运行。输入 `obs[1,7]` 的前两项是机身 Roll（rad）和 X 轴角速度（rad/s）。输出 `actions[1,7]` 的前两项是 A0 相对配平角的目标偏移和 A1 中位指令。输入的第 3–7 项接上一次输出的第 3–7 项，启动时置零。

## 仿真验证

- 滚轮和托架转 90° 后，与原装配的实体交叠为 0。[CAD 检查](tests/cad-fit.json)
- 用 Sim2Real 通用运行代码和 MuJoCo WASM 测试，沿滚动方向分别短推 **0.016 N、60 ms**，两次分别连续站稳 **5.88 秒**和 **5.85 秒**，全程只有滚轮接地。[网页运行代码复测](wasm-validation.json)
- 原生 MuJoCo 测试中，从中位直接启动会碰地。预先配平后，两边的 **0.016 N** 短推均通过，**0.018 N** 时一个方向触地。[原生推扰扫测](tests/native-push-sweep.json) · [配平和启动复测](tests/trim-and-startup.json)
- 当前参数下，**20–28 ms** 固定指令延迟的逐毫秒复测全部通过 **0.010 N** 双向短推。**19 ms** 时未推即倒，**29 ms** 时未达到连续站稳 5 秒。[延迟复测](tests/delay-margin.json)
- 加入标准差为 **0.15°** 和 **0.8°/s** 的模拟 IMU 噪声后，9 次复测均只有滚轮接地，均未达到连续站稳 5 秒。[噪声复测](tests/imu-noise.json) · [打印质量变化复测](tests/print-mass.json)

在仓库检出目录安装 Python 依赖 `numpy`、`onnx` 后，运行 `python hardware/roller-32mm/control/rotated-a0/export_roll_lqr.py` 可重新生成策略和工程。
