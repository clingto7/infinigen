# `workpiece:corner_cabinet` 接口经验

## 2026-12-05：封闭空间目标面修复

症状：双向门柜由两个 fronted_bay 拼接；闭合门后和有背板的格内壁沿用整件目标。用户确认本轮只调整封闭空间内部；柜体外背面和其余外露面维持原策略。已知样例及审查结论见 `reviews/interfaces/workpiece__corner_cabinet.json`。

根因：原实现按整件或粗粒度部件赋值，未结合固定闭合姿态与构造尺寸判定内面。修复：共用 storage_composite_rand 的逐面封闭策略覆盖两个柜格，拼接后保留排除原因。实现提交 `92547ac6`；缺陷记录提交 `118c0aa4`（首批代表记录 `6b5bc40a`）。

验证：模型源码 `919ba5a1` 导出的 20 seed 证据在 `/sfs/hqb/parametric-evidence/closed-cavity-20seed-919ba5a1`；逐面封闭策略检查器在 `513fa033` 修正角柜方向判定。10 seed 审查样本在 `/sfs/hqb/review-roots/review-closed-cavity-seeds10-919ba5a1`。机器检查仅覆盖导出字段、几何和捕获不变性；人工结论待本轮审查。

检查器最初误把角柜 +X/+Y 两向门和外背面当作常规柜体；修订 `e97b2f3f`、`513fa033` 后，20 个已导出 seed 的逐面封闭策略检查通过。
