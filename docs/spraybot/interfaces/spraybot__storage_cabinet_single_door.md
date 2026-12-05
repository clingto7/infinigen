# `spraybot:storage_cabinet_single_door` 接口经验

## 2026-12-05：封闭空间目标面修复

症状：旧单门柜入口沿用整体目标面，门背与封闭内壁未排除。用户确认本轮只调整封闭空间内部；柜体外背面和其余外露面维持原策略。已知样例及审查结论见 `reviews/interfaces/spraybot__storage_cabinet_single_door.json`。

根因：原实现按整件或粗粒度部件赋值，未结合固定闭合姿态与构造尺寸判定内面。修复：旧入口调用共用封闭柜体策略，外背面保留。实现提交 `92547ac6`；缺陷记录提交 `118c0aa4`（首批代表记录 `6b5bc40a`）。

验证：模型源码 `919ba5a1` 导出的 20 seed 证据在 `/sfs/hqb/parametric-evidence/closed-cavity-20seed-919ba5a1`；逐面封闭策略检查器在 `513fa033` 修正角柜方向判定。10 seed 审查样本在 `/sfs/hqb/review-roots/review-closed-cavity-seeds10-919ba5a1`。机器检查仅覆盖导出字段、几何和捕获不变性；人工结论待本轮审查。

该旧入口的 10 seed 审查样本在参数化就绪表中标为 `candidate`；机器几何、捕获不变性与逐面封闭策略门禁单独核验，人工审查中需注意这一状态。
