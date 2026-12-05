# `workpiece:sideboard` 接口经验

## 2026-12-05：封闭柜内目标面误标

统一审查样本 `/sfs/hqb/review-roots/review-66-seeds10-f636f3cd` 的 seed 0 显示，门柜内壁与关死抽屉的内部仍是 `spray_target=True`。其中背板 216 个三角面、搁板 756 个三角面全部为目标；`drawer_front` 还覆盖深入柜体的抽屉结构。生成端按语义部件整体决定目标，且闭合抽屉的内部与正面被合并成同一部件标签。

用户确认当前任务只排除封闭空间内部；柜体外背面与其余外露面暂不改。正式缺陷与复现 seed 见 `reviews/interfaces/workpiece__sideboard.json`。修复后需更新本节，重跑目标面与参数化门禁，并重新进行接口人工审查。
