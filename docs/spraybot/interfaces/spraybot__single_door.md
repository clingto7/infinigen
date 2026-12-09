# 单扇门（spraybot:single_door）

## 2026-12-07：玻璃排除原因码

乙组候选样本使用源码 `fb09a4da`。seed 0 的玻璃分支导出 16 个玻璃三角面，
全部为 `spray_target=false`，原因码均为 `2=component_policy`。
兼容契约规定玻璃使用 `1=non_spray_material`。同一 seed 的把手和门框仍为目标。
seed 5 为实心门板分支，门板和把手均为目标。

原始证据位于 `/sfs/hqb/parametric-evidence/yi-c1-20seed-fb09a4da/spraybot:single_door`。
本记录来自导出字段核对，接口人工结论待定。

## 2026-12-07 人工复核

2026-12-07 乙组用户确认本轮六类样本没有问题。审查对象为源码 fb09a4da 的候选样本，seed 0–9，审查目录 /sfs/hqb/review-roots/yi-c1-seeds10-fb09a4da-scoped。同时保留导出字段核对发现的玻璃原因码偏差，继续等待字段修复。
正式状态见 [审查记录](../../../reviews/interfaces/spraybot__single_door.json)。

## 2026-12-08 玻璃原因码修复

生成器按本地部件表识别玻璃，使用非喷涂材质原因码 1（`602ae912`）。导出专项门禁见 `de3e8f32`。本机 20 seed 门禁通过，10 个复审样本及哈希见 `D:/2027/SprayBot/infinigen/outputs_scratch/yi-door-glass-local/single_door/review-evidence.json`。人工复审待完成。

2026-12-08 乙组用户确认修复后玻璃面原因码为 1，复审通过。审查样本为 602ae912 的 seed 0–9。
