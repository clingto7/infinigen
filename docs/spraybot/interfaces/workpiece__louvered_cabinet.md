# `workpiece:louvered_cabinet` 接口经验

## 2026-12-05：封闭内腔修复

- 症状：百叶柜封闭空间的柜体内壁、百叶后面在旧版仍有目标面；正式缺陷记录见 `reviews/interfaces/workpiece__louvered_cabinet.json`（`27f8b2a2`）。
- 根因与修复：原生成器只按部件赋目标，没有区分关闭柜体的内外面。在最终面上排除内壁与百叶后面，保留柜体外壁和百叶正面；见 `4a7abf51`。
- 验证：本机 seed 0、2、9 的网格字段以及 seed 0 Web 导出已复核，新增 OBJ 面积和前后面门禁见 `6adc79f6`。远端 20 seed 机器门禁及 Web 人工复审待完成。
