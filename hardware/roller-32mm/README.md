# 32 mm 卡扣式无动力滚轮 / Snap-on passive roller

这个扩展装在开源版 90S 不倒翁的 60 × 60 × 2.5 mm 底盖下面。托架用四个卡扣固定，滚轮和两端的轴颈一体打印。轮径 32 mm，轮面宽 48 mm，轴颈直径 6 mm，整根从端到端宽 60 mm。

![32 mm 滚轮在原版底盖上的装配图](install-preview.png)

## 文件 / Files

| 文件 / File | 用途 / Use |
| --- | --- |
| [01-snap-roller-bracket.stl](01-snap-roller-bracket.stl) | 托架 / Snap-on bracket |
| [02-32mm-roller-with-axle.stl](02-32mm-roller-with-axle.stl) | 一体轮轴 / One-piece roller and axle |
| [32mm-snap-roller-parts.step](32mm-snap-roller-parts.step) | 两个新增零件 / Two new CAD parts |
| [SelfRising-with-32mm-roller.step](SelfRising-with-32mm-roller.step) | 整机装配 / Complete assembly |
| [SelfRising-32mm-roller-MuJoCo.zip](SelfRising-32mm-roller-MuJoCo.zip) | MJCF 和网格 / MJCF and meshes |
| [cad-fit.json](cad-fit.json) · [SHA256SUMS](SHA256SUMS) | CAD 配合数据和文件校验 / CAD checks and file hashes |

## 打印和装配

1. 两个 STL 各打印一件，单位为毫米，比例 100%。托架建议用 PETG，从 0.2 mm 层高、四到五道外壁起试。
2. 托架按 STL 方向侧放。滚轮的轴线平行于热床，根据切片预览给悬空的轴颈和轮面下方加支撑。轮身可从 15–25% 填充起试。拆支撑后清理轴颈和卡槽的毛边。
3. 从底盖下面向上推托架，确认四个扣头都进入两层之间的空隙。再把滚轮两端对准托架底部的斜口，一起往上压，直至两端入座。
4. 用手转动并轻拉滚轮，确认轮面和底盖之间有间隙，两端轴颈都卡牢。

CAD 装配中，轮顶与底盖间隙为 1.25 mm，轮轴总轴向余量为 0.6 mm。打印公差、实际卡紧程度和耐久性需要首件试装。

## 仿真 / Simulation

按 GitHub 装配结构测试闭环平衡，可以打开 [滚轮转 90°、A0 下舵机平衡的 Sim2Real 工程](control/rotated-a0/)。如需单独使用初版模型，解压 MuJoCo ZIP 后打开 `robot.xml`，使用 `upright` 初始姿态。

## Print and fit

This extension clips onto the 60 × 60 × 2.5 mm bottom cover of the open-source 90S chassis. Print one bracket and one roller in millimetres at 100% scale. PETG is recommended for the bracket. Keep the axle parallel to the print bed and support its two projecting ends and the underside of the tread as needed. Push the bracket onto the bottom cover, then press both journals up into the bracket slots. Check that the wheel spins freely and both ends stay seated. Physical fit and durability still need to be checked on a printed prototype.

Use the [90° roller, A0 balance experiment](control/rotated-a0/) to test closed-loop balance with the GitHub assembly geometry. For the original simulation model, extract the MuJoCo ZIP, open `robot.xml`, and select the `upright` keyframe.

## CAD source and licence

Run [snap_roller.py](snap_roller.py) with Python and CadQuery from a checkout of this repository to regenerate the two parts and the assembly. Use `--out` to set the output folder. The printable designs and CAD source are licensed under [GPL-3.0-only](../step/COPYING). Servo reference geometry retains its [upstream attribution](../../THIRD-PARTY-NOTICES.md).
