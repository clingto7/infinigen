# `workpiece:sideboard` 接口经验

## 2026-12-05：封闭柜内目标面误标

统一审查样本 `/sfs/hqb/review-roots/review-66-seeds10-f636f3cd` 的 seed 0 显示，门柜内壁与关死抽屉的内部仍是 `spray_target=True`。其中背板 216 个三角面、搁板 756 个三角面全部为目标；`drawer_front` 还覆盖深入柜体的抽屉结构。生成端按语义部件整体决定目标，且闭合抽屉的内部与正面被合并成同一部件标签。

用户确认当前任务只排除封闭空间内部；柜体外背面与其余外露面暂不改。正式缺陷与复现 seed 见 `reviews/interfaces/workpiece__sideboard.json`，缺陷记录提交 `6b5bc40a`。

根因是共用柜体按整件设定目标，又把抽屉盒归入 `drawer_front`；外层组合还会重算目标字段。修复提交 `92547ac6`，开放格边界修正 `919ba5a1` 在构造时分开抽屉盒与正面，按背板、闭合前面和尺寸标出内壁，并在外层组合时保留排除原因。新导出检查的 seed 0 有 3116 个 `internal_cavity` 三角面，外背面仍为目标；旧源码的同机 seed 0 会触发门背、抽屉背和内背板检查。20 seed 门禁证据在 `/sfs/hqb/parametric-evidence/closed-cavity-20seed-919ba5a1`，10 seed 审查样本在 `/sfs/hqb/review-roots/review-closed-cavity-seeds10-919ba5a1`；人工结论待本轮审查。
