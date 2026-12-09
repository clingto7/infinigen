# 翻斗鞋柜（tilt_out_shoe_cabinet）

## 2026-12-07 内腔喷涂目标

乙组用户确认柜腔和翻斗内腔无需喷涂。源码 `fb09a4da` 的 Web 批次
`/sfs/hqb/review-roots/yi-b-seeds10-fb09a4da` 中，seed 0 的两斗样本
180 面、seed 2 的三斗样本 240 面均为喷涂目标，seed 0–9 均无内腔排除标记。
正式缺陷见 `reviews/interfaces/workpiece__tilt_out_shoe_cabinet.json`。

缺陷提交 `52ede7b4`。根因是合并时按部件整体分配目标面，无法区分柜腔、
翻斗内壁和外侧。修复提交 `71f510d5` 在构造每块板时按局部方向排除柜腔
和翻斗的内向面，并排除斜隔板全部面。外侧门板、柜体外面和板件外露边仍为目标。

在 Windows 上使用 Blender 4.2.0 重新生成。本机对照确认 seed 0 和 2 的旧导出
都触发新门禁，修复前后的 OBJ 和部件标签一致，修复后分别排除 50 和 70 个内腔面。
20 seed 几何、捕获不变性、把手策略和翻斗鞋柜内腔门禁均通过。
证据目录为本机 `D:/2027/SprayBot/infinigen/outputs_scratch/yi-shoe-cavity-local`；
`review-evidence.json` 记录机器报告和 10 个 Web 样本的哈希。2026-12-07 乙组用户确认修复通过。
