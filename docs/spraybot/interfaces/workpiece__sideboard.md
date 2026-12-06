# `workpiece:sideboard` 接口经验

## 2026-12-05：封闭柜内目标面误标

统一审查样本 `/sfs/hqb/review-roots/review-66-seeds10-f636f3cd` 的 seed 0 显示，门柜内壁与关死抽屉的内部仍是 `spray_target=True`。其中背板 216 个三角面、搁板 756 个三角面全部为目标；`drawer_front` 还覆盖深入柜体的抽屉结构。生成端按语义部件整体决定目标，且闭合抽屉的内部与正面被合并成同一部件标签。

用户确认当前任务只排除封闭空间内部；柜体外背面与其余外露面暂不改。正式缺陷与复现 seed 见 `reviews/interfaces/workpiece__sideboard.json`，缺陷记录提交 `6b5bc40a`。

根因是共用柜体按整件设定目标，又把抽屉盒归入 `drawer_front`；外层组合还会重算目标字段。修复提交 `92547ac6`，开放格边界修正 `919ba5a1` 在构造时分开抽屉盒与正面，按背板、闭合前面和尺寸标出内壁，并在外层组合时保留排除原因。新导出检查的 seed 0 有 3116 个 `internal_cavity` 三角面，外背面仍为目标；旧源码的同机 seed 0 会触发门背、抽屉背和内背板检查。20 seed 门禁证据在 `/sfs/hqb/parametric-evidence/closed-cavity-20seed-919ba5a1`，10 seed 审查样本在 `/sfs/hqb/review-roots/review-closed-cavity-seeds10-919ba5a1`；人工结论待本轮审查。

## 2026-12-05：背板与封闭内腔复验

- 症状与范围：两个储物段必须有背板；门和抽屉关闭后的内面是非目标。缺陷先记录于 `27f8b2a2` 对应的接口审查 JSON。
- 根因与修复：公共储物参数允许 `back_width=0`，相关类别未固定此参数，造成部分 seed 背板缺失，封闭格排除条件也失效。在需要背板的类别入口显式固定厚度，保留开放类别的公共随机默认值。实现见 `975c175e`、`4bc57193`。
- 验证：本机 seed 0、1、2、7 的背板与逐面字段已复核；新增导出 OBJ 的背板/封闭内面门禁见 `6adc79f6`、`4bc57193`。远端 20 seed 机器门禁已通过；本轮 Web 人工复审待完成；机器人可达性未由此证明。

本轮 20 seed 机器证据：`/sfs/hqb/parametric-evidence/review23-fix-20seed-4bc57193/workpiece:sideboard/machine-check.json`。

## 2026-12-06：统一把手喷涂目标

- 症状：旧版公共喷涂策略将 `handle` 视为不随柜体喷涂的五金件，而部分其他入口的把手仍是目标，导致接口间不一致；人工反馈见本接口正式审查记录（`af326f94`）。
- 修复：从共享 `NON_TARGET_PARTS` 移除 `handle`，把手面现在标为 `spray_target=true`、`spray_target_reason=0`；门禁逐面检查把手和拉手，见 `5c6e835c`。
- 验证：新 66 类 Web 批次的本接口 10 个 seed 全部为 `ready`，把手目标字段逐面核对通过；服务器 20-seed 几何、参数捕获一致性、把手及封闭柜体策略门禁均通过。证据：`/sfs/hqb/parametric-evidence/handle-back-20seed-5c6e835c/workpiece:sideboard/machine-check.json`。本轮人工审查已由用户确认通过（`88061412`）。
