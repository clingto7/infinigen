# `workpiece:cross_pipe` 接口经验

## 2026-12-04：20-seed 参数化门禁发现退化 sliver 三角形

- 源码：`e0d9f26c`；证据批次 spraybot 服务器 `/sfs/hqb/parametric-evidence/groupD12-20seed-e0d9f26c/workpiece:cross_pipe`。
- 症状及证据：20-seed 参数化几何门禁在 seed 10 失败，报 `ValueError: CSG surface normal opposes delivered OBJ`（`spraybot_parametric_csg_validate.py` 的 `not np.any(significant)` 分支，即整面全为面积不可分辨三角形）。失败面 `csg_shell_6_6_orientation_1` 仅含 1 个三角形：顶点两两间距 1.3–12.8 mm、面积 2.2e-11 m²（三点近共线，弦向偏差约 7 nm），且绕向与该源面其余三角形相反。
- 结构适用范围：属共享布尔路径缺陷，不限于本接口。对 D12 批次 240 个 episode 的全量面积扫描：`cross_pipe` 8/20 seed 共 9 个 sliver（loop 三角形面积 < 1e-10 m²）、`crossing_bores` 3/20 seed 共 3 个；其余 10 类壳体为 0。两类均为"两管相交再挖孔"的近切线布尔构造；`car_bumper`（原生工厂路径）为 0。真实最小面面积下界 3.4e-8 m²（`crossing_bores`），与缺陷类之间约 340 倍余量。8 个带 sliver 的 seed 中仅 seed 10 恰好落成单三角形表面而触发门禁，其余侥幸通过，说明失败与否取决于 sliver 落位，门禁不能依赖这一点。
- 根因（两层）：布尔差/并集在近切线相交处产生退化薄片三角形；sliver 不是独立多边形，而是健康面积多边形（ngon/quad）loop 三角化发出的退化三角形（实测按多边形面积清理无效），且绕向随机无信息量。`spraybot_parametric_csg.py` 的朝向分组原先用相对阈值 `1e-8 × max|signed|` 判定符号：sliver 的 |signed|（≈4e-11）高于该阈值，被按自身（反转）绕向分出，形成仅含退化三角形的表面，校验器无法确认朝向而拒绝。网格侧修复不可行：共线顶点相距毫米级，顶点焊接合并不了；溶解顶点/面会合并多边形并破坏 `parametric_solid_source` 逐面 lineage。
- 修复策略：在共享 builder 中以绝对阈值分类——|signed| < 2e-10 m²（两倍面积）的退化三角形强制归入 dominant 朝向组，不再按自身符号分裂表面；真实三角形 |signed| ≥ 3.3e-8 m²，与阈值余量约 160 倍。其余 7 个带 sliver 的 seed 原本即以"归入大组"的方式通过，此修复把该行为变成确定性规则。网格与生成器代码不变，逐字节不受影响。
- 复验：本地（`51fa0bee` 后的 builder 修复）生成 cross_pipe seed 0/1/3/10 并独立校验，全部通过，4-seed 批量门禁通过；seed 10 表面数由含孤立退化面变为与其源面正常映射一致。修复提交 `676707ff` 后 D12 全部 12 类重跑 20-seed 门禁与捕获不变性，12/12 通过，证据批次 spraybot 服务器 `/sfs/hqb/parametric-evidence/groupD12-20seed-676707ff`。生成器未变：抽查 cross_pipe seed 1/10 与 crossing_bores seed 3 的 OBJ 及逐面属性数组与 `e0d9f26c` 批次逐字节/逐元素一致（`face_attributes.npz` 的 zip 容器时间戳除外），car_bumper 三个文件全部逐字节一致。该批已加入参数化就绪清单（schema `spraybot.parametric.v4`）；人工 Web 审查另行进行。
- 门禁行为：现有校验器已能拒绝该缺陷（本次即由它发现），无需新增回归检查；适用范围与误报边界记录于本条目。

## 2026-12-05：内腔目标面修复

- 症状：交叉管道的流道孔壁在旧版 seed 0–9 中仍被标为喷涂目标；代表面与正式缺陷记录见 `reviews/interfaces/workpiece__cross_pipe.json`（`27f8b2a2`）。
- 根因与修复：布尔减料产生的孔壁没有保留非目标来源，导出时被统一设为目标。减料刀具携带 `internal_cavity` 逐面原因，并在后续布尔运算中保留；保留外壁、开口边和法兰等目标面；见 `cd12f7c1`。
- 验证：本机 seed 0、1 生成后有内腔非目标和外壳目标；seed 0 Web 导出通过壳体字段检查。20 seed 远端门禁接入见 `6adc79f6`，结果已通过。门禁只检查代表性内外面，仍须逐 seed 人工审查全部腔壁。

本轮 20 seed 机器证据：`/sfs/hqb/parametric-evidence/review23-fix-20seed-4bc57193/workpiece:cross_pipe/machine-check.json`。
