# workpiece:volute_housing

## 2026-12-08 内腔初查

2026-12-08 乙组 D 批导出预审：fb09a4da 的 seed 0–9 均未导出 internal_cavity 面。请用轴向裁剪核对蜗壳流道内壁和开口边界，判断应排除的面。样本位于 /sfs/hqb/review-roots/yi-d-seeds10-fb09a4da。

## 2026-12-08 内腔排除

用户要求排除孔壁与中空内壁。复现证据为 fb09a4da 的 D 批 Web 样本，seed 0–9。

修复 `f56e60e4` 使用切削来源标记内壁为原因码 3，保留外壳与外露开口边。已通过本机 20-seed 几何、捕获不变性和内腔面字段检查。报告及 10 个复审样本的哈希见 `D:/2027/SprayBot/infinigen/outputs_scratch/yi-d-cavity-local/volute_housing/review-evidence.json`。人工复审待完成。

## 开放内壁与封闭空腔复核

乙组确认开放拱洞、孔道和凹槽仍属喷涂目标，只排除工件真正封闭的空腔内壁。上一版 f56e60e4 按切削来源排除了开放内壁，需复审。

已恢复开放内壁喷涂（`6b8ff079`），封闭空腔依据不连通的闭合内向边界标记。封闭箱体与贯通孔夹具已对照验证。20 seed 基础门禁和捕获不变性通过，10 个复审样本与报告哈希见 `D:/2027/SprayBot/infinigen/outputs_scratch/yi-d-sealed-local/volute_housing/review-evidence.json`。人工复审待完成。

2026-12-08 乙组用户确认本轮八类样本通过。证据源码 27a103df，审查样本 seed 0–9。
