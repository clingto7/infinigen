# `workpiece:circle_rect_duct` 接口经验

## 2026-12-05：修复周期

症状：圆矩形管内腔/孔壁仍为目标，根因是外表面与内部流道未分离；共享 hollow-shell 构造修复见 `cd12f7c1`，门禁校准见 `6adc79f6`，缺陷记录见 `27f8b2a2`。 本机字段检查完成；远端 20-seed machine gate 已通过；Web 人工复审待完成。

## 2026-12-05：内腔目标面修复

- 症状：圆矩形过渡管的实体化内侧在旧版 seed 0–9 中仍被标为喷涂目标；代表面与正式缺陷记录见 `reviews/interfaces/workpiece__circle_rect_duct.json`（`27f8b2a2`）。
- 根因与修复：实体化后的内外壳面共用 `shell` 部件，原策略全部设为目标。按生成时已知的中心线和最终面径向法向排除内侧，保留外壳及法兰端面；见 `cd12f7c1`。
- 验证：本机 seed 0、1 生成后有内腔非目标和外壳目标；seed 0 Web 导出通过壳体字段检查。20 seed 远端门禁接入见 `6adc79f6`，结果已通过。门禁只检查代表性内外面，仍须逐 seed 人工审查全部腔壁。

本轮 20 seed 机器证据：`/sfs/hqb/parametric-evidence/review23-fix-20seed-4bc57193/workpiece:circle_rect_duct/machine-check.json`。
