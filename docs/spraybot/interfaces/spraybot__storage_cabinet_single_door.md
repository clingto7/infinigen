# `spraybot:storage_cabinet_single_door` 接口经验

## 2026-12-05：封闭空间目标面修复

症状：旧单门柜入口沿用整体目标面，门背与封闭内壁未排除。用户确认本轮只调整封闭空间内部；柜体外背面和其余外露面维持原策略。已知样例及审查结论见 `reviews/interfaces/spraybot__storage_cabinet_single_door.json`。

根因：原实现按整件或粗粒度部件赋值，未结合固定闭合姿态与构造尺寸判定内面。修复：旧入口调用共用封闭柜体策略，外背面保留。实现提交 `92547ac6`；缺陷记录提交 `118c0aa4`（首批代表记录 `6b5bc40a`）。

验证：模型源码 `919ba5a1` 导出的 20 seed 证据在 `/sfs/hqb/parametric-evidence/closed-cavity-20seed-919ba5a1`；逐面封闭策略检查器在 `513fa033` 修正角柜方向判定。10 seed 审查样本在 `/sfs/hqb/review-roots/review-closed-cavity-seeds10-919ba5a1`。机器检查仅覆盖导出字段、几何和捕获不变性；人工结论待本轮审查。

该旧入口的 10 seed 审查样本在参数化就绪表中标为 `candidate`；机器几何、捕获不变性与逐面封闭策略门禁单独核验，人工审查中需注意这一状态。

## 2026-12-07 人工复核

2026-12-07 乙组用户确认本轮六类样本没有问题。审查对象为源码 fb09a4da 的候选样本，seed 0–9，审查目录 /sfs/hqb/review-roots/yi-c1-seeds10-fb09a4da-scoped。
正式状态见 [审查记录](../../../reviews/interfaces/spraybot__storage_cabinet_single_door.json)。

## 2026-12-07 接地底面

用户确认本轮固定摆放工件的接地面无需喷涂。yi-c1 源码 fb09a4da 的 seed 0 中，单门落地柜底板和同一接地平面的门框有 12 个朝下的接地三角面仍为喷涂目标。
可复现导出：`/sfs/hqb/parametric-evidence/yi-c1-20seed-fb09a4da/spraybot:storage_cabinet_single_door`。判定基于装配后的接地面，开放格内面与架高的储物底面仍在本轮任务内。

缺陷提交 `a7e67f67`，实现提交 `589143b3`，导出门禁补充提交 `4c4cd79c`。修复按装配接地平面、支承部件和逐面朝向排除真正接地的面，原因码为 `2=component_policy`。
seed 0 对照确认 OBJ 和部件标签一致，旧版导出会触发新增门禁。修复后本机 20 seed 几何、捕获不变性、把手和面字段门禁均通过，共核验 495 个接地三角面。
机器报告和 10 个候选 Web 样本的哈希见本机 `D:/2027/SprayBot/infinigen/outputs_scratch/yi-ground-contact-local/storage_cabinet_single_door/review-evidence.json`。人工复审待完成。

## 2026-12-08 人工复审

2026-12-08 乙组用户确认本轮八类复审样本均无问题。审查范围 seed 0–9，机器证据源码 589143b3。
