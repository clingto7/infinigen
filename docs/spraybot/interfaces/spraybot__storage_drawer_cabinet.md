# `spraybot:storage_drawer_cabinet` 接口经验

## 2026-12-05：旧入口封闭抽屉误标

统一审查样本 `/sfs/hqb/review-roots/review-66-seeds10-f636f3cd` 的 seed 0 中，关死的抽屉 934 个三角面全部为 `spray_target=True`；关闭柜门后的柜内面也按整件目标处理。旧入口将抽屉统一标成 `drawer`，未区分可喷外正面和封闭内部。该问题见 `reviews/interfaces/spraybot__storage_drawer_cabinet.json`。

用户确认当前任务只排除封闭空间内部；柜体外背面与其余外露面暂不改。修复后需更新本节，重跑目标面与参数化门禁，并重新进行接口人工审查。
