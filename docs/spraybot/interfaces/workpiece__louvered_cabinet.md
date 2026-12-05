# `workpiece:louvered_cabinet` 接口经验

## 2026-12-05：封闭内腔修复

- 症状：百叶柜封闭空间的柜体内壁、百叶后面在旧版仍有目标面；正式缺陷记录见 `reviews/interfaces/workpiece__louvered_cabinet.json`（`27f8b2a2`）。
- 根因与修复：原生成器只按部件赋目标，没有区分关闭柜体的内外面。在最终面上排除内壁与百叶后面，保留柜体外壁和百叶正面；见 `4a7abf51`。
- 验证：本机 seed 0、2、9 的网格字段以及 seed 0 Web 导出已复核，新增 OBJ 面积和前后面门禁见 `6adc79f6`。远端 20 seed 机器门禁已通过；Web 人工复审待完成。

同轮机器复验补充：服务器旧版 seed 2 的背板有 36 个朝向腔内的圆角边面仍为目标，seed 4、9、10、13、16、17、19 也有同类漏面。原因是这些边面的 Y/Z 法向指向腔外，单靠“朝向腔中心”的点积会漏掉；背板的正 X 面向腔内，因此在背板上另按正 X 法向排除，负 X 外背面保留为目标。本机重新导出的 seed 2 有 42 个背板内向面全部为 `internal_cavity`，18 个外背面仍为目标；服务器 20 seed 复验已通过。

本轮 20 seed 机器证据：`/sfs/hqb/parametric-evidence/louvered-cabinet-20seed-30543bc2/workpiece:louvered_cabinet/machine-check.json`。
