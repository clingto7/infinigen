# spraybot:storage_coffee_table

## 2026-12-07 接地底面

用户确认本轮固定摆放工件的接地面无需喷涂。yi-c2 源码 fb09a4da 的 seed 0 中，茶几支脚接地面有 8 个朝下的接地三角面仍为喷涂目标。
可复现导出：`/sfs/hqb/parametric-evidence/yi-c2-20seed-fb09a4da/spraybot:storage_coffee_table`。判定基于装配后的接地面，开放格内面与架高的储物底面仍在本轮任务内。

缺陷提交 `a7e67f67`，实现提交 `589143b3`，导出门禁补充提交 `4c4cd79c`。修复按装配接地平面、支承部件和逐面朝向排除真正接地的面，原因码为 `2=component_policy`。
seed 0 对照确认 OBJ 和部件标签一致，旧版导出会触发新增门禁。修复后本机 20 seed 几何、捕获不变性、把手和面字段门禁均通过，共核验 284 个接地三角面。
机器报告和 10 个候选 Web 样本的哈希见本机 `D:/2027/SprayBot/infinigen/outputs_scratch/yi-ground-contact-local/storage_coffee_table/review-evidence.json`。人工复审待完成。

## 2026-12-07 开放格内壁

用户确认本轮开放储物格内壁和内侧层板无需喷涂。上一批修复后的 seed 0 没有任何 internal_cavity 面，开放格内面仍为目标。
复现样本：`D:/2027/SprayBot/infinigen/outputs_scratch/yi-ground-contact-local/storage_coffee_table/seed_0000000000.json`。

2026-12-08 完成复验。缺陷提交 `555f67aa`，修复提交 `7ed2a1be`。
在各组件组装前按板件角色和朝向排除格内面，保留格口、外侧、外背面和原有接地标记。
seed 0 的修复前后 OBJ 与部件标签一致。20 seed 几何、捕获不变性、把手和内壁门禁均通过，
核验排除了 9216 个内腔三角面。
审查证据和 10 个候选样本的哈希见 `D:/2027/SprayBot/infinigen/outputs_scratch/yi-open-cell-local/storage_coffee_table/review-evidence.json`。人工复审待完成。

2026-12-08 乙组用户确认开放格内壁排除修复后的四类工件没有问题。本轮 Web 样本为源码 7ed2a1be 的 seed 0–9，证据提交 ea008e6d。
