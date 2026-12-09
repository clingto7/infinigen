# workpiece:inclined_bore

## 2026-12-08 内腔初查

2026-12-08 乙组 D 批导出预审：fb09a4da 的 seed 0–9 均未导出 internal_cavity 面。请用轴向裁剪核对斜孔内壁和开口边界，判断应排除的面。样本位于 /sfs/hqb/review-roots/yi-d-seeds10-fb09a4da。

## 2026-12-08 内腔排除

用户要求排除孔壁与中空内壁。复现证据为 fb09a4da 的 D 批 Web 样本，seed 0–9。

修复 `f56e60e4` 使用切削来源标记内壁为原因码 3，保留外壳与外露开口边。已通过本机 20-seed 几何、捕获不变性和内腔面字段检查。报告及 10 个复审样本的哈希见 `D:/2027/SprayBot/infinigen/outputs_scratch/yi-d-cavity-local/inclined_bore/review-evidence.json`。人工复审待完成。

## 2026-12-08 人工复审

2026-12-08 乙组用户确认斜孔、泵体和阀壳的本轮样本均通过。审查范围 seed 0–9，机器证据源码 f56e60e4。
