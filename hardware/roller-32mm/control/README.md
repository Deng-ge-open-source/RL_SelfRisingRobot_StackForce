# 32 mm 滚轮不倒翁 · LQR

本页是 A1 上舵机版本，验证模型使用了简化的上摆杆。按仓库 STEP 重建后，这组 ONNX 会在直立启动时碰地。采用真实装配几何的实验见 [滚轮转 90°、A0 下舵机平衡](rotated-a0/)。

- [Sim2Real 工程 roller32-lqr.sim](roller32-lqr.sim) 内含 32 mm 一体轮模型、ONNX 和观测／动作映射。
- [ONNX 策略 roller32-lqr.onnx](roller32-lqr.onnx) 可导入已配置好对应映射的工程。
- [控制器参数](controller.json)、[ONNX 导出脚本](export_lqr.py)和[验证结果](validation.json)。

打开 [StackForce Sim2Real](https://sim2real.stackforce.cc/)，在「导入 → 选择 .sim」载入工程，再到「MuJoCo 在线仿真」运行。工程默认以直立姿态初始化。上传实物前，先在「实物部署」核对板型、IMU 方向、两路舵机映射和中位。

## 控制器和映射

控制器以 50 Hz 运行，沿用一拍延迟补偿的 LQR 增益。ONNX 用俯仰角和机身 Y 轴角速度修正线性状态观测器，由它估算上舵机角度和速度。上舵机配平参考约 −3.53°。A0 保持中位，A1 输出延迟一拍的目标角，最大绝对目标角 55°、每拍目标变化最多 24°。

| ONNX 张量 | 顺序 |
| --- | --- |
| `obs`，float32 `[1,7]` | 俯仰角（rad）、Y 轴角速度（rad/s）、上一拍的待发目标、上一拍预测的俯仰角／上舵机角度／俯仰角速度／上舵机速度 |
| `actions`，float32 `[1,7]` | A0 下舵机目标、A1 上舵机目标、本拍算出的待发目标、本拍算出的四个预测状态 |

输入的第 3–7 项接上一次输出的第 3–7 项，启动时为零。这五路只在控制器内部回传。真实板端观测使用校准后的 IMU。

## 验证

用 Sim2Real 的通用运行代码、MuJoCo WASM 和 ONNX Runtime Web 跑完整闭环。前后分别在摆杆施加 **0.030 N、60 ms** 的短推，连续站稳 **5.56 秒**和 **5.44 秒**，全程只有滚轮接地。ESP32 通用图也已通过软件编译检查。实物上的舵机响应、配平和抗推仍待试验。

在仓库检出目录中安装 Python 依赖 `numpy`、`onnx` 后，运行 `python hardware/roller-32mm/control/export_lqr.py` 可复现 ONNX 和工程包。
