# `workpiece:nightstand` 接口经验

## 2026-12-05：封闭空间目标面修复

症状：上部抽屉内部整体为目标。用户确认本轮只调整封闭空间内部；柜体外背面和其余外露面维持原策略。已知样例及审查结论见 `reviews/interfaces/workpiece__nightstand.json`。

根因：原实现按整件或粗粒度部件赋值，未结合固定闭合姿态与构造尺寸判定内面。修复：通过共用柜体生成器区分抽屉盒、面及封闭内壁。实现提交 `92547ac6`；缺陷记录提交 `118c0aa4`（首批代表记录 `6b5bc40a`）。

验证：模型源码 `919ba5a1` 导出的 20 seed 证据在 `/sfs/hqb/parametric-evidence/closed-cavity-20seed-919ba5a1`；逐面封闭策略检查器在 `513fa033` 修正角柜方向判定。10 seed 审查样本在 `/sfs/hqb/review-roots/review-closed-cavity-seeds10-919ba5a1`。机器检查仅覆盖导出字段、几何和捕获不变性；人工结论待本轮审查。

## 2026-12-05：背板与封闭内腔复验

- 症状与范围：上方抽屉后方必须有背板；下方背板仍可选。抽屉盒及关闭空间内壁是非目标。缺陷先记录于 `27f8b2a2` 对应的接口审查 JSON。
- 根因与修复：公共储物参数允许 `back_width=0`，相关类别未固定此参数，造成部分 seed 背板缺失，封闭格排除条件也失效。在需要背板的类别入口显式固定厚度，保留开放类别的公共随机默认值。实现见 `975c175e`、`4bc57193`。
- 验证：本机 seed 0、1、2、7 的背板与逐面字段已复核；新增导出 OBJ 的背板/封闭内面门禁见 `6adc79f6`、`4bc57193`。远端 20 seed 机器门禁已通过；本轮 Web 人工复审待完成；机器人可达性未由此证明。

同轮机器门禁校准：seed 17 的上段背板实际存在，最高面中心占整体高度 0.8998，因原阈值 0.90 出现误报。旧版只有下段背板的 seed 2、9 分别止于约 0.516、0.564。将床头柜判据调至 0.85，仍可拒绝已知缺上背板的例子；重跑 20 seed 已通过。

本轮 20 seed 机器证据：`/sfs/hqb/parametric-evidence/nightstand-gate-20seed-6a01b785/workpiece:nightstand/machine-check.json`。

## 2026-12-06：统一把手喷涂目标

- 症状：旧版公共喷涂策略将 `handle` 视为不随柜体喷涂的五金件，而部分其他入口的把手仍是目标，导致接口间不一致；人工反馈见本接口正式审查记录（`af326f94`）。
- 修复：从共享 `NON_TARGET_PARTS` 移除 `handle`，把手面现在标为 `spray_target=true`、`spray_target_reason=0`；门禁逐面检查把手和拉手，见 `5c6e835c`。
- 验证：新 66 类 Web 批次的本接口 10 个 seed 全部为 `ready`，把手目标字段逐面核对通过；服务器 20-seed 几何、参数捕获一致性、把手及封闭柜体策略门禁均通过。证据：`/sfs/hqb/parametric-evidence/handle-back-20seed-5c6e835c/workpiece:nightstand/machine-check.json`。本轮人工审查已由用户确认通过（`88061412`）。
