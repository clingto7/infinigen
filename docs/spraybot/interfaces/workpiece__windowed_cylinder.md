# `workpiece:windowed_cylinder` 接口经验

## 2026-12-05：修复周期

症状：开窗圆筒内腔仍为目标，根因是开窗壳体未区分外壁与流道；修复见 `cd12f7c1`，门禁校准见 `6adc79f6`，缺陷记录见 `27f8b2a2`. 本机字段检查完成；远端 20-seed machine gate 已通过；Web 人工复审待完成。

## 2026-12-05：内腔目标面修复

- 症状：开窗圆柱的轴向内孔壁在旧版 seed 0–9 中仍被标为喷涂目标；代表面与正式缺陷记录见 `reviews/interfaces/workpiece__windowed_cylinder.json`（`27f8b2a2`）。
- 根因与修复：布尔减料产生的孔壁没有保留非目标来源，导出时被统一设为目标。减料刀具携带 `internal_cavity` 逐面原因，并在后续布尔运算中保留；保留外壁、开口边和法兰等目标面；见 `cd12f7c1`。
- 验证：本机 seed 0、1 生成后有内腔非目标和外壳目标；seed 0 Web 导出通过壳体字段检查。20 seed 远端门禁接入见 `6adc79f6`，结果已通过。门禁只检查代表性内外面，仍须逐 seed 人工审查全部腔壁。

本轮 20 seed 机器证据：`/sfs/hqb/parametric-evidence/review23-fix-20seed-4bc57193/workpiece:windowed_cylinder/machine-check.json`。
