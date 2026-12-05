# `spraybot:storage_drawer_cabinet` 接口经验

## 2026-12-05：旧入口封闭抽屉误标

统一审查样本 `/sfs/hqb/review-roots/review-66-seeds10-f636f3cd` 的 seed 0 中，关死的抽屉 934 个三角面全部为 `spray_target=True`；关闭柜门后的柜内面也按整件目标处理。旧入口将抽屉统一标成 `drawer`，未区分可喷外正面和封闭内部。该问题见 `reviews/interfaces/spraybot__storage_drawer_cabinet.json`。

用户确认当前任务只排除封闭空间内部；柜体外背面与其余外露面暂不改。缺陷记录提交 `6b5bc40a`。

根因是旧组合入口把抽屉的内盒和外正面合成一个标签，并在最终连接后整件改写目标。修复提交 `92547ac6`，开放格边界修正 `919ba5a1` 保留抽屉盒、抽屉面和门的来源，连接前逐面排除关死的内部，并让最终连接保留目标字段。同机 seed 0 导出参数化状态为 `ready`；20 seed 门禁证据在 `/sfs/hqb/parametric-evidence/closed-cavity-20seed-919ba5a1`，10 seed 新审查样本在 `/sfs/hqb/review-roots/review-closed-cavity-seeds10-919ba5a1`；人工结论待本轮审查。
