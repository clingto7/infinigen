# `workpiece:cross_pipe` 接口经验

## 2026-12-04：20-seed 参数化门禁发现退化 sliver 三角形

- 源码：`e0d9f26c`；证据批次 spraybot 服务器 `/sfs/hqb/parametric-evidence/groupD12-20seed-e0d9f26c/workpiece:cross_pipe`。
- 症状及证据：20-seed 参数化几何门禁在 seed 10 失败，报 `ValueError: CSG surface normal opposes delivered OBJ`（`spraybot_parametric_csg_validate.py` 的 `not np.any(significant)` 分支，即整面全为面积不可分辨三角形）。失败面 `csg_shell_6_6_orientation_1` 仅含 1 个三角形：顶点两两间距 1.3–12.8 mm、面积 2.2e-11 m²（三点近共线，弦向偏差约 7 nm），且绕向与其余管壁相反。
- 结构适用范围：属共享布尔路径缺陷，不限于本接口。对 D12 批次 240 个 episode 的全量面积扫描：`cross_pipe` 8/20 seed 共 9 个 sliver（面积 < 1e-10 m²）、`crossing_bores` 3/20 seed 共 3 个；其余 10 类壳体为 0。两类均为"两管相交再挖孔"的近切线布尔构造；`car_bumper`（原生工厂路径）为 0。真实最小面面积下界 3.4e-8 m²（`crossing_bores`），与缺陷类之间约 340 倍余量。8 个带 sliver 的 seed 中仅 seed 10 恰好落成单三角形表面而触发门禁，其余侥幸通过，说明失败与否取决于 sliver 落位，门禁不能依赖这一点。
- 根因：布尔差/并集在近切线相交处产生退化薄片三角形；`parts.py` 的 `_weld` 以 CONNECTED 模式在 0.1 mm 阈值合并顶点，而 sliver 顶点相距毫米级、无法合并；`tag()` 的 `recalc_face_normals` 对退化面也不改变绕向。sliver 最终作为 `spray_target` 三角形进入导出网格与参数化描述。
- 修复策略：在共享 `_weld` 之后按多边形面积扫描，仅当存在面积 < 1e-10 m² 的面时进入 bmesh 溶解这些面（`dissolve_faces`，邻面原位愈合）；干净网格不做任何往返，保证逐字节不变。阈值依据：缺陷 ≤ 1e-10 m²、真实最小面 ≥ 3.4e-8 m²，余量约 340 倍。
- 复验计划：修复提交后 D12 全部 12 类在新提交下重跑 20-seed 门禁与捕获不变性；预期 8 个 cross_pipe seed 与 3 个 crossing_bores seed 的网格各少 1–2 个 sliver 三角形，其余 seed 网格逐字节不变。
- 门禁行为：现有校验器已能拒绝该缺陷（本次即由它发现），无需新增回归检查；适用范围与误报边界记录于本条目。
